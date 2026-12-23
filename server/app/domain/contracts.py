"""Supply contracts between two countries (doc 02 section 8; terms from decision T3 of the Stage 3 plan).

One delivery a day. The buyer sets the money aside a day ahead. Both sides leave a deposit, and whoever is at
fault for a missed delivery pays for it from that deposit: never more than was agreed.
"""

from . import review
from .economy import storage_capacity, stored
from .errors import RuleError
from .market import check_price, distance, handling_left, send
from .rules import DAY, LOT, PPM
from .state import Contract

ACCOUNT = "contracts"


def _acct(w, k: Contract, side: str) -> str:
    return w.countries[k.seller].acct("firm") if side == "seller" else w.countries[k.buyer].acct(k.actor)


def costs(w, k: Contract) -> dict[str, int]:
    """One delivery: goods, fee and transport."""
    value = k.qty * k.price // LOT
    hubs = distance(w, k.seller, k.buyer)
    fee, freight = value * w.rules.match_fee // PPM, k.qty * w.rules.freight * hubs // LOT
    return {"value": value, "fee": fee, "freight": freight, "total": value + fee + freight}


def penalty(w, k: Contract) -> int:
    return costs(w, k)["value"] * w.rules.contract_deposit // PPM


def _find(w, contract_id: int, cid: str) -> Contract:
    k = next((k for k in w.contracts if k.id == contract_id and cid in (k.seller, k.buyer)), None)
    if k is None:
        raise RuleError("CONFLICT", "that contract has already ended")
    return k


def _count(w, cid: str) -> int:
    return sum(cid in (k.seller, k.buyer) for k in w.contracts)


def _allowed(w, cid: str) -> None:
    c = w.countries[cid]
    if c.stage < w.rules.contract_stage:
        raise RuleError("RULE_FORBIDDEN", f"contracts need civilization stage {w.rules.contract_stage}")


def offer(
    w, cid: str, partner: str, side: str, res: str, qty: int, price: int, days: int, actor="firm"
) -> int:
    """Propose a contract. Nothing is reserved until the other country accepts."""
    r = w.rules
    if partner == cid or partner not in w.countries:
        raise RuleError("RULE_FORBIDDEN", "choose another country as partner")
    if side not in ("buy", "sell") or actor not in ("firm", "gov"):
        raise RuleError("RULE_FORBIDDEN", "bad side or payer")
    if res not in w.catalog.resources or w.catalog.resources[res].kind != "stock":
        raise RuleError("RULE_FORBIDDEN", f"{res} is not tradable")
    if qty <= 0 or not 2 <= days <= r.contract_days:
        raise RuleError("INVALID_UNIT", f"a contract lasts 2 to {r.contract_days} days")
    check_price(w, res, price)
    _allowed(w, cid)
    if w.countries[partner].computer:
        raise RuleError("RULE_FORBIDDEN", "computer-run countries trade on the market only")
    if w.countries[partner].stage < r.contract_stage:
        raise RuleError(
            "RULE_FORBIDDEN", f"the other country has not reached civilization stage {r.contract_stage}"
        )
    if _count(w, cid) >= r.open_orders:
        raise RuleError("OVER_CAP", f"a country can have {r.open_orders} contracts and offers at a time")
    seller, buyer = (cid, partner) if side == "sell" else (partner, cid)
    k = Contract(
        id=w.next_id(),
        seller=seller,
        buyer=buyer,
        actor=actor if side == "buy" else "firm",
        res=res,
        qty=qty,
        price=price,
        days=days,
        offered_by=cid,
        until=w.minute + r.offer_days * DAY,
    )
    w.contracts.append(k)
    w.countries[partner].note(w.minute, "offer", qty, res=res, partner=cid)
    return k.id


def accept(w, cid: str, contract_id: int, actor: str = "firm") -> int:
    """Both sides pay their deposit, and the buyer sets the money for the first delivery aside."""
    k = _find(w, contract_id, cid)
    if k.start >= 0 or k.offered_by == cid:
        raise RuleError("CONFLICT", "only the other country can accept this offer")
    _allowed(w, cid)
    if actor not in ("firm", "gov"):
        raise RuleError("RULE_FORBIDDEN", "bad payer")
    if k.buyer == cid:
        k.actor = actor
    deposit = penalty(w, k) * k.days
    for side in ("seller", "buyer"):
        need = deposit + (costs(w, k)["total"] if side == "buyer" else 0)
        if w.ledger[_acct(w, k, side)] < need:
            mine = cid == getattr(k, side)
            raise RuleError(
                "INSUFFICIENT_FUNDS",
                f"{'you cannot' if mine else 'the other country cannot'} pay the deposit now",
            )
    for side in ("seller", "buyer"):
        w.ledger.move("contract deposit", _acct(w, k, side), ACCOUNT, deposit)
    k.seller_deposit = k.buyer_deposit = deposit
    k.start = w.minute
    k.until = w.minute + DAY  # the next delivery
    _fund(w, k)
    w.countries[k.offered_by].note(w.minute, "accepted", k.qty, res=k.res, partner=cid)
    return k.id


