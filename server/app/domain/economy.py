"""One country's economy: hourly staffing and pay, minute production, five-minute consumption, daily close.

A span of several minutes is processed in one step only when no limit can bind inside it, which gives exactly
the same integers as running every minute. Otherwise it falls back to five-minute, then one-minute steps.
"""

from . import score, season
from .construction import progress_projects
from .rules import DAY, HOUR, LOT, PPM, flow

FULL = 10**13  # capacity (1e4) x quality (1e3) x efficiency (1e6)
PER_MINUTE = FULL * DAY
WELFARE = {  # percent of the welfare score
    "food": 20,
    "water": 15,
    "shelter": 15,
    "power": 10,
    "employment": 15,
    "health": 10,
    "education": 5,
    "environment": 10,
}
PRIORITY = [
    "renewable_power",
    "water_plant",
    "farm",
    "housing_district",
    "clinic",
    "education_center",
    "admin",
    "warehouse",
    "transport_terminal",
]


def capacity(w, c, bid: str) -> int:
    """Level-weighted building count; 10,000 is one level 1 building."""
    up = c.upgrading.get(bid, (0, 0, 0))
    lost = 100 - w.rules.upgrade_running
    return sum(
        n * out * 100 - up[i] * out * lost
        for i, (n, out) in enumerate(zip(c.bld.get(bid, ()), w.rules.level_output, strict=False))
    )


