# Develop of the Planet — V3 game development documentation
**Status:** Proposed V3 specifications; V1/V2 preserved. No playable game, actual 3D assets, or calibrated economy/battle simulator included. V3 incorporates the agreed strategic map warfare design and expands the product catalog.

## First read
- 00 project promise and scope; 01 game design, 02 economics; 03 AI; 15 starter balance, 16 progress/fairness.
- 18 extended resources/services (24 total: 15 base + 9 added)
- 19 detailed building catalog (64 total: 17 economic-core + 47 expanded)
- 20 territorial war and military simulation
- 21 model, animation and cross-platform specifications
- 22 detailed military object catalog (18 aggregate formations, 8 symbolic map overlays)
- 23 full 50-scene UI catalog with navigation and flow.

Implementation references 04–14 and QA/validation 09, 17. Read 11 for stage gates. V3 changes are in 13. War is a core planned feature post-economic validation, not enabled in the economic-core alpha. Same strategic map, no people objects, and no separate tactical battlefield initially.

## Machine-readable catalogs
catalogs/resources.json, buildings.json, military_formations.json. TSV files are editable authoring sources; generate_catalogs.py regenerates JSON and Markdown detailed catalogs 19 and 22 (Python stdlib). For values in core starter systems, 15 preserves V2; for added content, 18–23 supersede earlier scope. Primary units: C currency (integer minor units at runtime); resource quantity milli-lots; daily = real 24 hours. Production inputs/output and capacity are nominal; all budgets, stats, rates, art budgets and release gates are proposals requiring owner approval. 
Run python validate_design_fixture.py for inherited V2 numerical smoke checks, then python validate_v3_catalogs.py for catalog integrity and illustrative battle math. Neither performs a live simulation, renders 3D models, or tests platforms. Reports record actual static checks only.
