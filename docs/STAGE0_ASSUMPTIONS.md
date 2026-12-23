# Stage 0 assumptions

The V3 specs leave some rules open. The engine needs an answer to run, so these are the ones it uses. None change a number the specs give. A1 is confirmed. The others need owner review before they become official rules.

The numeric values are in the `ASSUMED` section of `server/app/domain/rules.py`.

## Rules the specs do not define

| # | Open question | Used in Stage 0 | Why |
|---|---|---|---|
| A1 | A building's price is far above its materials and crew wages. A farm costs 1.2M C but holds about 0.2M C of materials. Who receives the rest? | Households, as taxable contract labor | Doc 15 treats upkeep the same way. The experiments also test 0% and 50%. **Confirmed by the owner on 2026-12-24 (V3-008).** |
| A2 | Reference income for non-essential spending | 3.17 C per person per day | Take-home income in the doc 15 example |
| A3 | How daily prices react to supply and demand | Up when stock covers less than 1 day, down when it covers more than 45, at most 10% a day. Applies to food, medicine and consumer goods. Water, power and rent stay fixed. | Letting water and power prices fall with spare capacity would bankrupt starter firms |
| A4 | Dividend size and cash floor | Half of after-tax profit, if firms keep 10 days of costs | Doc 02 requires a floor but gives no number |
| A5 | How fast buildings wear without upkeep | 2 points a day down when unpaid, 2 points up when paid, never below 20% | No rate given |
| A6 | Extra administration cost above 60 plots | 1,000 C per plot per day | Doc 15 says "linear" without a rate |
| A7 | Deposit size and forest regrowth | Five basic extractors for 30 days; forests regrow 200 lots a day | Doc 15 sets only the 30-day minimum |
| A8 | Goods held by the planetary reserve, and their price | 10% of all starter goods, sold at 1.5 times reference | Matches the 10% money reserve. **Confirmed by the owner on 2026-12-24** (V3-011), with an equal share per country. |
| A9 | Repayment speed of public credit | 10% a day of treasury cash above 3 days of spending | Doc 02 says "from agreed revenues" |
| A10 | Who receives freight payments | Half to each country's terminal operator | Terminals are enterprise-owned |

## How ambiguous text was read

- **Credit limit** (doc 02, section 11): "20% of trailing 7-day government receipts × 7" is read as 20% of the 7-day total, times 7. That gives about 4.2M C, close to the stated 5M C starting cap.
- **Stage 2 requirement** (doc 16): it asks for a "productive upgrade", but building upgrades only unlock at stage 3. Finishing any new building counts instead.
- **"Essential coverage"** means food, water, power and shelter. Starter health coverage is 20%, so including it would block stage 2 for everyone.
- **Stage 3 "value-adding chains"** means producing at least two of steel, cement, medicine, consumer goods and machinery.

## Simplifications

- Households share one cash account per country (decision D2).
- Commands are applied on the hour. Since Stage 2 players can send them at any time; they take effect in the running hour.
- Population is constant, as doc 02 allows for the first pilot.
- Building condition is tracked per building type, not per building.
- The profit tax counts cash in and out. Construction spending is not deducted.
- Supply contracts exist since Stage 3, but the contract part of the diplomacy score is still zero. The score is only used in balance tests; Stage 4 adds rankings and should count them.
- Matching fees collect in the operator account and are not spent. The plan for recycling them is still to be designed.
- Goods that arrive when warehouses are full are accepted. Production stops until there is room.
- Snapshots are JSON. The database arrives in Stage 1.
- The 48-hour project queue limit is enforced since Stage 2.
