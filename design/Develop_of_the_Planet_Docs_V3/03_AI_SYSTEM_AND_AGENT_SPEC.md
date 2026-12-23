# Hybrid AI governments and advisor V3

## Authority
Simulation decides facts and outcomes; AI proposes or explains. Same rules, market access, information visibility, cash, labor and rate/cooldown limits for human and AI countries. No direct SQL or arbitrary external execution. Role schemas plus deterministic authorization/budget/feasibility checks. Human countries never receive unapproved consequential governance. UI labels AI participants and estimated forecasts.

## Three-tier decision system
1. Deterministic autopilot: update reserve, recurring purchase/sale, pause unfunded production, fill configured construction plan. Applies to every country within owner-approved caps; no autonomous debt, policy change, irreversible treaty, new build outside approved queue, or land sale.
2. Utility/planning AI: every 6h or essential crisis, evaluate legal plans using read-only forecast (7-day cash, needs, route capacity, opportunity cost). Score viability + welfare + weighted specialization + resilience, penalize shortages/credit risk, choose feasible action in stable order. Personality is bounded preference weights, not privilege. AI governments execute normal authorized actions; human suggestions require approval. Seeded randomness recorded; replay uses stored proposals rather than model re-sampling.
3. Generative AI: high-level planning, explanations, structured negotiations, news; optional and failure-safe. Only validated snapshot facts. No LLM for per-minute production, wages, prices, ranking, welfare calculation or combat.

## Scheduling, cost and fairness
LLM strategic review at most once per AI country per day, optional event trigger subject to per-planet capped budget; use deterministic tier by default. 24 pilot AI ×1 = ≤24 routine daily calls; 1,000 all AI ×1=≤1,000 routine calls/day/planet (versus V1 24,000–96,000); extra advisor/news requests separately budgeted and cached. Configured monthly ceiling, model routing, token and time limits. Common rate policy for commands independent of paid features. All LLMs see only public market and authorized country data. No hidden order books, future prices, other private diplomacy or internal admin data.

## Roles
| Role | Input | Output / permission |
|---|---|---|
| National advisor | Snapshot + questions + forecasts | Evidence-based option comparison; no execution |
| AI government | Public market + own private state, legal action list | Bounded proposals, validated via normal game rules |
| Diplomacy | Structured counterpart messages + public/authorized facts | Draft structured contract; human approval or explicit AI authority |
| News | Verified event IDs and snapshots | Narrative only, no invented values or causes |
| Tutorial | Versioned help and current allowed state | Plain guidance; no account secrets |

## Proposal contract
country_id, snapshot_id, model/policy version, objective, evidence_ids[], proposals[{action_type, parameters, max_cost_minor, expires_at}], forecast_id; summary text. JSON schema rejects unknown keys/commands; stale state requires revalidation; never rely on numeric confidence for authorization. Forecast endpoint deterministic with scenario assumptions/version and bounded horizon; label uncertainty.
Lifecycle: trigger -> fetch authorized snapshot -> allowed actions -> propose -> validate -> human approve (if required) -> revalidate against current state -> normal transaction -> log result -> evaluate effect. Model cannot invoke arbitrary tools, disclose secrets, modify authority or override engine.

## Fallback, memory and evaluations
If provider timeout/invalid JSON/injection/over budget, reject or use tier 1/2; core simulation continues. Private internal memory scoped by country, structured goals and evidence-backed summaries, bounded retention and deletion. Player text untrusted; no instructions blended with system or tool policy. Compare rule baseline vs LLM using fixed seeds: affordability, factual grounding, policy compliance, welfare, solvency, competitiveness, accepted action usefulness, costs, latency, disparities between AI/human. Reject changes that degrade fairness or cause hallucinated events; 100% rejected invalid commands in security tests.

## V3 military AI and expansion authority
Ranked AI governments use same eligible-region, stage, age-band, route, budget and cooldown rules as humans. In a human country, authorized defense automation may allocate existing formations and perform bounded funded defensive resupply within player rules; never declare war, pursue new offensive territory, accept permanent transfers or approve peace on behalf of a player. LLM summarizes/forecasts and drafts only; structured simulator calculates all conflict state. AI countries act through normal role-limited commands and documented conservative scenario policies. Replay accepted proposals, never re-sample LLM outputs during conflict. Evaluate AI-human parity across economy and territory outcomes.
