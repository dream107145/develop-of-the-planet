# Stage 0 report: does the economy work?

**Short answer:** yes as a base to build on, but the first six weeks need rebalancing. Countries stay fed, powered and solvent, and money and goods always reconcile. Two things fail in the first month: clinics run short of medicine, and most countries' companies lose money for about two weeks.

**What was run:** 30 random planets in most scenarios (10 in the player-activity and contractor tests), with scripted players, for up to 90 simulated days. Rules version `v3-stage0-2`, configuration `f9b47bdb5a91`. Full numbers are in `simulation_lab/reports/stage0.json`.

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
| Countries solvent for 30 days | 90% | 100% (99.8% at 90 days) | Pass |
| Strategies with profitable companies over the last 7 days | 3 | day 30: **1 of 5**; day 90: 5 of 5 | **Fails at day 30** |
| Clinic medicine need supplied | 90% | days 1–30: **82.9%**; days 31–90: 95.4% | **Fails in the first month** |
| Median score gap between location types, day 30 | at most 15% | 0.4% by terrain, 1.0% by deposits | Pass |
| 48 h of automation compared with manual play | within 10% | welfare −0.5%, treasury −0.1% | Pass |
| Distressed countries recovered within 7 days | 80% | 100% | Pass |
| Late joiners compared with founders at the same age | within 15% | 13.1%, in the late joiners' favor | Pass, narrowly |
| Essential orders delivered on time: food | 90% | 99.9% (island scenario; nobody else needed food) | Pass |

"Recovered" means needs are covered, there is no default, and cash lasts at least three days at the current rate of loss (the doc 02 warning level). Under a stricter test, where firms must also hold at least as much cash as at the start of the recovery, 60% pass.

Other stresses, all with 100% of countries solvent and every need at least 90% covered:
- a five-day power shortage (worst single need: 96.4%)
- a five-day drought
- five days with no trading
- a quarter of players inactive
- island countries that must import about 40% of their food at triple freight cost

"Every need" here means food, water, power and shelter. It does not include health care.

## Findings

**1. Clinics run short of medicine twice.** On average they got under 90% of their need on days 9–17, with a low of 42% on day 11, and again on days 27–42, with a low of about 76%.
- The first shortage also happens under the old rules. Players build four or five clinics early, but the starting medicine lasts one clinic 30 days.
- The second appears only under the new rules. The cause has not been isolated.

**2. Most countries' companies lose money from day 21 to day 36.** The typical loss peaks at about 0.4M C a day, then profits recover to about 0.7M C, twice the level under the old rules. This dip came with the new rules. It overlaps the period when countries reach stage 3 and build new industries, but the cause has not been isolated.

**3. Trade now matters.** A typical country buys about 535 lots a week, up from 53. About 89% of it is timber for consumer goods workshops, so forests are the most useful deposit for now.

**4. Late joiners do better than founders did.** At the same age they score 84 against 73, because they skip the founders' day-30 slump and join a working market. Fixing findings 1 and 2 should narrow this.

**5. Full public care is now affordable.** The typical country reaches 100% health coverage by day 90 with a growing treasury. Tax is still at or near the 25% maximum.

**6. Doing nothing is safe but weak.** Inactive countries survive 90 days, but score 57 against about 83 and never pass stage 1. Acting in only a quarter of sessions still scores 81.

**7. The result now depends on an open rule.** Assumption A1 says households receive the part of building prices not spent on materials or crew wages. With none of it going to them, only 86.9% of countries stay solvent for 90 days, against 99.6% with all of it. Under the old rules this choice made no difference to solvency. The owner confirmed A1 on 2026-12-24 (V3-008).

## Correction

An earlier version of this report said clinics received at least 95% of the medicine they needed. That was wrong. It looked only at the weeks ending on days 7, 30 and 90 and missed the shortages between them. The suite now measures every day. The old-rule comparison above comes from a separate 12-planet run.

The medicine target itself was changed by the owner on 2026-12-24 (decision V3-007), partly on the basis of that wrong figure. Before the change it counted stockpile orders delivered on time, which also failed, at 18%.

## Suggested next tests

None of these is applied. Each needs a simulation test and then owner approval.
1. **Medicine:** give each country enough starting medicine for the clinics it will build, or let laboratories open earlier.
2. **Day 21–36 losses:** find the cause first, then test a smoother rise in demand between stages 2 and 3.
3. **Hospital and university:** clinics and schools now serve twice as many people, so the later hospital (350,000 people for 8M C) and university (250,000 for 9M C) look like poor value beside them (200,000 for 1.4M C).

## Not covered

- AI takeover, abuse, LLM and 1,000-country scenarios (planned for later stages)
- Supply contracts, population growth, war and the 47 expansion buildings
- Clever or hostile human play
- Alternating many small orders to exploit rounding, or coordinated trading between accounts

## Recommendation

Continue Stage 1. It builds the map, login and server, and does not depend on these balance numbers. Fix the first six weeks before Stage 2, when players start building.
