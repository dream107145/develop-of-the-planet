"""International order book and shipping (doc 02 section 8, doc 15 section 4)."""

import hashlib

from .economy import credit_limit, handling_capacity, storage_capacity, stored
from .errors import RuleError
from .rules import LOT, PPM
from .state import Order, Shipment

RESERVE = "reserve"


def ring_distance(a: int, b: int) -> int:
    gap = abs(a - b) % 19
    return 1 + min(gap, 19 - gap)


def distance(w, a: str, b: str) -> int:
    """Hubs between two countries, 1 to 10, on a ring. The planetary reserve is 5 from everyone."""
    if RESERVE in (a, b):
        return 5
    return ring_distance(w.countries[a].position, w.countries[b].position)


def _goods_actor(cid: str, actor: str) -> str:
    return RESERVE if cid == RESERVE else f"{cid}:{actor}"


def _handling_left(w, cid: str) -> int:
    if cid == RESERVE:
        return w.reserve_handling
    c = w.countries[cid]
    return handling_capacity(w, c) - c.handled


def place(w, cid, actor, res, side, price, qty, max_total=0, hours=24, credit=False, essential=False) -> int:
    if res not in w.catalog.resources or w.catalog.resources[res].kind != "stock":
        raise RuleError("RULE_FORBIDDEN", f"{res} is not tradable")
    if side not in ("buy", "sell") or actor not in ("firm", "gov"):
        raise RuleError("RULE_FORBIDDEN", "bad side or actor")
    if price <= 0:
        raise RuleError("INVALID_PRICE")
    if qty <= 0 or hours <= 0:
        raise RuleError("INVALID_UNIT")
    escrow = 0
    if side == "sell":
        if credit:
            raise RuleError("RULE_FORBIDDEN", "credit is for buying essentials")
        w.goods.reserve(_goods_actor(cid, actor), res, qty)
    else:
        if max_total <= 0:
            raise RuleError("INVALID_PRICE", "max_total")
        c = w.countries[cid]
        if stored(w, c) + c.incoming + qty > storage_capacity(w, c):
            raise RuleError("OVER_CAP", "storage")
        source = c.acct(actor)
        if credit:
            if actor != "gov" or res not in ("food", "medicine", "fuel") or c.defaults:
                raise RuleError("RULE_FORBIDDEN", "credit is for public purchases of essentials")
            if c.debt + max_total > credit_limit(w, c):
                raise RuleError("OVER_CAP", "credit limit")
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


def _fill(w, buy: Order, sell: Order, price: int) -> None:
    hubs = distance(w, buy.cid, sell.cid)
    per_lot = price + price * w.rules.match_fee // PPM + w.rules.freight * hubs
    if per_lot * buy.left > buy.escrow * LOT:
        return  # delivered cost would break the buyer's all-in limit
    qty = min(buy.left, sell.left, _handling_left(w, buy.cid), _handling_left(w, sell.cid))
    if qty <= 0:
        return
    value = qty * price // LOT
    fee = value * w.rules.match_fee // PPM
    freight = qty * w.rules.freight * hubs // LOT
    w.ledger.move("shipment escrow", "market", "shipments", value + fee + freight)
    buy.escrow -= value + fee + freight
    buy.left -= qty
    sell.left -= qty
    w.goods.ship(_goods_actor(sell.cid, sell.actor), buy.res, qty)
    for cid in (buy.cid, sell.cid):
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
            arrive=w.minute + 5 + 5 * hubs,
            seller=sell.cid,
            buyer=buy.cid,
            actor=buy.actor,
            res=buy.res,
            qty=qty,
            value=value,
            fee=fee,
            freight=freight,
            credit=buy.credit,
            essential=buy.essential,
            deadline=buy.expires + 60,
        )
    )
    w.trades.append([w.minute, buy.res, price, qty])


def _close(w, order: Order) -> None:
    """Return whatever an order still holds."""
    if order.side == "sell":
        w.goods.release(_goods_actor(order.cid, order.actor), order.res, order.left)
    else:
        c = w.countries[order.cid]
        c.incoming -= order.left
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
    for order in [o for o in w.orders if o.expires <= w.minute]:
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
    buyer.tally(f"{s.actor}_cost", total)
    buyer.tally(f"bought:{s.res}", s.qty)
    for a, b in ((buyer, s.seller), (w.countries.get(s.seller), s.buyer)):
        if a is not None:
            a.trades += 1
            if b not in a.partners:
                a.partners.append(b)
