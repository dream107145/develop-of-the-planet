# Test results for proposals P1–P4

**Recommendation:** adopt three changes together: three deposit types per location (P2b), demand that grows with development (P3b), and clinics and schools that serve twice as many people (P4). Drop P1.

**Status:** decided. The owner approved the recommendation on 2026-12-24 (decisions V3-006 and V3-007 in doc 13), and it is now part of rules version `v3-stage0-2`. This page is kept as the record of the test. "Approved rules" below means the rules before the change, `v3-stage0-1`. The test script was removed afterwards and is in git at commit `ba2bb40`.

**Method:** 12 random planets, 48 countries each, 90 days. Every variant used the same 12 planets, so differences come from the rule and not from luck. The players are scripts. Full numbers are in `simulation_lab/reports/proposals.json`.

## Results at day 90

| Variant | Lots bought per country per week | Output per person | Health coverage | Solvent countries | Score gap between locations |
|---|---|---|---|---|---|
| Approved rules | 35 | 4.30 C | 60% | 100% | none |
| P1 five times more reserve medicine | 35 | 4.31 C | 60% | 100% | none |
| P1b double starter medicine | 35 | 4.32 C | 60% | 100% | none |
| P2 two deposit types | 129 | 4.24 C | 60% | 98.3% | 1.6% |
| P2b three deposit types | 62 | 4.29 C | 60% | 100% | 0.3% |
| P3 demand grows up to 4 times | 100 | 4.31 C | 60% | 100% | none |
| P3b demand grows up to 10 times | 479 | 4.58 C | 60% | 100% | none |
| P4 double reach for clinics and schools | 34 | 4.23 C | 100% | 100% | none |
| **P2b + P3b + P4** | **548** | **4.47 C** | **100%** | **99.7%** | **1.3%** |

In every variant, all countries kept each essential need at least 90% covered, and all five strategies stayed profitable. "Score gap" compares countries grouped by the deposits they have.

## What we learned

**P1, more medicine: drop it.** Neither version helped. On-time delivery rose only from 8% to 9–10%. Players order a 10-day buffer, and early supply cannot fill it whatever the starting stock. Clinics themselves received about 96% of what they needed in the first week. (Correction: supply then falls to about half around days 8–18, which this test did not measure. See [STAGE0_REPORT.md](STAGE0_REPORT.md).)

This leaves the medicine target failing. A fairer target would measure whether clinics get the medicine they need, instead of whether every buffer order is filled. That changes an acceptance rule, so it is the owner's decision.

**P2, fewer deposits: use three types, not two.** Two types create more trade. They also leave some countries short: in a closer look at five planets, 6% of countries had clinics below 90% supply, and 2% had firms run short of cash. With three types, neither happened.

**P3, growing demand: the strongest lever.** It raises trade about 14 times and output per person by 7%. The milder version barely moved output.

**P4, wider reach: works well.** Everyone gets health care and schooling, and treasuries go from shrinking to stable. The cost is slightly lower output, because fewer public staff are hired.

## Cautions about the recommended set

- **Trade is mostly timber.** About 89% of the volume is timber for consumer goods workshops. The expansion buildings should add variety. Until then, forests are the most useful deposit.
- **Growth still levels off.** Output peaks around day 30 and then slips slightly. Demand helps but does not solve this. The expansion industries, which are not in the engine yet, are the next thing to test.
- **Scores dip early.** The median day-30 score is 73 instead of 86, then ends higher at day 90 (83 instead of 80).
- **Tax stays at the 25% maximum** for the typical player in every variant.

## Exact changes, if approved

| Rule | Now | New |
|---|---|---|
| Deposit types per location (doc 15) | All 4 | 3 of 4, dealt evenly. Food, water and power stay available everywhere. |
| Non-essential demand by stage 1–6 (docs 02, 15) | ×1 at every stage | ×1, 3, 6, 8, 10, 10 |
| People served by a clinic or school (docs 15, 19) | 100,000 | 200,000 |

Stages 4–6 are not reachable in the current engine, so their demand values are untested.

Adopting them means updating the specs and catalog, raising the rules version and rerunning the full Stage 0 suite.

## Correction to earlier work

The first version of the scripted players ignored goods that sold out at home, so they under-built those industries. This was fixed, and both experiment suites were rerun. The Stage 0 conclusions did not change.
