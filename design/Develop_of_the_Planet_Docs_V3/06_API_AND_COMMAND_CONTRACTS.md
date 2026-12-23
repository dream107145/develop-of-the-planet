# API contracts V3
REST /api/v1; JSON, ISO UTC, explicit units, stable IDs, authenticated commands, Idempotency-Key for state changes. Cursor pagination, as_of and version on reads, OpenAPI generated in CI. Requests never trust client balances/owner/price assessment. Preview endpoint read-only, expires and cannot reserve irreversible funds. Commit uses current authoritative state, revision or conflict error.

| Method/path | Contract |
|---|---|
| GET /planets, /planets/{id}/map, /planets/{id}/charters | public world discovery, slot status and fair preview |
| POST /planets/{id}/charters/{slot}/claim | atomic one-time authorized activation; template version; returns country, initial snapshot |
| GET /countries/{id}/dashboard, /actors, /ledger, /inventory, /production, /events | scoped actor accounts, needs, forecasts and state; paginate |
| GET /countries/{id}/map, /routes | ownership and route capacity; public route prices |
| POST /countries/{id}/construction/preview, /projects | payer_actor, type, plot, bill, quote version, cap; commit reserve |
| POST /projects/{id}/cancel | refund unused escrow only |
| PUT /countries/{id}/policies/{key} | bounded value, effective date, rate limit; return cost preview |
| PUT /countries/{id}/automation/{rule} | funding/payer, resource, min stock, max price, spend cap, expiry; allowlist |
| GET /markets/{zone}/{resource}/book | as-of, prices and amounts |
| POST /market/orders, DELETE /market/orders/{id} | funded reserve, partial fill; cancel unmatched remainder |
| GET /countries/{id}/shipments, /contracts | authoritative route/status; delivery event |
| POST /contracts, /contracts/{id}/approve | structured offers, cap/collateral/deadline, explicit approvals |
| POST /countries/{id}/recovery/preview, /authorize | approved reserve credit/restructure, direct essential funding |
| GET /countries/{id}/progression, /planets/{id}/rankings | metrics, eligibility, division and versions |
| POST /countries/{id}/advisor/questions, /proposals/{id}/approve | evidence and legal proposal; revalidate on approval |
| GET /countries/{id}/snapshot, WebSocket /events | versioned delta and resync |
| POST /reports, GET /appeals/{id} | abuse reporting and status |

Market order example:
```json
{"country_id":"c1","payer_actor_id":"firm1","market_zone_id":"z1","resource_id":"food","side":"buy","limit_price_minor_per_lot":170000,"quantity_millilots":20000,"max_all_in_minor":3600000,"destination_terminal_id":"port1","expires_at":"2026-12-23T10:00:00Z"}
```
20 lots max 34,000 C base, 1% fee 340 C, shipping and tariff cap within 36,000 C; escrow exactly required by validation, not trusted from client. Response: order_id, status, remaining_millilots, reserved_minor, fee_estimate_minor, route_estimate_minor, as_of, state_version. No order if insufficient cash, capacity where required, stale market, nontradable resource, or unmatched reserve. Contract approvals require parties, terms and current state.

Errors: AUTHENTICATION_REQUIRED, FORBIDDEN, CHARTER_UNAVAILABLE, DUPLICATE_CHARTER, INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, INVALID_UNIT, INVALID_PRICE, OVER_CAP, NO_ROUTE, CONFLICT, STALE_PREVIEW, MARKET_PAUSED, RULE_FORBIDDEN, RATE_LIMITED. Include message, field/details where safe, request_id. Server logs validated actor and country. Authorization includes delegated actor ownership, budget, country state, action authority, cooldown and rules. On reconnect, snapshot then ordered committed deltas; no optimistic economic outcomes.

## V3 proposed routes
Use inherited /api/v1 auth, ownership, idempotency, explicit units, revision and preview requirements; all endpoints below are design contracts, not implemented.
| Method / path | Purpose |
|---|---|
| GET /catalogs/{version}/buildings, /resources, /formations | immutable definitions and asset references |
| POST /countries/{id}/construction/preview | validate contiguous footprint, cost/materials/site and owner |
| GET /countries/{id}/military | headquarters, funded base slots, formations, private own supply |
| POST /countries/{id}/formations/preview, /formations | preview/commit assembly; reserved equipment and staff |
| POST /formations/{id}/orders/preview, /orders | authorized region assignment, route and funded capacity |
| GET /regions/{id}/control | legal owner, controller, protected/contested status and public deadline |
| POST /conflicts/preview, /conflicts/declare | validate eligible objective, age/band/caps, escrow and explicit signed confirm |
| GET /conflicts/{id} | state, permitted public/own data, phase clocks, committed control history |
| POST /conflicts/{id}/withdraw, /ceasefire-offers, /settlement-proposals | legal state changes/structured draft |
| POST /settlements/{id}/approve | explicit party approval and current revision; server adjudication only under disclosed rule |
| GET /countries/{id}/title-history | legal transfers and historical evidence |
| POST /countries/{id}/restoration/preview, /projects | valid funded restoration, actual assets and materials |
Conflict command payload includes actor_country_id, target_region_id, objective_type, expected_state_version, preview_id, max_budget_minor and idempotency key. Error additions: WAR_DISABLED, PROTECTED_REGION, AGE_PROTECTED, POWER_BAND_INELIGIBLE, CONFLICT_ALREADY_ACTIVE, WAR_COOLDOWN, TERRITORIAL_CAP, BASE_CAPACITY, STAFF_UNAVAILABLE, OBJECTIVE_INVALID, REQUIRED_APPROVAL. No client-side authority to set progress/owner.