def full_posts(w, c, bid: str) -> int:
    workers = w.catalog.buildings[bid].workers
    levels = zip(c.bld.get(bid, ()), w.rules.level_workers, strict=False)
    return sum(n * -(-workers * pct // 100) for n, pct in levels)


def upkeep_per_day(w, c, owner: str) -> int:
    total = 0
    for bid, counts in c.bld.items():
        b = w.catalog.buildings[bid]
        if b.owner == owner:
            total += sum(n * b.upkeep * p // 100 for n, p in zip(counts, w.rules.level_upkeep, strict=True))
    return total


def beds(w, c) -> int:
    return (
        w.catalog.buildings["housing_district"].capacity["beds"]
        * capacity(w, c, "housing_district")
        // 10_000
    )


def storage_capacity(w, c) -> int:
    return (
        w.catalog.buildings["warehouse"].capacity["storage_lots"]
        * capacity(w, c, "warehouse")
        * LOT
        // 10_000
    )


def stored(w, c) -> int:
    return w.goods.total(c.acct("firm")) + w.goods.total(c.acct("gov"))


def handling_capacity(w, c) -> int:
    lots = w.catalog.buildings["transport_terminal"].capacity["handling_lots"]
    return lots * LOT * capacity(w, c, "transport_terminal") // 10_000


def plots_used(w, c) -> int:
    new = sum(w.catalog.buildings[p.type].plots for p in c.projects if p.from_level < 0 and p.type != "town")
    return new + sum(w.catalog.buildings[b].plots * sum(n) for b, n in c.bld.items())


def order_of(c) -> list[str]:
    return [b for b in PRIORITY if b == "admin" or b in c.bld] + sorted(b for b in c.bld if b not in PRIORITY)


# --- hour -------------------------------------------------------------------------------------------------


def begin_hour(w, c) -> None:
    r, cat = w.rules, w.catalog.buildings
    labor = c.population // 2 - (upkeep_per_day(w, c, "firm") + upkeep_per_day(w, c, "gov")) // r.wage
    can_fund = {o: w.ledger[c.acct(o)] * 24 // r.wage for o in ("firm", "gov")}
    posts = {"firm": 0, "gov": 0}
    eff: dict[str, int] = {}
    jobs: dict[str, int] = {}
    for bid in order_of(c):
        owner = "gov" if bid == "admin" else cat[bid].owner
        full = r.admin_posts if bid == "admin" else full_posts(w, c, bid)
        if not full:
            continue
        want = full * c.target.get(bid, PPM) // PPM
        got = max(0, min(want, labor, can_fund[owner] - posts[owner]))
        labor -= got
        posts[owner] += got
        jobs[bid] = got
        eff[bid] = got * PPM // full * c.condition.get(bid, PPM) // PPM * c.productivity // PPM
    staffed = dict(eff)
    eff.pop("admin", None)

    wages = {}
    for owner, n in posts.items():
        wages[owner] = flow(c.carry, f"wage:{owner}", n * r.wage, 24)
        w.ledger.move("payroll", c.acct(owner), c.acct("payroll"), wages[owner])

    def scale(bid: str) -> int:
        return capacity(w, c, bid) * c.quality.get(bid, 1000) * eff.get(bid, 0)

    def daily(bid: str, table: str, res: str) -> int:
        return getattr(cat[bid], table).get(res, 0) * scale(bid) // FULL

    power = daily("renewable_power", "outputs", "power")
    pump_need = daily("water_plant", "inputs", "power")
    pump = min(power, pump_need)
    if pump_need:
        eff["water_plant"] = eff["water_plant"] * pump // pump_need
    water = daily("water_plant", "outputs", "water")
    home_power, home_water = min(power - pump, c.population), min(water, c.population)
    users = [b for b in eff if b not in ("renewable_power", "water_plant")]
    cover = {}
    for res, left in (("power", power - pump - home_power), ("water", water - home_water)):
        need = sum(daily(b, "inputs", res) for b in users)
        cover[res] = PPM if need <= left else left * PPM // need
    for bid in users:
        share = min([PPM] + [cover[k] for k in cover if k in cat[bid].inputs])
        eff[bid] = eff[bid] * share // PPM

    makers = []
    for bid in eff:
        b = cat[bid]
        if bid != "transport_terminal" and (
            b.deposits or any(k not in cover for k in (*b.inputs, *b.outputs))
        ):
            makers.append(bid)
    crews = min(len(c.projects), max(0, labor) // r.crew)
    c.hour = {
        "scale": {b: scale(b) for b in eff},
        "staffed": staffed,
        "jobs": jobs,
        "free_workers": max(0, labor) - crews * r.crew,
        "cover": cover,
        "makers": [b for b in makers if scale(b)],
        "water": home_water,
        "power": home_power,
        "wages": wages,
        "crews": crews,
        "posts": posts["firm"] + posts["gov"] + crews * r.crew,
    }


def pay_households(w, c, source: str, gross: int) -> None:
    """Pay wages or labor services with income tax withheld once."""
    if not gross:
        return
    tax = flow(c.carry, "income_tax", gross * c.income_tax, PPM)
    w.ledger.move("wages", source, c.acct("home"), gross)
    w.ledger.move("income tax", c.acct("home"), c.acct("gov"), tax)
    c.tally("income", gross - tax)
    c.tally("receipts", tax)


def end_hour(w, c) -> None:
    r, led = w.rules, w.ledger
    pay_households(w, c, c.acct("payroll"), sum(c.hour["wages"].values()))
    c.tally("firm_cost", c.hour["wages"]["firm"])
    c.tally("gov_cost", c.hour["wages"]["gov"])
    c.tally("public_wages", c.hour["wages"]["gov"])
    c.tally("post_hours", c.hour["posts"])
    for owner in ("firm", "gov"):
        due = flow(c.carry, f"upkeep:{owner}", upkeep_per_day(w, c, owner), 24)
        paid = min(due, led[c.acct(owner)])
        pay_households(w, c, c.acct(owner), paid)
        c.tally(f"{owner}_cost", paid)
        c.tally(f"upkeep_due:{owner}", due)
        c.tally(f"upkeep_paid:{owner}", paid)
    burden = max(0, plots_used(w, c) - r.admin_free_plots) * r.admin_plot_cost
    due = min(flow(c.carry, "public_contract", r.public_contract + burden, 24), led[c.acct("gov")])
    led.move("public contract", c.acct("gov"), c.acct("firm"), due)
    c.tally("gov_cost", due)
    c.tally("firm_revenue", due)
    progress_projects(w, c, c.hour["crews"])
    c.hour = None


# --- minutes ----------------------------------------------------------------------------------------------


def run_span(w, c, k: int) -> bool:
    """Advance k minutes (1, or a multiple of 5). Returns False, changing nothing, if a limit could bind."""
    cat, carry, goods = w.catalog, c.carry, w.goods
    firm, gov = c.acct("firm"), c.acct("gov")
    stock, public = goods.stock[firm], goods.stock[gov]
    pool = dict(stock)
    space = storage_capacity(w, c) - stored(w, c)
    makers = c.hour["makers"]
    local = {res for b in makers for res in cat.buildings[b].outputs}
    plan = []
    for bid in makers:
        b = cat.buildings[bid]
        amount = c.hour["scale"][bid] * k
        run = PPM
        for res, rate in b.inputs.items():
            if not cat.resources[res].storable:
                continue
            have = pool.get(res, 0)
            if b.owner == "gov":
                have = min(have, max(0, w.ledger[gov] * LOT // c.prices[res] - 1)) + public.get(res, 0)
            if have <= 0:
                if k > 1 and res in local:
                    return False
                run = 0
                break
            need = (carry.get(f"in:{bid}:{res}", 0) + rate * amount) // PER_MINUTE
            if need > have:
                if k > 1:
                    return False
                run = min(run, have * PPM // need)
        for dep, rate in b.deposits.items():
            have = c.deposits.get(dep, 0)
            if have <= 0:
                run = 0
                break
            need = (carry.get(f"dep:{bid}:{dep}", 0) + rate * amount) // PER_MINUTE
            if need > have:
                if k > 1:
                    return False
                run = min(run, have * PPM // need)
        for res, rate in b.outputs.items():
            made = (carry.get(f"out:{bid}:{res}", 0) + rate * amount) // PER_MINUTE
            if run and made > space:
                if k > 1:
                    return False
                run = min(run, max(0, space) * PPM // made)
        if not run:
            continue
        amount = amount * run // PPM
        plan.append((bid, b, amount))
        for res, rate in b.inputs.items():
            if cat.resources[res].storable:
                need = (carry.get(f"in:{bid}:{res}", 0) + rate * amount) // PER_MINUTE
                pool[res] = max(0, pool.get(res, 0) - need)
        for res, rate in b.outputs.items():
            space -= (carry.get(f"out:{bid}:{res}", 0) + rate * amount) // PER_MINUTE
    if k > 5 and not _household_safe(w, c, k, pool, public, local):
        return False

    outputs = []
    for bid, b, amount in plan:
        for res, rate in b.inputs.items():
            if not cat.resources[res].storable:
                continue
            key = f"in:{bid}:{res}"
            q = flow(carry, key, rate * amount, PER_MINUTE)
            free = min(q, public.get(res, 0)) if b.owner == "gov" else 0
            take = min(q - free, stock.get(res, 0))
            carry[key] += (q - free - take) * PER_MINUTE
            if free:
                goods.remove(gov, res, free, "used")
            goods.remove(firm, res, take, "used")
            c.tally(f"used:{res}", free + take)
            if b.owner == "gov":
                cost = min(flow(carry, f"buy:{res}", take * c.prices[res], LOT), w.ledger[gov])
                w.ledger.move("public purchase", gov, firm, cost)
                c.tally("firm_revenue", cost)
                c.tally("gov_cost", cost)
                c.tally(f"want:{res}", q)
        for dep, rate in b.deposits.items():
            key = f"dep:{bid}:{dep}"
            q = flow(carry, key, rate * amount, PER_MINUTE)
            take = min(q, c.deposits[dep])
            carry[key] += (q - take) * PER_MINUTE
            c.deposits[dep] -= take
        for res, rate in b.outputs.items():
            outputs.append((res, flow(carry, f"out:{bid}:{res}", rate * amount, PER_MINUTE)))
        if "health_coverage" in b.capacity:
            c.tally("health", b.capacity["health_coverage"] * amount)
        if b.pollution:
            c.tally("pollution", b.pollution * amount)
    for res, q in outputs:
        goods.add(firm, res, q, "produced")
        c.tally(f"made:{res}", q)
    schools = c.hour["scale"].get("education_center", 0)
    if schools:
        people = cat.buildings["education_center"].capacity["education_coverage"]
        c.tally("education", people * schools * k)
    pumps = c.hour["scale"].get("water_plant", 0)
    c.tally("pollution", cat.buildings["water_plant"].pollution * pumps * k)
    c.minute += k
    if c.minute % 5 == 0:
        _consume(w, c, max(k, 5))
    return True


def _discretionary(w, c) -> int:
    """Consumer goods demand, milli-lots per day."""
    price = c.prices["consumer_goods"]
    factor = min(2 * PPM, max(PPM // 4, w.catalog.resources["consumer_goods"].price * PPM // price))
    base = c.population * w.rules.discretionary_base // 1000 * w.rules.stage_demand[c.stage - 1]
    return base * c.income_factor * factor // PPM**2


def _household_safe(w, c, k, pool, public, local) -> bool:
    food = (c.carry.get("home:food", 0) + c.population * k) // DAY
    if food > pool.get("food", 0) or public.get("food", 0):
        return False
    goods = (c.carry.get("home:consumer_goods", 0) + _discretionary(w, c) * k) // DAY
    have = pool.get("consumer_goods", 0)
    if goods > have and (have or "consumer_goods" in local):
        return False
    p = c.prices
    per_day = c.population * (p["food"] + p["water"] + p["power"]) // LOT + c.population * w.rules.rent
    per_day += _discretionary(w, c) * p["consumer_goods"] // LOT
    return w.ledger[c.acct("home")] > per_day * (k + 5) // DAY + 10_000


def _consume(w, c, k: int) -> None:
    """Households buy k minutes of needs in priority order: water, food, shelter, power, then extras."""
    r, carry, goods = w.rules, c.carry, w.goods
    home, firm, gov = c.acct("home"), c.acct("firm"), c.acct("gov")
    cash = w.ledger[home]
    to_firm = to_gov = 0

    def afford(price: int, unit: int, q: int) -> int:
        limit = cash * unit // price
        return q if q < limit else max(0, limit - 1)

    def utility(res: str) -> None:
        nonlocal cash, to_firm
        c.tally(f"want:{res}", flow(carry, f"need:{res}", c.population * k, DAY))
        q = afford(c.prices[res], LOT, flow(carry, f"home:{res}", c.hour[res] * k, DAY))
        cost = flow(carry, f"pay:{res}", q * c.prices[res], LOT)
        c.tally(f"got:{res}", q)
        cash -= cost
        to_firm += cost

    def retail(res: str, demand: int) -> None:
        nonlocal cash, to_firm, to_gov
        want = flow(carry, f"home:{res}", demand * k, DAY)
        q = afford(c.prices[res], LOT, want)
        c.tally(f"want:{res}", want)
        for actor in (firm, gov):
            take = min(q, goods.have(actor, res))
            if not take:
                continue
            q -= take
            goods.remove(actor, res, take, "consumed")
            cost = flow(carry, f"pay:{res}:{actor}", take * c.prices[res], LOT)
            c.tally(f"got:{res}", take)
            cash -= cost
            if actor == firm:
                to_firm += cost
            else:
                to_gov += cost

    utility("water")
    retail("food", c.population)
    occupied = min(c.population, beds(w, c)) * k
    paid_beds = afford(r.rent, DAY, occupied)
    rent = flow(carry, "rent", paid_beds * r.rent, DAY)
    c.tally("got:shelter", paid_beds)
    c.tally("want:shelter", c.population * k)
    cash -= rent
    to_firm += rent
    utility("power")
    retail("consumer_goods", _discretionary(w, c))
    w.ledger.post("household purchases", {home: -to_firm - to_gov, firm: to_firm, gov: to_gov})
    c.tally("firm_revenue", to_firm)
    c.tally("receipts", to_gov)


# --- day --------------------------------------------------------------------------------------------------


def _reprice(w, c, res: str) -> None:
    """Prices move at most 10% a day, up when stock runs short and down when it piles up."""
    r, ref = w.rules, w.catalog.resources[res].price
    demand = c.day.get(f"want:{res}", 0)
    if not demand:
        return
    cover = w.goods.have(c.acct("firm"), res) * PPM // demand
    low, high = r.price_low_cover * PPM, r.price_high_cover * PPM
    step = 0
    if cover < low:
        step = r.price_step * (low - cover) // low
    elif cover > high:
        step = -min(r.price_step, r.price_step * (cover - high) // high)
    price = c.prices[res] * (PPM + step) // PPM
    c.prices[res] = min(ref * r.price_ceiling // PPM, max(ref * r.price_floor // PPM, price))


def credit_limit(w, c) -> int:
    r = w.rules
    if len(c.receipts) < 7:
        return r.credit_initial_cap
    return sum(c.receipts[-7:]) * r.credit_share // PPM * 7


def _finance(w, c) -> None:
    r, led = w.rules, w.ledger
    gov, firm, home = c.acct("gov"), c.acct("firm"), c.acct("home")
    profit = c.day.get("firm_revenue", 0) - c.day.get("firm_cost", 0)
    if profit < 0:
        c.loss_carry -= profit
    else:
        relief = min(profit, c.loss_carry)
        c.loss_carry -= relief
        tax = min((profit - relief) * r.profit_tax // PPM, led[firm])
        led.move("profit tax", firm, gov, tax)
        c.tally("receipts", tax)
        dividend = (profit - relief - tax) * r.dividend_share // PPM
        floor = c.day.get("firm_cost", 0) * r.dividend_floor_days
        dividend = max(0, min(dividend, led[firm] - floor))
        led.move("dividend", firm, home, dividend)
        c.tally("income", dividend)
    if c.debt:
        interest = c.debt * r.credit_rate // PPM
        paid = min(interest, led[gov])
        led.move("interest", gov, "reserve", paid)
        c.defaults += paid < interest
        spare = led[gov] - 3 * c.day.get("gov_cost", 0)
        repay = min(c.debt, max(0, spare) * r.repay_share // PPM)
        led.move("repayment", gov, "reserve", repay)
        c.debt -= repay
        c.tally("debt_service", paid + repay)


def ratio(c, res: str) -> int:
    want = c.day.get(f"want:{res}", 0)
    return PPM if not want else min(PPM, c.day.get(f"got:{res}", 0) * PPM // want)


def real_gdp(w, c) -> int:
    """Value added at fixed reference prices: goods, delivered utilities, rent and public labor."""
    total = 0
    for res in w.catalog.resources.values():
        if res.storable:
            net = c.day.get(f"made:{res.id}", 0) - c.day.get(f"used:{res.id}", 0)
            if res.id == "medicine":  # an input to public care, which is valued at labor cost below
                net = c.day.get("made:medicine", 0)
        else:
            net = c.day.get(f"got:{res.id}", 0)
        total += net * res.price // LOT
    total += c.day.get("got:shelter", 0) * w.rules.rent // DAY
    return total + c.day.get("public_wages", 0) + c.day.get("build_labor", 0)


def _advance_stage(w, c, snap: dict) -> None:
    makers = [
        r for r in ("steel", "cement", "medicine", "consumer_goods", "machinery") if c.day.get(f"made:{r}")
    ]
    ready = min(snap["food"], snap["water"], snap["power"], snap["shelter"]) >= 900_000
    if c.stage == 1:
        ready = ready and c.completed + c.upgrades > 0 and c.trades > 0
    elif c.stage == 2:
        grown = snap["gdp"] * 100 >= w.baseline_gdp * 110
        ready = len(makers) >= 2 and grown and w.ledger[c.acct("gov")] >= 3 * c.day.get("gov_cost", 0)
    else:
        ready = False
    c.streak = c.streak + 1 if ready else 0
    if c.streak >= 3:
        c.stage, c.streak = c.stage + 1, 0


def end_day(w, c) -> None:
    r, goods = w.rules, w.goods
    _finance(w, c)
    for res in ("food", "medicine", "consumer_goods"):
        _reprice(w, c, res)
    for actor in ("firm", "gov"):
        food = goods.have(c.acct(actor), "food")
        goods.remove(c.acct(actor), "food", food * r.spoilage // PPM, "spoiled")
    for bid in c.bld:
        owner = w.catalog.buildings[bid].owner
        due = c.day.get(f"upkeep_due:{owner}", 0)
        paid = PPM if not due else c.day.get(f"upkeep_paid:{owner}", 0) * PPM // due
        now = c.condition.get(bid, PPM) + r.condition_step * (2 * paid - PPM) // PPM
        c.condition[bid] = min(PPM, max(r.condition_floor, now))
    drift = c.day.get("pollution", 0) * PPM // 10_000 // PER_MINUTE  # weight / 10,000 per day
    c.pollution = min(PPM, max(0, c.pollution + drift - r.natural_recovery))
    if "forest" in c.deposits:
        c.deposits["forest"] = min(w.deposit_size("forest"), c.deposits["forest"] + r.forest_regrowth)

    pop = c.population
    snap = {res: ratio(c, res) for res in ("food", "water", "power", "shelter")}
    # Doc 15 section 4: after a 24 h grace period a shortage lowers productivity, to half at worst.
    missing = PPM - sum(snap.values()) // 4
    c.productivity = PPM - missing // 2 if missing and c.short_days else PPM
    c.short_days = c.short_days + 1 if missing else 0
    snap["health"] = min(PPM, c.day.get("health", 0) * PPM // (pop * PER_MINUTE))
    snap["education"] = min(PPM, c.day.get("education", 0) * PPM // (pop * PER_MINUTE))
    snap["employment"] = c.day.get("post_hours", 0) * PPM // (24 * (pop // 2))
    snap["environment"] = PPM - c.pollution
    snap["welfare"] = sum(snap[k] * v for k, v in WELFARE.items()) // 100
    snap["gdp"] = real_gdp(w, c)
    _advance_stage(w, c, snap)
    snap.update(
        day=c.minute // DAY,
        stage=c.stage,
        gov=w.ledger[c.acct("gov")],
        firm=w.ledger[c.acct("firm")],
        home=w.ledger[c.acct("home")],
        debt=c.debt,
        defaults=c.defaults,
        profit=c.day.get("firm_revenue", 0) - c.day.get("firm_cost", 0),
        firm_cost=c.day.get("firm_cost", 0),
        gov_cost=c.day.get("gov_cost", 0),
        receipts=c.day.get("receipts", 0),
        debt_service=c.day.get("debt_service", 0),
        food_days=goods.have(c.acct("firm"), "food") * 100 // pop,
        handled=c.handled,
        plots=plots_used(w, c),
        tax=c.income_tax,
        clinics=c.count("clinic"),
    )
    score.rate(w, c, snap)
    season.remember(w, c, snap)
    c.history.append(snap)
    c.receipts = (c.receipts + [c.day.get("receipts", 0)])[-7:]
    income = c.day.get("income", 0) // pop
    c.income_factor = min(PPM * 3 // 2, income * PPM // r.income_reference)
    c.day = {}
    c.handled = 0
    if c.tax_next >= 0:  # doc 02 section 6: a new rate starts with a new day
        c.income_tax, c.tax_next = c.tax_next, -1


def advance(w, c, to: int) -> None:
    """Run the country up to minute `to`, which must be a multiple of five."""
    while c.minute < to:
        if c.hour is None:
            begin_hour(w, c)
        stop = min(to, (c.minute // HOUR + 1) * HOUR)
        while c.minute < stop:
            if run_span(w, c, stop - c.minute):
                break
            block = c.minute + 5
            if not run_span(w, c, 5):
                while c.minute < block:
                    run_span(w, c, 1)
        if c.minute % HOUR == 0:
            end_hour(w, c)
            if c.minute % DAY == 0:
                end_day(w, c)
