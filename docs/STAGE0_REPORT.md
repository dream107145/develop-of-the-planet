# Stage 0 report: does the economy work?

**Short answer:** yes, as a base to build on. Countries stay fed, powered, solvent and supplied with medicine, and money and goods always reconcile. All balance targets pass with sensible players. Careless players still run into company losses in the first month.

**What was run:** 30 random planets in most scenarios (10 in the player-activity, careless-player and contractor tests), with scripted players, for up to 90 simulated days. Rules version `v3-stage0-3`, configuration `5a4b914ed541`. Full numbers are in `simulation_lab/reports/stage0.json`.

**How far to trust it:** these are scripted players following five fixed plans, not people. The results show that sensible play is viable. They do not show that the game is fun, or that a clever player cannot break it. The engine also relies on rules the specs leave open, listed in [STAGE0_ASSUMPTIONS.md](STAGE0_ASSUMPTIONS.md).

## Must-pass checks

| Check | Result |
|---|---|
| Total money always equals the amount created at the start | Pass |
| No negative cash or stock | Pass |
| Same seed gives the same result, including after a stop and restart | Pass |
| The worked day in doc 15 is reproduced exactly (+4,512 / −5,400 / +888 C) | Pass |

These are covered by automated tests, including randomized play with retries, lost cargo and restarts.

## Balance targets (doc 09)

| Target | Needed | Measured | Result |
|---|---|---|---|
| Countries covering 90% of each essential need for the first 72 h | 95% | 100% | Pass |
| Countries solvent for 30 days | 90% | 100% (also at 90 days) | Pass |
| Strategies with profitable companies over the last 7 days | 3 | 5 of 5 at days 30 and 90 | Pass, see finding 2 |
| Clinic medicine need supplied | 90% | days 1–30: 97.9%; days 31–90: 98.2% | Pass |
| Median score gap between location types, day 30 | at most 15% | 1.2% by terrain, 4.7% by deposits | Pass |
| 48 h of automation compared with manual play | within 10% | welfare −0.04%, treasury −0.1% | Pass |
| Distressed countries recovered within 7 days | 80% | 100% | Pass |
| Late joiners compared with founders at the same age | within 15% | 2.9% | Pass |
| Essential orders delivered on time: food | 90% | 99.9% (island scenario; nobody else needed food) | Pass |

"Recovered" means needs are covered, there is no default, and cash lasts at least three days at the current rate of loss (the doc 02 warning level). Under a stricter test, where firms must also hold at least as much cash as at the start of the recovery, 75% pass.

Other stresses, all with 100% of countries solvent and every need at least 90% covered:
- a five-day power shortage (worst single need: 96.4%)
- a five-day drought
- five days with no trading
- a quarter of players inactive
- island countries that must import about 40% of their food at triple freight cost

"Every need" here means food, water, power and shelter. It does not include health care.

## Findings

**1. The medicine shortage is fixed.** Starting medicine rose from 60 to 150 lots (V3-009). On average, clinics fall below 90% of their need only on day 2 (87.5%).

**2. Company profits depend on how people play.** The standard scripted players now watch their materials (V3-010). The old "careless" players staff and build workshops that have no timber. With them, only 1 of 5 strategies is profitable at day 30, though all recover by day 90 and 99.6% of countries stay solvent. So the target passes because the test players improved, not because the rules did. The "builder" strategy only just breaks even at day 30. Stage 2 must warn players when a building lacks materials.

**3. Trade matters.** A typical country buys about 500 lots a week. About 87% of it is timber for consumer goods workshops, so forests are the most useful deposit for now.

**4. Full public care is affordable.** The typical country reaches 100% health coverage by day 90. Tax is still at or near the 25% maximum.

**5. Doing nothing is safe but weak.** Inactive countries survive 90 days, but score 57 against about 84 and never pass stage 1. Acting in only a quarter of sessions still scores 82.

**6. Contractor payments (A1) no longer decide solvency.** With 0%, 50% or 100% of the extra building price going to households, all countries stay solvent. The owner confirmed 100% (V3-008). Under rules `v3-stage0-2`, with careless players, 0% had left only 86.9% solvent.

## History

| Rules | Main change | First-month result |
|---|---|---|
| `v3-stage0-1` | Specs as written | Trade and geography barely mattered |
| `v3-stage0-2` | Three deposit types, demand by stage, wider clinics and schools | Medicine 82.9%; 1 of 5 strategies profitable at day 30 |
| `v3-stage0-3` | More starting medicine; standard test players watch their materials | All targets pass |

Tests behind these changes: [STAGE0_PROPOSALS.md](STAGE0_PROPOSALS.md) and [EARLY_GAME_FIXES.md](EARLY_GAME_FIXES.md).

## Correction

An earlier version of this report said clinics received at least 95% of the medicine they needed. That was wrong. It looked only at the weeks ending on days 7, 30 and 90 and missed the shortages between them. The suite now measures every day.

The medicine target itself was changed by the owner on 2026-12-24 (decision V3-007), partly on the basis of that wrong figure. Before the change it counted stockpile orders delivered on time, which also failed, at 18%.

## Suggested next test

**Hospital and university:** clinics and schools now serve twice as many people, so the later hospital (350,000 people for 8M C) and university (250,000 for 9M C) look like poor value beside them (200,000 for 1.4M C). Rebalance them before the expansion buildings arrive.

## Not covered

- AI takeover, abuse, LLM and 1,000-country scenarios (planned for later stages)
- Supply contracts, population growth, war and the 47 expansion buildings
- Clever or hostile human play
- Alternating many small orders to exploit rounding, or coordinated trading between accounts

## Recommendation

Continue Stage 1. Before Stage 2, plan the missing-materials warning.
