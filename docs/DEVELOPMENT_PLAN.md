# Develop of the Planet: development plan

**Status:** approved by the owner on 2026-12-23, including decisions D1–D3. Stage 0 is complete and all its balance targets pass: see [STAGE0_REPORT.md](STAGE0_REPORT.md). Stage 1 is built: see [STAGE1_REPORT.md](STAGE1_REPORT.md). Stage 2 is approved: see [STAGE2_PLAN.md](STAGE2_PLAN.md). Stage 2 is built: see [STAGE2_REPORT.md](STAGE2_REPORT.md). Stage 3 is approved: see [STAGE3_PLAN.md](STAGE3_PLAN.md). Stage 3 is built: see [STAGE3_REPORT.md](STAGE3_REPORT.md). Stage 4 is approved: see [STAGE4_PLAN.md](STAGE4_PLAN.md). Stage 4 is built, but not yet tested with real people: see [STAGE4_REPORT.md](STAGE4_REPORT.md). Stage 5 is approved: see [STAGE5_PLAN.md](STAGE5_PLAN.md).

**Source of truth:** the V3 specs in `design/Develop_of_the_Planet_Docs_V3/` ("doc 02" means the file starting `02_`). The images in `design/scenes/` guide visual style and layout only. Where they conflict with the specs, the specs win.

## 1. Stages

Order and exit gates follow doc 11. Each stage ends with a demo, test results and an owner decision to proceed or hold.

| Stage | We build | We move on when |
|---|---|---|
| 0. Rules and lab | Economy engine with no UI, scripted players, balance reports | Money and goods always reconcile; 7/30/90-day balance results are reviewed |
| 1. Playable foundation | Godot map, FastAPI server, PostgreSQL/PostGIS, login, claiming a country | Two users racing for one country produce exactly one owner |
| 2. Domestic loop | Construction, production, wages, policy, welfare, recovery, and a clear warning when a building lacks materials (V3-010) | A country survives 72 h, and 48 h offline |
| 3. International economy | Order book, shipping, contracts, autopilot | Trades settle exactly, including partial fills and retries |
| 4. Goals and competition | Civilization stages 1–3, rankings, seasons, tutorial | New players finish the core task unaided |
| 5. Closed alpha | 48 countries (24 human invitations, 24 AI), moderation, monitoring | QA, security and load gates pass |
| 6. AI advisor and diplomacy | Optional LLM advice, news, richer treaties | No unauthorized actions or invented facts; cost is capped |
| 7. Limited war, then 100 countries | Ground-only frontier wars | Closed war tests pass; peaceful play stays viable |
| 8. Scale | 1,000 countries | Load and restore tests pass |
| 9. Advanced systems | Air/sea, finance, alliances | Each addition is approved separately |

Stages 1–9 get their own detailed plan when the stage before them passes.

## 2. Stage 0 scope

**Goal:** find out whether the economy works before spending effort on a client or server.

**Included:** the 17 core buildings and the resources they use, one planet, up to 48 countries, scripted players.

**Not included:** UI, network API, database, login, LLMs, war, research, the 47 expansion buildings, population growth and migration.

**Technology:** Python 3.11, standard library at runtime, pytest and ruff for development, plus `hypothesis` for randomized tests (not installed yet). Money and quantities are integers; the engine uses no floating point for them.

**Layout** (from doc 10):

```
server/app/domain/     economy rules, no I/O; reused by the Stage 1 server
server/tests/          unit, randomized and scenario tests
simulation_lab/        starter fixtures, scripted players, scenarios, reports
```

Building and resource data is loaded from the existing design catalogs, not copied into code.

## 3. Stage 0 milestones

