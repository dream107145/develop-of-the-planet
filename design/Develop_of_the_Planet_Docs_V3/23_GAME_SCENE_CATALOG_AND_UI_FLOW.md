# V3 complete game UI catalog — 50 proposed scenes
All screens share original geography, models, icons and terminology; no person models. Map views use the same authoritative country and region state rather than separate inconsistent worlds. Desktop/web target 16:9, mobile map landscape and management portrait as appropriate. Main top bar: date, treasury, population, essential service alert and welfare; left navigation Planet, Country, Construction, Economy, Marketplace, Technology, Military, War, Diplomacy, Rankings; selected object inspector; mobile bottom navigation and collapsible drawers. No hidden real-time advantage for desktop. UI actions always show preview/confirmation or pending server status, not fabricated results. 
Example world for screenshots only: Nova Terra/Northhaven, East Reach, Iron Vale, Coastal Union, Day 18, treasury 120.8M C, population 1.02M, welfare 68. The actual charter uses V2 starting assets. 
| ID / scene | Main canvas and selected information | Primary action / transition |
|---|---|---|
| 01 Main menu | original planet from space, title, continue/new | continue / select planet |
| 02 Login | auth fields, registration and recovery | verified sign-in |
| 03 Planet selection | planet globes, capacity and age, world rules | Explore planet |
| 04 Global planet map | regions/country borders, nav overlays | inspect charter/country |
| 05 Country selection | eligible charter, terrain, assets and risk | review charter |
| 06 Country creation | name, fictional flag, capital, focus, starting grant | confirm charter exactly once |
| 07 Tutorial | starter farms, housing, energy and guided plot | complete practice project and trade |
| 08 Country overview | dominant map, briefing, essential coverage, visible progress | select region, city or facility |
| 09 Region management | boundary, residents, plots, deposit and access | inspect development options |
| 10 City management | modern buildings/roads, service coverage | build or review service |
| 11 Resource map | geography and reserves, stock/deposit distinction | inspect resource site |
| 12 Building catalog | filter by type/stage, model icon and cost/duration | choose type |
| 13 Building placement | ghost footprint, connectivity, site validity, reserved quote | preview and confirm |
| 14 Construction progress | partial model, material stock, progress and queue | inspect, pause/cancel |
| 15 Building operations | utilization, staffing, inputs/outputs, upkeep, condition | repair or management action |
| 16 National economy | separate government/enterprise/household accounts and GDP | inspect sector |
| 17 Production chains | type-linked input/output graph and bottlenecks | adjust/expand capacity |
| 18 Resource inventory | actual stock, reservations, consumption, shortages; flows separate | set reserve or acquire |
| 19 Population | aggregate cohorts, labor force and wages | review employment policy |
| 20 Welfare | regional water/food/housing/health/education/environment | improve service |
| 21 Government finance | receipts, spending, liabilities, budget and cash runway | preview appropriation |
| 22 Policies | tax/public service/tariff controls, effective date and forecast | confirm change |
| 23 Marketplace | commodity price chart, book and routes | choose trade order |
| 24 Trade order | quantity, price, max delivered cost, fee, ETA | reserve and submit |
| 25 Transportation | shipment route, actual capacity, pending delivery status | inspect shipment |
| 26 Supply contracts | partner, resource, schedule and collateral | draft/approve terms |
| 27 Technology tree | tech prerequisites and options | select research |
| 28 Research project | funded progress, cost, work units and benefits | confirm funding |
| 29 Civilization progression | six stages, current conditions, next milestone | inspect objectives |
| 30 Rankings | age division, versioned NDI and specialty history | compare eligible peers |
| 31 AI advisor | factual briefing, alternatives and forecasts | review legal recommendation |
| 32 Military command | bases, formation badges, budget/slots/readiness | inspect formation/order |
| 33 Formation management | representative model, equipment, cohort posts, score and status | reserve assembly/assign |
| 34 Military production | fictional equipment and procurement queues | fund production or purchase |
| 35 Military logistics | abstract route and stock transfer, funded supplies | reserve authorized resupply |
| 36 War declaration | eligible target region, objectives, legal ownership, notice and costs | explicit approval |
| 37 Mobilization | formation status, countdown, route validity | confirm allowed assignment |
| 38 Active battle | same regional map, contested overlay, control and phase | review status/ceasefire |
| 39 Occupation | controller vs legal owner, deposit and permitted claims | review settlement options |
| 40 Peace negotiation | objective-region transfer preview and approved terms | sign/withdraw |
| 41 Reconstruction | funded repairs, temporary condition overlays, service recovery | queue repair work |
| 42 Diplomacy overview | fictional countries, relation/status and agreements | choose proposal |
| 43 Treaty management | structured clauses, counterpart, obligations and approvals | propose/accept |
| 44 Shared projects | multi-country infrastructure, contributions and capped benefits | authorize contribution |
| 45 Planetary news | verified chronological events and map snapshots | inspect source event |
| 46 Notification center | actionable priority, timestamps and status | inspect/acknowledge |
| 47 Offline automation | capped preauthorization, reserve policies, defensive rules | enable/modify policy |
| 48 Economic recovery | deficits, funded relief, debt and repair plan | approve permitted action |
| 49 Settings | graphics, audio, resolution, input, accessibility, language | save preferences |
| 50 Profile | national flag, heritage, seasonal achievements, account | inspect records |

## Flow and phase gates
Main menu → auth → planet/charter → tutorial → country overview. The country hub links region, city, building placement and operations; economy links resource inventory, trade and treasury; research and progression open with stages; diplomacy contracts earlier than conflict. The War room phase navigator reflects actual server state and deadlines, not a player-controlled time slider. No page should promise a disabled function. Advanced screens may be hidden behind release/stage prerequisites. The economic slice covers core pages first; limited war adds 32–41, with air/sea and developed-territory extension further gated. Generate separate high-fidelity original UI reference images using the approved Country Overview design as reference, one per scene/target layout; images are design references, not implemented screenshots. No need for 50 independent Godot scenes; use reusable UI components and state-based route panels.
