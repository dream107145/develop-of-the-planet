"""Unusual trade between two players (doc 16 section 6, decision U5 of the Stage 4 plan).

The engine only records and holds points; a person decides. Neither money nor goods are ever taken back, and
a price alone is never treated as proof.
"""

from collections import defaultdict

from .rules import DAY, LOT
from .state import Review

KINDS = {
    "circle": "the same good went back and forth",
    "gift": "one side kept losing value to the other",
}


def record(w, seller: str, buyer: str, res: str, qty: int, price: int, contract: int = 0) -> None:
    """Remember a deal if two players made it."""
    a, b = w.countries.get(seller), w.countries.get(buyer)
    if a is None or b is None or a.computer or b.computer:
        return
    w.deals.append([w.minute, seller, buyer, res, qty, price, contract])
    w.deal_count += 1


def look(w) -> None:
    """At the end of a day: check what each pair of players traded in the last days."""
    r = w.rules
    since = w.minute - r.review_days * DAY
    w.deals = [d for d in w.deals if d[0] >= since]
    pairs = defaultdict(list)
    for d in w.deals:
        pairs[tuple(sorted(d[1:3]))].append(d)
    for (a, b), deals in sorted(pairs.items()):
        known = [x for x in w.reviews if (x.a, x.b) == (a, b)]
        if any(x.status != "fine" for x in known):
            continue  # already waiting for a decision, or decided against
        cleared = max((x.decided for x in known), default=-1)
        for kind, value in measure(w, a, [d for d in deals if d[0] > cleared]).items():
            if value >= (r.review_circle if kind == "circle" else r.review_gift):
                w.reviews.append(Review(w.next_id(), w.minute, a, b, kind, value))
                for cid, other in ((a, b), (b, a)):
                    w.countries[cid].note(w.minute, "review", partner=other)
                break


def measure(w, a: str, deals: list) -> dict[str, int]:
    """Value that went around in circles, and value that one side gave away, at reference prices."""
    sent, back, gift = defaultdict(int), defaultdict(int), 0
    for _, seller, _, res, qty, price, _ in deals:
        reference = w.catalog.resources[res].price
        (sent if seller == a else back)[res] += qty * reference // LOT
        lost = (reference - price) * qty // LOT  # by the seller
        gift += lost if seller == a else -lost
    return {"circle": sum(min(v, back[k]) for k, v in sent.items()), "gift": abs(gift)}


def held(w, cid: str) -> set[str]:
    """Partners whose contracts do not count for the score at the moment."""
    return {x.b if x.a == cid else x.a for x in w.reviews if x.status != "fine" and cid in (x.a, x.b)}


def decide(w, review_id: int, fine: bool) -> Review:
    x = next(x for x in w.reviews if x.id == review_id)
    x.status, x.decided = "fine" if fine else "unfair", w.minute
    for cid, other in ((x.a, x.b), (x.b, x.a)):
        w.countries[cid].note(w.minute, "reviewed", partner=other, fine=fine)
    return x
