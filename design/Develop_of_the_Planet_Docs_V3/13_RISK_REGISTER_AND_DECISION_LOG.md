# Risk register and decision log V3
V2 historical decisions below remain relevant unless amended by V3. Original V1 and V2 preserved. Owner reviews proposed change set before committing.
| Risk | Severity | inherited / V3 response | Residual uncertainty |
|---|---|---|---|
| No win/progression goal | Critical | milestones, specialty ranks, persistent seasons | fun and score behavior untested |
| Economic model incomplete | Critical | separate household/firm/public budgets, explicit cash genesis and goods/wage rules | candidate rates require calibration |
| Unviable starting settlement | Critical | prebuilt essentials, finite stocks and comparable charter funds | geography and affordability simulations |
| Permanent incumbent dominance | Critical | age brackets, capacity/maintenance costs, reserve alternatives | alliances and wealth concentration |
| Multi-account/market manip | Critical | idempotent grants, reserve locks, physical GDP, verified deliveries, appeals | complex collusion detection |
| Inactive player loss | High | capped funded automation, 48h protection goals, no forcible takeover | crisis severity tuning |
| AI takeover unfairness | High | reserve charter vs succession, no new grants | slot supply/matching |
| Geography meaningless | High | delivered prices, routes, capacity, alternative resource access | transport friction |
| Spreadsheet UX | High | map-first visuals, tutorial, goals, brief | human accessibility and art cost |
| Unaffordable AI | High | rule/utility baseline, capped optional LLM plans | provider cost and quality |
| Low player density | High | 48 active pilot, AI trade with same constraints | liquidity and social community |
| Endless scope | High | core loop stage gates, war later | discipline and dependencies |
| Data corruption/outage | Critical | ledger, locks, immutable replay, restore tests | operational readiness |
| Commercial failure | High | validate fun, retention and fair cosmetics | no revenues assumed |

## Decision records
- V2-001 Retain accepted 2D map, 3D buildings, persistent worlds, virtual currency, AI integration, deterministic authority; initial 1,000,000 citizens, scale to up to 1,000 slots after testing.
- V2-002 Replace universal active unclaimed AI with reserve charter escrow + distinct active AI competitors; optional disclosed succession, no reset.
- V2-003 Multi-actor economy and fixed genesis currency envelope; virtual credit funded from reserve. Impacts 02,05,06,15.
- V2-004 Essential starter assets and clear units; 48-country pilot, candidate balance. Impacts 00,01,15.
- V2-005 Early simplified logistics and utility locality; no instant global electricity. Impacts 02,04,06.
- V2-006 Stage progression, age divisions, 60-day seasons without forced wipe; no paid power. Impacts 01,08,16.
- V2-007 Rule-based offline operation, utility AI and optional bounded LLM. Impacts 03,08,12.
- V2-008 Recovery and anti-domination: finite support, transparent restructuring, no reroll. Impacts 02,07,16.
- V2-009 Prioritize headless economics + playable vertical slice; generative AI and scope expansion later. Impacts 09,10,11.
## Validation/owner decisions
Confirm desktop-first pilot and charter branding, exact target concurrency, maximum operating expense, legal jurisdiction/privacy/age rating, accessibility/languages and moderation ownership. Numerical rates, recipes, availability, constraints and scoring weights are provisional test fixtures. No implementation agent may silently change them; propose change ID, rationale, old/new values, benchmark, affected docs, migration and owner approval. Any hold or conflicting rule must be disclosed.

