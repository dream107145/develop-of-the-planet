# Expanded resource and service economy V3
**Status: proposed extension. Preserve the original 15-resource IDs, V2 starter charters and starter calculations in 15.** There are 24 resource definitions, 15 inherited + nine added. New production unlocks only after the relevant stage and release gate. V2 electricity is represented as power; all prices are virtual C per lot. catalogs/resources.json is reference data; quantities represented in integer milli-lots at runtime. Prices are valuation fixtures, not guaranteed market prices.

## 1. Additional resources
| ID | Resource | Reference C/lot | Purpose |
|---|---|---:|---|
| copper | Refined copper | 8,000 | electronics and industrial products |
| components | Advanced components | 15,000 | advanced equipment and fictional services |
| agri_inputs | Agricultural supply | 4,000 | agricultural productivity |
| energy_service | Advanced energy service bundle | 60,000 | fictional maintenance/service consumption for advanced energy; no real nuclear material process |
| land_equipment | Ground equipment bundle | 80,000 | generic formation installation |
| support_equipment | Support equipment bundle | 45,000 | logistics and formation installation |
| air_equipment | Air equipment bundle | 175,000 | air formation installation |
| naval_equipment | Naval equipment bundle | 220,000 | sea formation installation |
| defense_supplies | Generic defense supplies | 2,500 | abstract daily operating stock |

Production recipes, particularly military and energy ones, are **fictional game abstractions only**, not physical engineering or realistic manufacturing instructions. Restricted stock may be purchased through ledgered procurement contracts by eligible government/authorized enterprises; no anonymous self-trade, gifts or unfunded transfers. Military providers supply via the same conserved economy. Prices are versioned by season. Resource stage is first normal production availability, not prohibition on holding charter inventory; starter supplies and approved finite reserve trade remain available (medicine, machinery).

## 2. Goods versus service outputs
Catalog output keys distinguish stock (inventory increases only from funded production), network flow (local or transferred through connected infrastructure), and service/capacity. Service outputs are not stocks, money or commodities; never hoard, resell infinitely or convert automatically to cash.
| Service output | Units / allocation |
|---|---|
| beds | housed citizens; one available bed per household member; occupied beds only |
| health_coverage, education_coverage | people served per day; cap by service demand, staffing, stocks |
| storage_lots, cold_storage_lots | max warehoused lots; cold capacity reduces spoilage only for allocated goods |
| handling_lots | lots per day at each terminal; bound by actual shipment and origin/destination capacity |
| road_throughput | additional lots/day through road node, limited by downstream link/terminal |
| water_throughput, power_throughput | connected service-flow capacity; cannot generate water/power |
| retail_service, hospitality_service, passenger_service | actual client transactions/day, only funded households, external purchasers or procurement |
| research_points, compute_service | daily work units, limited to authorized funded projects; no infinite rank points |
| cleanup_service | actual paid cleanup work, bounded environmental recovery |
| admin_capacity | plot administration points; reduces marginal V2 expansion burden at most 30%, never creates land |
| command_slots, ground_slots, air_slots, naval_slots | active/reserved formation capacity; both operational command and base capacity bind |
| military_storage_lots | public restricted-material stock capacity, distinct from private inventory |
| military_handling | restricted resupply lots/day; route capacity also bounds |
| defense_service | abstract regional defense support; cap at 15% of defending formation score |
| repair_service | paid restoration work units/day; not goods or free completed repairs |
| diplomatic_service | bounded treaty processing support, no approval bypass or score grant |

Public services require appropriations. Actual delivery/usage determines coverage. Private service contracts debit identified purchasers and credit providers, subject to demand. Candidate pricing: retail 2 C per actual transaction, hospitality 100 C per guest-day, passenger 12 C per trip, compute 2,000 C per utilized unit. Retail consumer-goods input is part of a supplied bundle/service; a household pays for it once, not twice. These initial rates are uncalibrated.

## 3. Economic integration
- Inherited 17 types retain costs, staffing, upkeep and recipes in 15. The 47 additions have candidate values in 19/catalogs. Environment weights feed V2 pollution equation: daily change uses utilized positive weights divided by 10,000; negative cleanup only if actual eligible work performed, with bounded natural recovery. No real pollution units.
- Material, staffing, utility, budget, land and deposit constraints apply before output. Forest and fishing regeneration with explicit caps; ore, stone and fuel stocks finite. Transport terminal fuel only consumed when active.
- Multi-plot construction reserves a contiguous footprint. 17 core buildings retain one plot each so starter occupancy remains 57 (of 500 since V3-024). New types use 1–4 plots. Every occupied plot counts for the V2 administrative burden.
- Activate supply chain enabling copper/chemicals/agriculture, then electronics/components, then specialized services and equipment. Enable only recipes with viable input availability and funded demand.
- Government purchases from enterprise stocks; installs equipment in formation assets; pays daily public resupply and staffing. Every transfer, fee, payroll, refund and repair is ledgered. Defense commitments cannot breach essential reserve policy.
- Installed, damaged, in-repair and stock equipment are separate states; no double counting. Annexation never creates money or transfers private savings.
- Candidate prices and margins are not simulated. Cross-sector demand requires 7/30/90-day trials. Prove funded service and military demand instead of inventing buyers.

## 4. Release gating
Economic-core 17 buildings first; civilian expansion progressively. Defense buildings/production and formations require the limited-war release flag, minimum civilization stage and infrastructure. All new catalogs can be disabled without modifying V2 starter arithmetic.

## 5. Shared building upgrade, condition and removal rules
All 64 records have level 1 base stats and shared upgrade policy standard_capacity_v3, maximum level 3. Upgrade phase is feature-gated; candidate level 2 unlock = min(6, max(3, building_min_stage+1)); level 3 = min(6, max(4, building_min_stage+2)). Footprint unchanged; verify terrain/network capacity, workers and budget. 
| Rule | Level 1 | Level 2 | Level 3 |
|---|---:|---:|---:|
| Added one-time total contract cost vs original base (not previous level) | 100% initial | 35% | 65% |
| Upgrade duration vs original, ceil to 1 hour | original | 25% | 40% |
| Additional bill vs original materials, ceil each milli-lot | original | 35% | 65% |
| Nominal output/capacity vs base | 1.00 | 1.20 | 1.45 |
| Staff requirement vs base, ceil | 1.00 | 1.10 | 1.25 |
| Upkeep vs base | 1.00 | 1.15 | 1.30 |
Inputs scale with actual output, not just staff. No capacity beyond actual funded stocks/flow. During upgrade, candidate facility utilization ≤80%, with explicit service continuity forecast for essential facilities and no forced downtime. Integer capacity (beds, command/base slots, people) floors after multiplying; research/service allocation only actual delivered. For fixed renewable sites, output further limited by site potential/network. No stealth upgrade of protected land. 
Building state: construction queued/reserved/in-progress/paused/completed; operational/inactive/repairing/damaged; condition 0..1; level; approved layout; committed utilization; last tick and paid-through time. Condition affects utilization under 02, not legal ownership. Repair project quotes explicit money/material/labor and restores only after completed work; use versioned recovery costs and 21 visual states. Demolish after owner approval, reservation/contract settlement and forecast; cannot demolish protected founding essential capacity unless replacement verified. Release plots only after completion and move any salvage once into inventory using configured capped rule (candidate ≤10% original recoverable stock, no cash refund). No salvage before the original materials were consumed. 
