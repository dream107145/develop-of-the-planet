# Early game: test results for medicine and company losses

**Recommendation:** raise the starting medicine from 60 to 150 lots. Leave demand and timber rules alone. Prevent the company losses with a clear "no inputs" warning in the game, and teach the scripted players to react to it.

**Status:** decided. The owner approved the recommendation on 2026-12-24 (V3-009 and V3-010), and it is now part of rules version `v3-stage0-3`. This page is kept as the record of the test.

**Method:** 12 random planets, 48 countries each, 90 days, rules `v3-stage0-2`. Every variant used the same planets. Players are scripts. Full numbers are in `simulation_lab/reports/early_game.json`; the test script was removed afterwards and is in git at commit `293098c`.

## Causes

- **Days 9–17, medicine:** the 60 starting lots last one clinic 30 days, but players open four or five clinics in the first week.
- **Days 21–36, losses:** at stage 3, demand for consumer goods jumps. Players go from about two workshops to eight when about four would do. Timber runs short, and idle workshops still pay full staff. Imported building materials, which count as a cost on arrival, were under half of the loss on the day examined.
- **Days 27–42, medicine:** laboratories use the same scarce timber. This fits the results, since supply after day 30 rises from 94.6% to 97.9% when players manage inputs, but it was not tested on its own.

## Results

| Variant | Clinic need supplied, days 1–30 | Days 31–90 | Worst day | Profitable strategies, day 30 | Lots bought per country per week, day 90 |
|---|---|---|---|---|---|
| Approved rules | 82.9% | 94.6% | 41.9% | 1 of 5 | 549 |
| **Starting medicine 150 lots** | **97.9%** | **92.7%** | **72.5%** | **1 of 5** | **577** |
| Starting medicine 300 lots | 99.1% | 93.8% | 71.0% | 1 of 5 | 546 |
| Laboratories from stage 1 | 98.4% | 98.3% | 87.5% | 2 of 5 | 442 |
| Smoother demand (×1, 2, 4) | 82.8% | 96.2% | 41.9% | 1 of 5 | 323 |
| Timber mills make 50% more | 83.5% | 94.5% | 41.9% | 1 of 5 | 479 |
| Players wait for medicine before opening clinics | 96.1% | 98.3% | 81.9% | 1 of 5 | 553 |
| Players watch inputs | 84.9% | 97.9% | 45.7% | 5 of 5 | 474 |
| **Players watch inputs + 150 lots** | **97.8%** | **97.8%** | **87.5%** | **5 of 5** | **533** |
| Players watch inputs + early laboratories | 98.9% | 99.5% | 87.5% | 5 of 5 | 385 |

"Watch inputs" means not staffing or expanding an industry that lacks materials, and building a timber mill where there is forest. At least 99.7% of countries stayed solvent in every variant.

## Reading the results

- **Medicine needs a rule change or patient players.** 150 lots meets the 90% target on its own. 300 lots adds little.
- **Losses are mostly a player mistake.** None of the rule changes tried brings day 30 up to three profitable strategies. Better input management brings it to five.
- **More medicine does not fix the losses.** With unchanged players it makes them slightly deeper (0.53M instead of 0.41M C a day at worst).
- **Early laboratories also work,** but cut trade by about a fifth and widen the score gap between locations from 0.5% to 10.8% unless players also watch inputs.

## Limits

- Real players may repeat the scripts' mistake, so the warning matters. It belongs to Stage 2, when building starts.
- Combining 150 lots with players who wait for medicine left health coverage at 20%. The cause was not investigated; it may be a flaw in that script. That variant is only in the JSON file.
