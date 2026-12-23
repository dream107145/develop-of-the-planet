# AI-assisted development workflow V3
Project owner approves product/financial/release decisions. AI produces code, tests, docs and review evidence but does not independently approve risky production actions.
## Roles and work units
Separate planning/product, architect, deterministic simulation, backend, Godot client, AI integration, QA, security, release and documentation review passes. One task per branch/PR; main deployable. Each issue specifies task ID, referenced V3 docs, exact rules and units, allowed files, non-goals, API/data contracts, security, migrations, acceptance and required tests. Ask AI to inspect repository, not assume implementation. Keep test oracle independent of implementation where possible.
## Loop
1. Confirm decision source and dependency. Report V3 conflict/open issue before coding.
2. Write minimal acceptance scenario and deterministic test oracle.
3. Implement smallest vertical increment; server-first financial authorization.
4. Run format/lint/type/unit/property/integration tests; record exact outputs.
5. Review diff separately for security, accounting and exploits; fix and rerun.
6. Update versioned docs and fixtures, migration and rollback; stage deploy.
7. Owner approves after demonstrated end-to-end playtest and required gates. Commit and tag.
## Repo
client-godot/, server/app/{api,domain,services,repositories,workers,ai}, server/tests/, simulation_lab/{fixtures,agents,scenarios,reports}, content/{building,resource,progression}, migrations/, infrastructure/, docs/, scripts/, CI.
## Prompt template
You are implementing Develop of the Planet V3. Read README and the cited contracts; inspect code and report current status. Task: [single scoped user story]. Requirements: [rules, units, ownership, timing]. Non-goals: [out of scope]. Server authority, no money minted, no double-spent inventory, no unapproved AI, atomic/idempotent mutations. Design acceptance scenarios before changing code; add tests including failure/retry/abuse; run exact test commands and quote results; report limitations and blocked decisions, migration and documentation updates. Never claim unexecuted tests passed. Never hardcode secrets, use destructive production operations, bypass authorization or alter money/score/balance in production without approved change gates.

## V3 asset and conflict work units
Use catalogs/resources.json, buildings.json and military_formations.json as exported versioned content; change TSV source then regenerate and validate, not hand-edit generated records. Asset ticket: one ID, footprint, material/LOD manifest, construction states, animation, import screenshots, device profile; ensure original rights. Conflict ticket: one state transition with funding, eligibility, transaction/idempotency, protected-region regression and replay oracle. Separate independent reviewers. Do not implement all 64 buildings or 18 formations in one task.
