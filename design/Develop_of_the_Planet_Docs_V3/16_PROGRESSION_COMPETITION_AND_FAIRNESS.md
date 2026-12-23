# Progression, competition and fairness V3
Status: proposed initial competitive rules; thresholds require testing with real data.

## 1. Development goals
Players choose a national focus; progression rewards infrastructure and options rather than paid power or permanent arbitrary boosts. Unlocks satisfy all requirements for 3 consecutive day-end snapshots unless indicated. Stage does not revoke existing unlocked recipes after a temporary crisis; warning and recovery goals apply.
| Stage | Candidate requirement | Unlocks |
|---|---|---|
| 1 Charter | Claim and finish tutorial | Essentials, market, stock rules |
| 2 Economic Base | 90% each essential coverage; 1 completed productive upgrade; 1 external delivered trade (or equivalent generated tutorial goal not ranked) | Expanded extraction, recurring supply |
| 3 Industrial / Service | 2 active value-adding chains or service contracts; real GDP/capita +10% relative to charter baseline; government cash coverage ≥3 days | Upgrade tiers, basic trade agreements |
| 4 Developed | 95% essentials; welfare ≥75; real GDP/capita +25%; ≥50% labor force employed | Advanced public institutions, research |
| 5 Technology | Welfare ≥80; 3 advanced research milestones and delivery/production proof; environment ≥60 | Advanced industries, global projects |
| 6 Planetary Leader | 7-day composite ≥80 and one independently verified specialty milestone | Prestige, map cosmetics, historical recognition |

MVP implements through stage 3; do not present unreachable stages as imminent. 4–6 depend on subsequent content. Private and public projects, service-oriented or industrial routes count by verifiable value-added, not activity spam. Baseline = charter template reference-output day for the stage/territory profile, fixed before claim; avoid artificially depressed baselines.

## 2. Competition cadence
- Persistent planet never forcibly resets. A fixed 60-day season awards historical prestige, cosmetics and titles, never cash, production bonuses, faster queues or extra land.
- Age divisions: 0–13 days Foundation, 14–59 days Growth, ≥60 days Established. Each snapshot is compared only within current age division, planet and version; display sample size; no award if fewer than 10 eligible humans. AI shown separately, not eligible for human prizes.
- synchronized optional separate challenge worlds offer equal-start short campaigns without moving economic assets between planets. Never encourage abandonment of permanent countries.
- Score daily from last 7 days' complete snapshots; for a new charter fewer than 7 days show provisional unranked estimates. Season final ranking uses last 7-day regular snapshot, with division membership based on season close, and ≥7 valid days under current human ownership. No ranking rewards merely for total cumulative age. Preserved public history includes prior seasons and specialty records.

## 3. National Development Index
For each metric score clamp(x / declared reference target,0,1) ×100 or domain formula below. Target table locked by season and age division before season start. Candidate common target for early calibration: 5 C real GDP/capita/day, 95% essential coverage, employment target 70%, 10 days cash coverage. Tune by historical fixture distributions, not live ranking manipulation. Use physical metrics and cost basis; no raw market-price inflation.
| Dimension | Weight | Normalized score |
|---|---:|---|
| Economy | 25% | 70% real GDP per capita/target + 30% employed/labor target, each clipped |
| Quality of life | 20% | welfare score from 02 |
| Technology | 15% | verified completed eligible research points/season target; MVP substitutes verified unique productivity upgrade milestones (target 5) |
| Infrastructure | 15% | 50% housing adequacy + 25% local utility coverage + 25% served logistics demand (no demand: zero logistics component for this period), each 0..100 |
| Financial stability | 10% | 60% cash runway/10 days + 40% (1 - debt service/receipts capped 0..1); zero receipts with positive debt service => 0 debt component |
| Diplomacy | 10% | 70% delivered legitimate contract obligation fraction + 30% unique verified trading partners/5; no obligations => 0 for first term |
| Environment | 5% | environmental score from 02 |
Weights sum 100; values are dimension scores 0..100; weighted mean, 7-day simple average, tie-break welfare then real GDP/capita then shared place. Publish components and version. Count actual on-time delivered obligations, not contracts written; collusion/exploits invalidate eligible events after audit. No mandatory high online time; automation and manual commands share cooldowns and opportunity. Show GDP total, trade volume, technology, welfare and sustainability specialty leaderboards in addition to composite. Relative improvement awards separately calculated from fixed charter reference (not manipulable self-created low baseline). No rank buys.

## 4. Fair charter procedures
Pre-generate and test viable locations. Land area within ±5% usable opportunity after constraints. Assess expected 30-day outcomes for each starter strategy and geographic profile. Relative median prosperity of location profiles target within 15%; no starting location unable to meet essentials without a monopoly supplier. Disclose route access, hazards, estimated resource marginal costs and quality. Initial households and cash exactly identical; adjusted renewable starter units where required to guarantee basic utility margins. Some reserve slots remain inactive: stock and cash locked and rank-free until activated. AI competitors occupy distinct permanent active slots. If player elects to take over active AI country, show and preserve full ledger, debt, contracts, assets and age; tag as succession; no fresh grant, no reset, compare in actual charter-age division and require 7-day observed ownership. Do not auto assign disadvantaged countries. If all new charters filled, use waiting list/new world rather than force risky succession. One active human charter per competitive planet/account; voluntary surrender creates caretaker, not fresh seed privilege. A player can only join another competitive cohort per explicit cooldown without duplicating world assets.

## 5. Anti-domination and economic recovery
Diminishing returns to identical expansion (15); service capacity, land, labor, upkeep, capital and route bottlenecks. Recalibrate monopolies through diverse deposits, alternate technologies, supplier contracts and increased route capacity, not confiscation. Essential prices can spike through legitimate scarcity; bounded emergency reserve supply at stated cost/quantity, no infinite floor/ceiling support. Progression divisions reduce age pressure; no destructive PvP MVP. 48h offline funded auto rules with caps; no total absence destruction. Transparent crisis recovery with escrow, loans, reversible pauses and creditor settlements under 02.

## 6. Anti-collusion
One active human country per planet; monitor reciprocal self-trades, circular transactions, wash trades, linked funding chains, abnormal prices, repeated grant attempts, coordinated AI exploitation, extreme orders and contract nonperformance. Price alone isn't proof. Prevent same beneficial-owner matching; rate limit and collateral across all channels; suspicious rank points held pending human review, appeal and audit. Real GDP from actual production and reference prices, not nominal trade volume. Unique partner credits capped, only independent settled deliveries count. All sanctions require appropriate authorization and documented reasons; do not punish normal alliances, ordinary losses, or legitimate scarcity.

## 7. Monetization
Free core economic and competitive systems. Optional strictly cosmetic building themes, country flags, map appearance, supporter subscriptions and historical presentation. No paid advantage, ranked automation quota, access to superior private forecasts, resources, research, construction speed, extra land or premium priority market execution. Accessible core advisor/task guidance for all players. Revenue hypothesis subject to player research; no promise.

## V3 warfare integration
Stage 3 is minimum military-ground eligibility after feature enablement and charter age ≥14 days; stage 4 introduces air/sea only after advanced domain gate. The existing NDI weights and specialty rankings do not reward violence, repeated declarations or annexed area directly; resource access can influence actual production and taxes through verified economic activity. Peaceful countries can remain competitive. War eligibility/protection/caps, funded rules, title transfer and deadlines are in 20. No automatic destruction or private/property capture. War achievements are separate history/cosmetics, never economic multipliers.
