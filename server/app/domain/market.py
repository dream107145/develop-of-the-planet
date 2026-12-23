"""International order book and shipping (doc 02 section 8, doc 15 section 4)."""

import hashlib

from . import review
from .economy import credit_limit, handling_capacity, storage_capacity, stored
from .errors import RuleError
from .rules import LOT, PPM, C
from .state import Order, Shipment

RESERVE = "reserve"
RESERVE_HUBS = 5  # from everyone


def ring_distance(a: int, b: int) -> int:
    gap = abs(a - b) % 19
    return 1 + min(gap, 19 - gap)


def distance(w, a: str, b: str) -> int:
    """Hubs between two countries, 1 to 10, on a ring. The planetary reserve is 5 from everyone."""
    if RESERVE in (a, b):
        return RESERVE_HUBS
    return ring_distance(w.countries[a].position, w.countries[b].position)


def _goods_actor(cid: str, actor: str) -> str:
    return RESERVE if cid == RESERVE else f"{cid}:{actor}"


def handling_left(w, cid: str) -> int:
    if cid == RESERVE:
        return w.reserve_handling
    c = w.countries[cid]
    return handling_capacity(w, c) - c.handled


def place(w, cid, actor, res, side, price, qty, max_total=0, hours=24, credit=False, essential=False) -> int:
    if res not in w.catalog.resources or w.catalog.resources[res].kind != "stock":
        raise RuleError("RULE_FORBIDDEN", f"{res} is not tradable")
    if side not in ("buy", "sell") or actor not in ("firm", "gov"):
        raise RuleError("RULE_FORBIDDEN", "bad side or actor")
    if qty <= 0 or hours <= 0:
        raise RuleError("INVALID_UNIT")
    if cid != RESERVE:
        check_price(w, res, price)
        if sum(o.cid == cid for o in w.orders) >= w.rules.open_orders:
            raise RuleError("OVER_CAP", f"a country can have {w.rules.open_orders} open orders at a time")
    escrow = 0
    if side == "sell":
        if credit:
            raise RuleError("RULE_FORBIDDEN", "credit is for buying essentials")
        w.goods.reserve(_goods_actor(cid, actor), res, qty)
    else:
        if max_total <= 0:
            raise RuleError("INVALID_PRICE", "the highest total is missing")
        c = w.countries[cid]
        if stored(w, c) + c.incoming + qty > storage_capacity(w, c):
            raise RuleError("OVER_CAP", "there is not enough room in storage")
        source = c.acct(actor)
        if credit:
            _check_credit(w, c, actor, res, max_total)
            source = RESERVE
        w.ledger.move("order escrow", source, "market", max_total)
        if credit:
            c.debt += max_total
        c.incoming += qty
        escrow = max_total
    order = Order(
        w.next_id(), cid, actor, res, side, price, qty, qty, escrow, w.minute + hours * 60, credit, essential
    )
    if essential:
        w.stats[f"wanted:{res}"] = w.stats.get(f"wanted:{res}", 0) + qty
    _match(w, order)
    if order.left:
        w.orders.append(order)
    else:
        _close(w, order)
    return order.id


