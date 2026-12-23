# Data model V3
PostgreSQL source of truth; UUID/stable IDs, UTC, explicit units, integer minor currency and fixed-point milli-lots, FK/check constraints, immutable ledger and ownership history. JSON only for versioned config/metadata, not core invariants.
| Domain | Tables and key fields |
|---|---|
| Identity | users, player_profiles, sessions, user_roles, sanctions |
| World | planets(seed, config_version, state), charter_slots(planet_id, template_id, status, escrow_id, activated_at), countries(slot_id, control, owner_user_id, charter_age), regions, plots, land_ownership_history, maritime_rights, routes(distance_units, capacity, status) |
| Actors | economic_actors(country_id, kind, owner, status), household_cohorts(population, labor_force, wage/saving account refs), employment_assignments(worker_count, building_id, period), enterprises, government_policies(effective_at, version), budgets, loans, credit_limits, appropriations |
| Money | accounts(actor_id, kind), ledger_transactions(id, external_key, rule_version), ledger_postings(account, signed_minor), cash_reservations, debt_accounts, tax_records, genesis_allocations(slot_id, activated_transaction_id) |
| Goods | resource_defs(unit, tradability, reference_price, version), inventories(actor, resource, available, reserved), inventory_movements, deposits(stock, renewal_rule), service_capacity(network, period, allocated), shortages, stock_rules |
| Development | cities, building_types(version, recipe), buildings(owner_actor, plot, status, condition), construction_projects(escrow_id, bill, progress, duration), production_runs(interval, inputs, outputs), technologies, country_research |
| Market | market_zones, orders(actor, resource, side, price, qty, remaining, max_all_in, sequence, status), fills, shipments(fill_id, route_id, state, escrow, arrival_at), route_capacity_reservations, supply_contracts, contract_installments, disputes |
| Society | population_snapshots, welfare_components, country_snapshots(as_of, GDP nominal/real, base_price_version), economic_events, public_reports |
| Competition | seasons, score_definition_versions, country_daily_scores, age_divisions, eligible_events, rank_snapshots, achievements, project_contributions, eligibility_holds |
| AI/diplomacy | agent_prefs, automation_authorizations(scope/caps/version), ai_proposals(snapshot, expires_at, validation), ai_usage, ai_memory, relations, treaties, approvals, news_reports(event_ids) |
| Ops | simulation_jobs(scope, interval, rule_version, status), outbox_events, audit_logs, admin_actions, anomaly_cases, intervention_ledger |

## Integrity and transaction contracts
One active owner per slot/plot; one eligible active human charter per user+planet (unique filtered indexes). Activation ledger unique per slot; one immutable allocation. Inventory unique actor/resource; nonnegative available/reserved; movements reconcile with explicit source/sink. Every balanced financial transaction has postings sum zero (transaction-level constraint/service and audit); cash available >=0; debt liabilities separate. Unique idempotency (actor, command key); unique tick(scope, interval, phase, version) with migration compatibility preventing two versions from processing same interval. Unique market sequence, fill identity, shipment transition; enforced order locks. Prevent duplicate employment capacity and reservations via transaction locks and interval uniqueness. Construction completion/contract installments unique. Audit ranking eligibility from actual immutable events.

## Data access and performance
Indexes: orders(market_zone, resource, side, status, price, sequence); inventories(actor,resource); jobs(status,next_at); postings(account, created_at); shipments(status, arrival_at); routes origin/dest; countries(planet,status); events(planet,created_at); scores(planet,season,division,date). PostGIS spatial indexes; partition high-volume events only after profiling. Daily aggregate snapshots, bounded logs, privacy-aware AI and chat logs, immutable economic/ownership history with lawful pseudonymization and retention policy. Migration tests, backup, forward compatibility, rollback or compensating procedure.

## V3 entity extensions
| Entity | Required fields / invariants |
|---|---|
| catalog_versions, resource_defs, building_defs, formation_defs | immutable version, stable IDs, recipe/service units and asset ID; stage/phase flags |
| plot_footprints, construction_states | unique occupied plot/active project, stage and committed progress |
| region_control, region_protection | legal owner, temporary controller, protection class, title history; foreign keys |
| formations, installed_equipment, formation_orders | template/version, owner/base/region, condition, readiness, staff reservation, installed lots, paid-through time, route and revision |
| formation_assignments, base_slot_reservations | one active conflict assignment per formation; capacity and locks |
| conflicts, objectives, war_notices | attacker, defender, target region, declared caps, state/deadlines, eligibility snapshot |
| conflict_ticks, control_history | unique conflict + interval; beginning states, scores, control delta, events |
| occupation_records, settlement_terms, title_transfers | unique objective/transfer transaction; controller != title; final adjudication/approval evidence; normalized area |
| restoration_projects, equipment_movements | ledger/stock entries and progress; no duplicate equipment when installed/repaired/disbanded |
Add version/FK/uniqueness constraints, transaction lock order and idempotent transition keys. Asset manifests are read-only presentation data; never authoritative geometry for plot placement or outcomes.
