# Review closure matrix and validation V3
This document ties the prior review to concrete V2 changes. "Designed" means a specification exists; no executable game, calibrated model, economic experiment or actual human research was provided in V1. These changes mitigate weaknesses, not prove perfection.

| V1 weakness | V2 resolution | Acceptance evidence still required |
|---|---|---|
| Unclear success | six development milestones, three early specialties, composite/specialty standings, seasons | tutorial/objective comprehension; varied viable play styles |
| Runaway early wealth | age divisions, optional equal-start challenges, marginal costs, land/labor and service constraints | growth distribution and late join cohort comparisons |
| 1M people but no infrastructure | prebuilt essential facilities, stock buffer and charter cash | 72h scenario, all climates |
| Missing domestic economy | separate sector accounts, wages, demand, tax, budgets, cash and GDP accounting | money and goods golden tests, long-horizon actor solvency |
| Missing currency supply/credit | genesis escrow, finite reserve, ledgered credit, fee recycling | exact conservation; fee/reserve exhaustion tests |
| No bankruptcy recovery | bounded essential credit, nonessential freeze/restructure, funded supply alternatives | 7-day moderate crisis scenario, no grant loop |
| Weak geographical strategy | capacity/distance/ETA, local power/water, alternate sources | delivered-cost specialization and route failure |
| Spreadsheet gameplay | map feedback, progressive tutorial, concrete objectives | first-time playtest and usability results |
| Online time pressure | funded 48h automation, recurring orders, safe absence | paired manual vs automation outcomes |
| Expensive LLMs | deterministic baseline, utility AI, optional daily LLM caps | load/cost/fallback and AI parity |
| AI takeover fairness | reserve slots, separate active AI, informed legacy succession | claim/grant races and cohort stats |
| Thin multiplayer world | 48-country balanced pilot, trade contracts, rule AI | market liquidity and social interaction |
| Too much scope | gated vertical slices, delay complex warfare/finance | demo and explicit owner proceed gate |
| Pay-to-win risk | cosmetic only, universal core automation | audit entitlement and rank equality |
| Market exploits | reserves, delivered trades, physical GDP, age and partner eligibility | wash/collusion attacks, audit and appeal |

## Core scenario suite (implement before game scale)
S1 Charter survival: start across six viable geography seeds; close 72h, no direct gifts, verify paid needs and positive reserves. S2 Specialization: compare food, steel/cement/manufacturing, energy/logistics paths at equal age and seed; measure operating cash, welfare, actual trade and rank. S3 Import-dependent island: increase route cost/time, simulate disruption; alternate partner, local resilience/stock policy. S4 Liquidity shock: 25% trade agents inactive, no permanent monopoly or fake trades. S5 Offline: identical starting snapshot, scripted policy vs configured automation for 48h. S6 Moderately distressed economy: stock ≤0.5 day and negative burn; bounded credit and cost changes recover without repeated endowment. S7 Late join: compare same charter age early/late in live market; fixed grant, age division, disclosed availability. S8 AI takeover: owner inherits exactly same debt/cash/age/contract, no bonus; validate AI/human command equivalence. S9 Market race: duplicate claim/order/cancel/job, shipment loss/retry and partial fill; money and stock conservation. S10 Abuse: self/circular trades, cash transfer, GDP inflation and fake score events; verify rejection/holds. S11 LLM outage/injection: untrusted chat and prohibited proposal, no change to engine plus bounded fallback. S12 Scale: seeded 48 then 100 then 1,000 countries, 90-day storage extrapolation and restore test.

## Suggested experiment reporting format
Run ID / commit / config hash / seed / participants / simulated real-days / scenarios / rule version / base-price version. Per cohort and nation: food-water-power-shelter coverage, household affordability, firms' gross margin and free cash, treasury debt/service/receipts, GDP per capita, workforce, trade fulfillment, transport capacity, price volatility, top-decile net worth concentration, achievements and active-time parity. Report median, p10/p90, maximum violations, failures and why; comparisons same seeds and policy constraints. Hard gates in 09. Record actual tests executed, not just spec checks.

## Final readiness verdict
Design is substantially stronger than V1, but production readiness requires numeric economic calibration, architecture implementation, security validation and evidence real people enjoy the loop. The first work item is 11 Stage 0, not an immediate 1,000-player launch. No developer should interpret the provisional numerical parameters as tested gameplay.

## V3 additional release conditions
V2's originally delayed warfare becomes a planned core product feature but stays gated behind the economic alpha. Resource-frontier conflicts introduce meaningful rivalry, region-level ownership and actual resource-access incentives; protections, cooldowns, budget and noncombat ranking prevent easy domination. New scenario suite: formation installation and stock reconciliation, war outcome replay, title vs control invariants, peaceful economy viability, 48h offline/notice handling, repeated exploit and protected-region tests. Validate each new asset and responsive client export. See 09, 20 and static catalog checks. The design-only packages and fixture arithmetic checks do not demonstrate game engine or asset readiness.