def price_limits(w, res: str) -> tuple[int, int]:
    """The lowest and highest price that is allowed (T5): goods cannot be given away as a sale."""
    price, r = w.catalog.resources[res].price, w.rules
    return -(-price * r.price_low // PPM), price * r.price_high // PPM


def check_price(w, res: str, price: int) -> None:
    low, high = price_limits(w, res)
    if not low <= price <= high:
        raise RuleError(
            "INVALID_PRICE", f"the price per lot must be between {low // C:,} and {high // C:,} C"
        )


def _check_credit(w, c, actor: str, res: str, total: int) -> None:
    if actor != "gov" or res not in ("food", "medicine", "fuel") or c.defaults:
        raise RuleError(
            "RULE_FORBIDDEN", "credit is only for food, medicine and fuel, and not after a missed payment"
        )
    if c.debt + total > credit_limit(w, c):
        raise RuleError("OVER_CAP", "this is more than the credit limit")


def reserve_share(w, c, res: str) -> int:
    """What this country may still buy from the planetary reserve: every slot has the same share, once."""
    share = w.rules.starter_goods.get(res, 0) * w.rules.reserve_goods_share // PPM
    return max(0, share - c.reserve_bought.get(res, 0))


def reserve_quote(w, res: str, qty: int) -> dict:
    """The full delivered price from the reserve. It does not change with demand."""
    if res not in w.rules.starter_goods:
        raise RuleError("RULE_FORBIDDEN", f"the planetary reserve does not sell {res}")
    price = w.catalog.resources[res].price * w.rules.reserve_markup // PPM
    hubs = RESERVE_HUBS
    value = qty * price // LOT
    return {
        "price": price,
        "value": value,
        "fee": value * w.rules.match_fee // PPM,
        "freight": qty * w.rules.freight * hubs // LOT,
        "minutes": 5 + 5 * hubs,
    }


def buy_from_reserve(w, c, res: str, qty: int, actor: str = "firm", credit: bool = False) -> int:
    """Buy at the published price and ship at once (decision S1 of the Stage 2 plan)."""
    q = reserve_quote(w, res, qty)
    if actor not in ("firm", "gov"):
        raise RuleError("RULE_FORBIDDEN", "bad payer")
    if qty <= 0:
        raise RuleError("INVALID_UNIT")
    if qty > reserve_share(w, c, res):
        raise RuleError("OVER_CAP", "more than this country's share of the reserve")
    if qty > w.goods.have(RESERVE, res):
        raise RuleError("INSUFFICIENT_STOCK", "the reserve has run out")
    if stored(w, c) + c.incoming + qty > storage_capacity(w, c):
        raise RuleError("OVER_CAP", "there is not enough room in storage")
    if qty > min(handling_left(w, c.id), w.reserve_handling):
        raise RuleError("NO_ROUTE", "the transport terminal is full for today")
    total = q["value"] + q["fee"] + q["freight"]
    if credit:
        _check_credit(w, c, actor, res, total)
    # The same path as a matched order, but with nobody else's offers in between.
    w.ledger.move("order escrow", RESERVE if credit else c.acct(actor), "market", total)
    if credit:
        c.debt += total
    c.incoming += qty
    w.goods.reserve(RESERVE, res, qty)
    ends = w.minute + 60
    buy = Order(w.next_id(), c.id, actor, res, "buy", q["price"], qty, qty, total, ends, credit, False)
    sell = Order(w.next_id(), RESERVE, "gov", res, "sell", q["price"], qty, qty, 0, ends)
    _ship(w, buy, sell, q["price"], qty, RESERVE_HUBS)
    assert buy.left == buy.escrow == sell.left == 0
    c.reserve_bought[res] = c.reserve_bought.get(res, 0) + qty
    return buy.id


def _match(w, new: Order) -> None:
    other = "sell" if new.side == "buy" else "buy"
    book = [o for o in w.orders if o.res == new.res and o.side == other and o.cid != new.cid]
    book.sort(key=lambda o: (o.price if other == "sell" else -o.price, o.id))
    for rest in book:
        if not new.left or (rest.price > new.price if other == "sell" else rest.price < new.price):
            break
        buy, sell = (new, rest) if new.side == "buy" else (rest, new)
        _fill(w, buy, sell, rest.price)
        if not rest.left:
            w.orders.remove(rest)
            _close(w, rest)


def rematch(w) -> None:
    """Try waiting orders again: a terminal may have room now. The older order of a pair sets the price."""
    for res in sorted({o.res for o in w.orders}):
        buys = sorted(
            (o for o in w.orders if o.res == res and o.side == "buy"), key=lambda o: (-o.price, o.id)
        )
        sells = sorted(
            (o for o in w.orders if o.res == res and o.side == "sell"), key=lambda o: (o.price, o.id)
        )
        for buy in buys:
            for sell in sells:
                if sell.price > buy.price or not buy.left:
                    break
                if sell.left and sell.cid != buy.cid:
                    _fill(w, buy, sell, min(buy, sell, key=lambda o: o.id).price)
    for order in [o for o in w.orders if not o.left]:
        w.orders.remove(order)
        _close(w, order)


def _fill(w, buy: Order, sell: Order, price: int) -> None:
    hubs = distance(w, buy.cid, sell.cid)
    per_lot = price + price * w.rules.match_fee // PPM + w.rules.freight * hubs
    if per_lot * buy.left > buy.escrow * LOT:
        return  # delivered cost would break the buyer's all-in limit
    qty = min(buy.left, sell.left, handling_left(w, buy.cid), handling_left(w, sell.cid))
    if qty > 0:
        _ship(w, buy, sell, price, qty, hubs)


def _ship(w, buy: Order, sell: Order, price: int, qty: int, hubs: int) -> None:
    value = qty * price // LOT
    fee = value * w.rules.match_fee // PPM
    freight = qty * w.rules.freight * hubs // LOT
    w.ledger.move("shipment escrow", "market", "shipments", value + fee + freight)
    buy.escrow -= value + fee + freight
    buy.left -= qty
    sell.left -= qty
    send(w, sell.cid, sell.actor, buy.cid, buy.actor, buy.res, qty, value, fee, freight, buy)
    w.trades.append([w.minute, buy.res, price, qty])
    review.record(w, sell.cid, buy.cid, buy.res, qty, price)
    w.trade_count += 1


def send(w, seller, seller_actor, buyer, buyer_actor, res, qty, value, fee, freight, order=None) -> None:
    """Put reserved goods on their way. The money must already be in the shipments account."""
    w.goods.ship(_goods_actor(seller, seller_actor), res, qty)
    for cid in (buyer, seller):
        if cid == RESERVE:
            w.reserve_handling -= qty
            continue
        c = w.countries[cid]
        c.handled += qty
        fuel = min(qty * 2 // 1000, w.goods.have(c.acct("firm"), "fuel"))
        w.goods.remove(c.acct("firm"), "fuel", fuel, "used")
        c.tally("used:fuel", fuel)
    w.shipments.append(
        Shipment(
            id=w.next_id(),
            arrive=w.minute + 5 + 5 * distance(w, seller, buyer),
            seller=seller,
            buyer=buyer,
            actor=buyer_actor,
            res=res,
            qty=qty,
            value=value,
            fee=fee,
            freight=freight,
            credit=bool(order and order.credit),
            essential=bool(order and order.essential),
            deadline=order.expires + 60 if order else w.minute + 60,
        )
    )


def _close(w, order: Order) -> None:
    """Return whatever an order still holds."""
    from . import autopilot  # which itself trades here

    if order.side == "sell":
        w.goods.release(_goods_actor(order.cid, order.actor), order.res, order.left)
    else:
        c = w.countries[order.cid]
        c.incoming -= order.left
        autopilot.money_back(w, c, order)
        _refund(w, c, "market", order.actor, order.credit, order.escrow)
    order.left = order.escrow = 0


def _refund(w, c, source: str, actor: str, credit: bool, amount: int) -> None:
    if not credit:
        w.ledger.move("refund", source, c.acct(actor), amount)
        return
    to_debt = min(amount, c.debt)
    w.ledger.move("credit refund", source, RESERVE, to_debt)
    w.ledger.move("refund", source, c.acct(actor), amount - to_debt)
    c.debt -= to_debt


def cancel_order(w, cid: str, order_id: int) -> None:
    order = next((o for o in w.orders if o.id == order_id and o.cid == cid), None)
    if order is None:
        raise RuleError("CONFLICT", "no such open order")
    w.orders.remove(order)
    _close(w, order)


def expire_orders(w) -> None:
    from . import autopilot

    for order in [o for o in w.orders if o.expires <= w.minute]:
        if order.cid != RESERVE and not autopilot.renews(w.countries[order.cid], order):
            about = {"res": order.res, "side": order.side}
            w.countries[order.cid].note(w.minute, "expired", order.left, **about)
        w.orders.remove(order)
        _close(w, order)


def _is_lost(w, s: Shipment) -> bool:
    if not w.loss_ppm:
        return False
    digest = hashlib.sha256(f"{w.seed}:{s.id}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % PPM < w.loss_ppm


def deliver(w, s: Shipment) -> None:
    """Land goods and pay everyone once, or refund the buyer in full if the cargo is lost."""
    buyer, total = w.countries[s.buyer], s.value + s.fee + s.freight
    buyer.incoming -= s.qty
    if _is_lost(w, s):
        w.goods.lose(s.res, s.qty)
        buyer.note(w.minute, "lost", s.qty, total, res=s.res, partner=s.seller)
        _refund(w, buyer, "shipments", s.actor, s.credit, total)
        return
    w.goods.land(buyer.acct(s.actor), s.res, s.qty)
    # Freight goes to the terminal operators at each end (assumption A10).
    shares = {s.seller: s.value + s.freight // 2, s.buyer: s.freight - s.freight // 2}
    w.ledger.move("matching fee", "shipments", "fees", s.fee)
    for cid, amount in shares.items():
        if cid == RESERVE:
            w.ledger.move("sale", "shipments", RESERVE, amount)
        else:
            w.ledger.move("sale", "shipments", f"{cid}:firm", amount)
            w.countries[cid].tally("firm_revenue", amount)
    if s.essential and w.minute <= s.deadline:
        w.stats[f"arrived:{s.res}"] = w.stats.get(f"arrived:{s.res}", 0) + s.qty
    buyer.note(w.minute, "arrived", s.qty, total, res=s.res, partner=s.seller)
    if s.seller != RESERVE:
        w.countries[s.seller].note(w.minute, "sold", s.qty, shares[s.seller], res=s.res, partner=s.buyer)
    buyer.tally(f"{s.actor}_cost", total)
    buyer.tally(f"bought:{s.res}", s.qty)
    for a, b in ((buyer, s.seller), (w.countries.get(s.seller), s.buyer)):
        if a is not None:
            a.trades += 1
            if b not in a.partners:
                a.partners.append(b)