def end(w, cid: str, contract_id: int) -> None:
    """Take back or decline an offer, or leave a contract early for the price of three misses."""
    k = _find(w, contract_id, cid)
    other = k.buyer if cid == k.seller else k.seller
    if k.start < 0:
        w.contracts.remove(k)
        if cid != k.offered_by:
            w.countries[other].note(w.minute, "declined", k.qty, res=k.res, partner=cid)
        return
    left = k.days - k.delivered - k.missed
    _pay_penalty(w, k, "seller" if cid == k.seller else "buyer", min(left, w.rules.contract_misses))
    _close(w, k, "ended", by=cid)


def _fund(w, k: Contract) -> None:
    total = costs(w, k)["total"]
    source = _acct(w, k, "buyer")
    if w.ledger[source] >= total:
        w.ledger.move("contract payment", source, ACCOUNT, total)
        k.funded = total


def _pay_penalty(w, k: Contract, side: str, times: int = 1) -> int:
    held = f"{side}_deposit"
    amount = min(getattr(k, held), penalty(w, k) * times)
    setattr(k, held, getattr(k, held) - amount)
    w.ledger.move("contract penalty", ACCOUNT, _acct(w, k, "buyer" if side == "seller" else "seller"), amount)
    return amount


def _close(w, k: Contract, how: str, **about) -> None:
    w.ledger.move("contract refund", ACCOUNT, _acct(w, k, "buyer"), k.funded + k.buyer_deposit)
    w.ledger.move("contract refund", ACCOUNT, _acct(w, k, "seller"), k.seller_deposit)
    w.contracts.remove(k)
    for cid, partner in ((k.seller, k.buyer), (k.buyer, k.seller)):
        w.countries[cid].note(w.minute, how, k.qty, res=k.res, partner=partner, **about)


def _fault(w, k: Contract) -> str | None:
    """Why the delivery that is due cannot leave: which side is at fault, or None if it can."""
    seller, buyer = w.countries[k.seller], w.countries[k.buyer]
    if not k.funded:
        return "buyer"
    if w.goods.have(seller.acct("firm"), k.res) < k.qty or handling_left(w, k.seller) < k.qty:
        return "seller"
    if (
        stored(w, buyer) + buyer.incoming + k.qty > storage_capacity(w, buyer)
        or handling_left(w, k.buyer) < k.qty
    ):
        return "buyer"
    return None


def deliver_due(w) -> None:
    """Every hour: drop old offers, send what is due, and set money aside for the next delivery."""
    for k in list(w.contracts):
        if k.until > w.minute:
            continue
        if k.start < 0:
            w.contracts.remove(k)
            w.countries[k.offered_by].note(
                w.minute,
                "ignored",
                k.qty,
                res=k.res,
                partner=k.buyer if k.seller == k.offered_by else k.seller,
            )
            continue
        fault = _fault(w, k)
        for cid in (k.seller, k.buyer):
            w.countries[cid].contracts_due += 1
        if fault is None:
            _ship(w, k)
        else:
            k.missed += 1
            paid = _pay_penalty(w, k, fault)
            good = "buyer" if fault == "seller" else "seller"
            w.countries[getattr(k, good)].contracts_met += 1
            for cid, partner in ((k.seller, k.buyer), (k.buyer, k.seller)):
                about = {"res": k.res, "partner": partner, "fault": getattr(k, fault)}
                w.countries[cid].note(w.minute, "missed", k.qty, paid, **about)
        k.until += DAY
        if k.missed >= w.rules.contract_misses:
            _close(w, k, "failed")
        elif k.delivered + k.missed >= k.days:
            if k.delivered * costs(w, k)["value"] >= w.rules.score_contract_value:
                for c, partner in ((w.countries[k.seller], k.buyer), (w.countries[k.buyer], k.seller)):
                    if partner not in c.pacts:
                        c.pacts.append(partner)
            _close(w, k, "finished")
        elif not k.funded:
            _fund(w, k)


def _ship(w, k: Contract) -> None:
    cost = costs(w, k)
    w.goods.reserve(f"{k.seller}:firm", k.res, k.qty)
    w.ledger.move("shipment escrow", ACCOUNT, "shipments", cost["total"])
    w.countries[k.buyer].incoming += k.qty
    send(w, k.seller, "firm", k.buyer, k.actor, k.res, k.qty, cost["value"], cost["fee"], cost["freight"])
    review.record(w, k.seller, k.buyer, k.res, k.qty, k.price, k.id)
    k.funded = 0
    k.delivered += 1
    for cid in (k.seller, k.buyer):
        w.countries[cid].contracts_met += 1


def held(w) -> int:
    return sum(k.funded + k.seller_deposit + k.buyer_deposit for k in w.contracts)