## V3 decisions and new risks
- V3-001: war is a planned core product system post-economic gate; strategic region control, formation-level simulation; no individual people.
- V3-002: limited frontier conquest and non-coercive treaty purchase, protected homeland, 24h notice, bounded default settlement; developed/private or populated region transfers deferred.
- V3-003: full content catalogs 64 building types, 24 resources, 18 formation templates, 50 UI scenes; preserve 17 core, 57 starter buildings, 1M citizens, currency design.
- V3-004: original GLB asset pipeline and staged construction animation with responsive common GDScript client; device export support unverified.
- V3-005: all new rates, unit scores, deadlines, limits, plots and unlock stages are initial candidate balance, owner approval and playtesting required.
- V3-006 (owner approved 2026-12-24, rules version v3-stage0-2): three of four deposit types per location instead of all four; discretionary demand x1/x3/x6/x8/x10/x10 by civilization stage instead of constant; clinic and education center serve 200,000 people instead of 100,000. Evidence: docs/STAGE0_PROPOSALS.md. Impacts 02, 15, 19 and catalogs. No live data to migrate.
- V3-007 (owner approved 2026-12-24): the medicine part of the market-health gate measures clinic need supplied (≥90%), replacing on-time fill of all medicine orders, which failed at 18%. Correction: the evidence shown at approval overstated clinic supply; daily measurement gives 82.9% for days 1-30, so the new gate also fails in the first month. See docs/STAGE0_REPORT.md. Impacts 09.
- V3-008 (owner approved 2026-12-24): the part of a construction price not spent on materials or crew wages is paid to households as taxable contract labor. Evidence: with 0% paid to households, 86.9% of countries are solvent at 90 days against 99.6% with 100%. Impacts 02, 15.
- V3-009 (owner approved 2026-12-24, rules version v3-stage0-3): starter medicine 150 lots per charter instead of 60. Evidence: docs/EARLY_GAME_FIXES.md. Impacts 15. No live data to migrate.
- V3-010 (owner approved 2026-12-24): standard scripted players neither staff nor expand industries that lack inputs; the previous players remain as a separate "careless player" test. Stage 2 must warn a player when a building lacks inputs. This changes how the strategy target is measured, not the rules.
- V3-011 (owner approved 2026-12-24, rules version v3-stage2-1): each country may buy goods from the planetary reserve at 1.5 times the reference price, up to an equal share of the reserve (food 300 lots, stone 80, timber 50, medicine 15, fuel 10, machinery 4). A delivered purchase counts as the delivered trade required for civilization stage 2. Reason: without it no country can pass stage 1 before the market opens. Evidence: docs/STAGE2_PLAN.md, docs/STAGE2_REPORT.md. Impacts 02, 11, 15. Existing planets are moved with update-rules; balances and goods are kept.
- V3-012 (owner approved 2026-12-24): a planet with fewer than eight active countries gets computer-run countries, at most one country in six, so 40 of 48 stay free for people. They follow the scripts of the balance tests without a language model, use the same commands and limits as players, are labelled everywhere, belong to no user and sign no contracts. This brings a small part of Stage 5 forward. Impacts 03, 11, 12.
- V3-013 (owner approved 2026-12-24): the planetary reserve places no orders on the open market. It keeps selling only the equal share per country (V3-011). Impacts 02.
- V3-014 (owner approved 2026-12-24, rules version v3-stage3-1): supply contracts from civilization stage 2, at most 30 days, one delivery a day, payment set aside a day ahead, a deposit of 10% of the total value from each side. A missed delivery costs the side at fault 10% of its value; three misses end the contract. Impacts 02, 15.
- V3-015 (owner approved 2026-12-24, rules version v3-stage3-1): the autopilot may buy, sell, pause factories without materials and follow an approved building plan, within price and daily spending limits. It never borrows, changes taxes or signs contracts. Permission lasts 7 days. Impacts 02, 08.
- V3-016 (owner approved 2026-12-24, rules version v3-stage3-1): prices on the market and in contracts must lie between 50% and 200% of the reference price, and a country has at most 20 open orders. Impacts 02, 15.
- Evidence for V3-012 to V3-016: docs/STAGE3_PLAN.md, docs/STAGE3_REPORT.md. Existing planets are moved with update-rules; balances and goods are kept.
- V3-017 (owner approved 2026-12-24): the tutorial can be skipped and repeated, and is no condition for civilization stage 1. It runs on a private practice planet with computer-run neighbours, whose time moves only when its player says so. The practice planet is deleted afterwards. Impacts 08, 16.
- V3-018 (owner approved 2026-12-24, rules version v3-stage4-1): full contract points in the score need kept contracts with three different players, and one partner gives a third. A contract counts from a total value of 100,000 C. Impacts 16.
- V3-019 (owner approved 2026-12-24, rules version v3-stage4-1): the technology part of the score counts different kinds of upgraded buildings, with a target of five. Impacts 16.
- V3-020 (owner approved 2026-12-24, rules version v3-stage4-1): seasons last 60 planet days from the start of each planet and award titles and medals only. Computer-run countries are shown without a place. An age group with fewer than ten eligible players gets a ranking without awards. Impacts 16.
- V3-021 (owner approved 2026-12-24, rules version v3-stage4-1): the server records unusual trade between two players and holds the contract points involved until the owner decides with the admin command. Nothing is taken away and nobody is banned, and a price alone is never proof. Limits: goods worth 100,000 C sent in a circle, or 700,000 C of value given away, within seven days. Impacts 09, 16.
- V3-022 (owner approved 2026-12-24): the owner invites the testers, three to five people first. Until they have played, the first gate point of Stage 4 stays open. Impacts 09, 11.
- V3-023 (owner request 2026-12-24): the planet map shows detailed natural land (relief, forests, fields, rivers, lakes, plants) and zooms from the whole planet to the ground. The client invents this detail from the server's terrain, the same way every time. It has no effect on play: borders, deposits, land quality and terrain types still come from the server, and rivers are not yet hydropower sites. Impacts 08, 21.
- V3-024 (owner request 2026-12-24, rules version v3-stage4-2): 500 building places per country instead of 100, on land shown four times wider and higher. Stored maps, borders, deposits and land quality do not change; existing planets move with update-rules and keep every building. The extra public cost of 1,000 C a day for each place above 60 stays. Landscapes such as volcanoes, table mountains, jungle, savanna, swamp, tundra and oases are scenery drawn by the client. Evidence: simulation_lab/reports/stage4.json. Impacts 08, 15, 18, 20.
- V3-025 (owner request 2026-12-24): building places form one compact town in blocks of two by two with streets around them and a square at the capital, instead of being spread over the country. Buildings keep their plot numbers. Places have no economic effect. Streets, cars, parks, bridges and roads to deposits are scenery drawn by the client; transport rules do not change. Impacts 08.
- V3-026 (owner request 2026-12-24): each planet has a speed from 1 to 240 planet hours per real hour. New planets start at 1 (real time, doc 02). The owner's own planet runs at 60, so an hour takes a real minute and a day 24 minutes, and it pauses while the owner's game is closed. The speed is the same for everyone on a planet; players cannot change it. Rules, prices and results per planet hour do not change. Before a public planet runs faster than real time, check how fair it is to players who sleep or work. Impacts 02, 03, 08.
- Evidence for V3-017 to V3-022: docs/STAGE4_PLAN.md, docs/STAGE4_REPORT.md. The review limits in V3-021 were chosen from measurements while building, after the approval. Existing planets are moved with update-rules; balances and goods are kept.
Residual risks: complexity of economics and new service demand, early military dominance, unclear defense coverage, missing asset production, cross-platform rendering/asset pressure, and protected-zone adjudication bugs. Gate release on 09 and conflict scenarios. Resolve catalog conflicts by explicit change request and regenerate source. No assumption that advanced content, military assets or live war is implemented.
