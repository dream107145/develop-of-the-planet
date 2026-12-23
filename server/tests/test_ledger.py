import pytest
from app.domain.errors import RuleError
from app.domain.ledger import Goods, Ledger
from app.domain.rules import flow
from hypothesis import given, settings
from hypothesis import strategies as st

ACCOUNTS = ["a", "b", "c"]
ops = st.lists(
    st.tuples(
        st.sampled_from(["add", "remove", "eat", "move", "reserve", "release", "ship", "land", "lose"]),
        st.sampled_from(ACCOUNTS),
        st.sampled_from(ACCOUNTS),
        st.integers(-5, 500),
    ),
    max_size=80,
)


@given(
    st.lists(
        st.tuples(st.sampled_from(ACCOUNTS), st.sampled_from(ACCOUNTS), st.integers(-5, 900)), max_size=80
    )
)
@settings(max_examples=200)
def test_random_transfers_conserve_money(moves):
    led = Ledger(journal=True)
    led.genesis({"a": 1000, "b": 500, "c": 0})
    for src, dst, amount in moves:
        before = dict(led.balances)
        try:
            led.move("t", src, dst, amount)
        except RuleError:
            assert led.balances == before
        led.check()
    replay = {}
    for _, postings in led.journal:
        for account, delta in postings.items():
            replay[account] = replay.get(account, 0) + delta
    assert replay == led.balances


def test_money_rules():
    led = Ledger()
    led.genesis({"a": 10})
    with pytest.raises(RuleError, match="GENESIS_DONE"):
        led.genesis({"a": 10})
    with pytest.raises(RuleError, match="UNBALANCED"):
        led.post("x", {"a": -1, "b": 2})
    with pytest.raises(RuleError, match="INSUFFICIENT_FUNDS"):
        led.move("x", "a", "b", 11)
    assert led.balances == {"a": 10}


@given(ops)
@settings(max_examples=200)
def test_random_goods_operations_conserve_stock(steps):
    g = Goods()
    g.add("a", "food", 1000, "genesis")
    for op, x, y, q in steps:
        try:
            match op:
                case "add":
                    g.add(x, "food", q, "produced")
                case "remove":
                    g.remove(x, "food", q, "used", reserved=True)
                case "eat":
                    g.remove(x, "food", q, "eaten")
                case "move":
                    g.move(x, y, "food", q)
                case "lose":
                    g.lose("food", q)
                case _:
                    getattr(g, op)(x, "food", q)
        except RuleError:
            pass
        g.check()


@given(st.lists(st.integers(0, 10_000), max_size=50), st.integers(1, 997))
def test_flow_never_loses_a_fraction(amounts, per):
    carry = {}
    paid = sum(flow(carry, "k", a, per) for a in amounts)
    assert paid * per + carry.get("k", 0) == sum(amounts)
