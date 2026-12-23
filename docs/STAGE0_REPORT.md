# Stage 0 report: does the economy work?

**Short answer:** yes, as a base to build on. Countries stay supplied and solvent, and money and goods always reconcile. One target fails (medicine deliveries in the first 30 days), and the game needs stronger reasons to trade and to keep growing.

**What was run:** 30 random planets per main scenario, with scripted players, for up to 90 simulated days. Rules version `v3-stage0-1`, configuration `7d295a6188c8`. Full numbers are in `simulation_lab/reports/stage0.json`.

**How far to trust it:** these are scripted players following five fixed plans, not people. The results show that sensible play is viable. They do not show that the game is fun, or that a clever player cannot break it. The engine also relies on rules the specs leave open, listed in [STAGE0_ASSUMPTIONS.md](STAGE0_ASSUMPTIONS.md).

## Must-pass checks

| Check | Result |
|---|---|
| Total money always equals the amount created at the start | Pass |
| No negative cash or stock | Pass |
| Same seed gives the same result, including after a stop and restart | Pass |
| The worked day in doc 15 is reproduced exactly (+4,512 / −5,400 / +888 C) | Pass |

These are covered by 45 automated tests, including randomized play with retries, lost cargo and restarts.

## Balance targets (doc 09)

| Target | Needed | Measured | Result |
|---|---|---|---|
| Countries covering 90% of each essential need for the first 72 h | 95% | 100% | Pass |
| Countries solvent for 30 days | 90% | 100% (also at 90 days) | Pass |
| Viable strategies: firms profitable over the last 7 days | 3 | 5 of 5 | Pass |
| Median score gap between location types, day 30 | at most 15% | 0.4% | Pass, but see finding 2 |
| 48 h of automation compared with manual play | within 10% | welfare −1.8%, treasury +0.1% | Pass |
| Distressed countries recovered within 7 days | 80% | 96% | Pass |
| Late joiners compared with founders at the same age | within 15% | 4.0% | Pass |
| Essential orders delivered on time: food | 90% | 100% (island scenario; nobody else needed food) | Pass |
| Essential orders delivered on time: medicine | 90% | 18% over 90 days | **Fail** |

"Recovered" means needs are covered, there is no default, and cash lasts at least three days at the current rate of loss (the doc 02 warning level). Under a stricter test, where firms must also hold at least as much cash as at the start of the recovery, only 31% pass.

Other stresses, all with 100% of countries solvent and every need at least 90% covered:
- a five-day power shortage (worst single need: 96.4%)
- a five-day drought
- five days with no trading
- a quarter of players inactive
- island countries that must import about 40% of their food at triple freight cost

## Findings

**1. Medicine is scarce until laboratories open.** Orders arriving on time were 1% in week one, 9% up to day 30, and 100% after that. Clinics still received at least 95% of what they needed, because starting stock lasts 30 days. The unfilled orders were mostly players trying to build a 10-day buffer.

**2. Trade and geography matter too little.** By day 90 a typical country buys about 53 lots a week, while its terminal can handle 7,000. Apart from the islands, nobody needed to import food. Location types end within 0.4% of each other. This is fair, but it works against the design goal that geography makes trading partners valuable.

**3. Growth stops around day 30.** Daily output per person goes from 3.57 C at the start to about 4.1–4.2 C on day 30, and is still only 4.1–4.4 C on day 90. Household needs are fixed, so once they are met there is nothing more to sell. Construction trade also dries up once players finish their building plans. The players are partly responsible, since their plans are finite.

**4. Full public care is not affordable.** Clinics and schools for all 1,000,000 people cost about 1.7M C a day in public spending. Income tax at the 25% maximum raises about 1.2M C. Most players raised tax to 22–25% and still reached only 40–60% health coverage.

**5. Doing nothing is safe but weak.** Inactive countries survive 90 days, but score 57 against about 80 and never pass stage 1. Acting in only a quarter of sessions still scores 78, which fits the goal of short visits.

**6. Speed is not a concern yet.** One country runs 90 days in about 0.4 seconds with no player activity.

The choice of who receives construction margins (assumption A1) moves money between firms and households but did not affect solvency at 0%, 50% or 100%.

## Proposed changes

Four changes were proposed for these findings and have since been tested. See [STAGE0_PROPOSALS.md](STAGE0_PROPOSALS.md) for the results and recommendation. None has been applied.

## Not covered

- AI takeover, abuse, LLM and 1,000-country scenarios (planned for later stages)
- Supply contracts, population growth, war and the 47 expansion buildings
- Clever or hostile human play
- Alternating many small orders to exploit rounding, or coordinated trading between accounts

## Recommendation

Proceed to Stage 1. It builds the map, login and server, and does not depend on these balance numbers. The rule changes should be settled before Stage 2, when players start building.