| # | Milestone | Tickets | Done when |
|---|---|---|---|
| M0 | Project setup: branch, tooling, CI, catalog loader | R-001 | Tests run in CI; bad or unknown catalog IDs are rejected |
| M1 | Money and goods ledgers, one-time country activation | R-002, R-003 | Random operations never create or lose money or goods; a second activation has no effect |
| M2 | One country's daily economy: utilities, labor, production, wages, tax, household purchases, welfare | R-004, R-005 | The worked day in doc 15 is reproduced exactly: households +4,512 C, firms −5,400 C, treasury +888 C |
| M3 | Construction, upgrades, maintenance, reserve credit | R-005, part of R-010 | Costs are charged once; cancelling returns only unspent funds |
| M4 | Multiple countries: order book, escrow, shipping | R-007 | Partial fills, cancellations and failed deliveries all reconcile |
| M5 | Repeatability: retry, restart and catch-up | R-008 | A run that is stopped and resumed ends with the same state hash as an uninterrupted run |
| M6 | Scripted players and experiments | R-006 | At least 30 seeds per main profile over 7, 30 and 90 days, with a written report |

M6 covers doc 17 scenarios S1–S7 and the engine parts of S9. AI takeover, abuse, LLM and 1,000-country scenarios wait for the stages that build those features.

R-009 (starter map and tutorial) moves to Stages 1 and 4 because it needs a client.

## 4. Stage 0 exit gates

**Must pass**
- Total money equals the amount created at genesis in every test.
- No negative cash or stock, except recorded debt.
- The same seed and configuration always give the same result.

**Measured against the doc 09 targets**
- At least 95% of reasonable starts cover 90% or more of each essential need for 72 h.
- At least 90% of reasonable players survive 30 days without emergency default.
- At least three different strategies are viable.
- The median 30-day progression gap between locations is 15% or less.
- 48 h of automation lands within 10% of manual play.
- At least 80% of moderately distressed countries recover within 7 days.
- At least 90% of funded, reasonably priced essential orders arrive on time.
- Median progression at equal country age is within 15% for early and late joiners.

If a balance target fails, the report says so and proposes a change with old and new values. Balance numbers and targets change only with owner approval.

## 5. Decisions made before Stage 0

The owner accepted the recommended answers.

| # | Question | Why it matters | Recommendation |
|---|---|---|---|
| D1 | Are workers paid in full when a plant runs below capacity? | Starter water and power plants make more than is needed. If pay follows output, household income falls about 204,000 C/day short of essentials, instead of 4,512 C above. | Pay all scheduled posts. Owners save wages by lowering the staffing target. This matches the doc 15 example. |
| D2 | One household account per country, or several income groups? | Only 35% of the workforce has a job at the start, so separate groups would leave many people unable to buy essentials. | One pooled account for Stage 0. Report this as a limitation and revisit it in Stage 2. |
| D3 | Should Stage 0 include trade, which doc 11 places in Stage 3? | The specialization, market and late-joiner gates cannot be measured without it. | Yes, engine only. Stage 3 adds the player-facing version. |

## 6. Known balance risks to measure

These are not changed in advance; the simulation will show how serious they are.

- **Food slowly runs down.** Farms produce exactly what people eat, but stored food spoils at 0.5% a day. With no action, the 3-day reserve falls to about 2.6 days by day 30 and 1.9 by day 90.
- **Medicine runs out on day 30** unless the player imports it or builds a laboratory, which unlocks at stage 2.
- **Firms start with a small daily loss** of 5,400 C, so growth has to come from investment or exports.
- **Simulation speed is unknown.** A 90-day run with 48 countries is about 6.2 million country-minutes. We measure speed in M2 and optimize only if M6 would be impractical.

**For Stage 7, not now:** a 60-to-40 attack gains 96 control points in the 6-hour contest limit, but victory needs 100. An attacker starting from zero needs an advantage of about 1.53 to 1. The specs must say whether progress carries over between contests.

## 7. Working rules

- Work happens on a branch, with one reviewable change per milestone. The owner approves merges.
- Tests are written from the specs, not from the code's own output.
- Reports list what was actually run, including failures.
- Before Stage 1, Godot 4 and PostgreSQL/PostGIS (or Docker) must be installed. None were found on the command path of the current machine.
