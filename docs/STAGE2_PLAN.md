# Stage 2 plan: running your country

**Status:** approved by the owner on 2026-12-24, including S1 to S5. All milestones are built: see [STAGE2_REPORT.md](STAGE2_REPORT.md).

**Goal:** a player can build, upgrade, staff and tax, see why something goes wrong, and fix it. After Stage 1 you can only watch; after Stage 2 you can play.

**Exit gate** (doc 11):
1. A building upgrade can be seen on the map.
2. Materials, wages and taxes always reconcile.
3. A country survives its first 72 hours, and 48 hours while the player is away.

## 1. A gap in the roadmap

Upgrades unlock at civilization stage 3. To reach stage 2, a country needs one delivered trade, and trading only arrives in development Stage 3. I tested what happens without trade:

| Test (one scripted country) | Result |
|---|---|
| No trade at all | Stays at civilization stage 1 for good. Only 8 of the 17 core buildings are allowed, upgrades never unlock, and used materials are never replaced. |
| Unlimited purchases from the planetary reserve | Stage 3 and an upgrade on day 6, but one country without fuel used 460 of the reserve's 480 lots |
| Purchases limited to an equal share per country | Stage 3 and an upgrade on day 6 in all four location types |

The planetary reserve is already in the rules: finite goods, sold at 1.5 times the reference price. So I recommend offering **reserve purchases with an equal share per country** in Stage 2 (decision S1). The full market still waits for Stage 3.

**Company losses are the main balance risk.** Without exports, new factories make more than the country can use. After 60 days, companies in these tests had 30 to 37 million C left of 60 million when factories always ran at full staff, and 43 to 49 million when staffing was reduced. They still made a loss. This is a rough test with one simple script, not the 30-seed test suite; G1 measures it properly.

## 2. Scope

**Included**
- Building, upgrading and cancelling, with a price preview
- Staffing for each building type
- Income tax
- Buying essentials and materials from the reserve, and emergency credit
- Warnings with their cause, such as "The steel mill is standing still: no iron ore"
- Screens for construction, buildings, economy, people, policies and recovery

**Not included:** trading between countries, contracts and autopilot (Stage 3); tutorial and rankings (Stage 4); the 47 expansion buildings; research; population growth; tariffs.

## 3. Milestones

| # | Milestone | Done when |
|---|---|---|
| G1 | Rules: reserve purchases, tax changes from the next day, 48-hour limit on the building queue, reasons for standstill | Doc 15's worked day is still exact; the 30-seed suite runs again, plus a no-export scenario, with a written result |
| G2 | Commands on the server: preview, build, upgrade, cancel, staffing, tax, purchase, credit | Repeating a command has one effect; a crash at any step leaves nothing half-done; nobody can command another player's country |
| G3 | Building plots on the map | Each of the 100 plots holds at most one building, and plots always match the economy's building counts |
| G4 | Construction screens | A player previews, builds, sees progress, cancels and upgrades; the upgrade is visible on the map |
| G5 | Economy and people screens | Each account's day adds up on screen; every shortage names its cause |
| G6 | Policies and recovery screens | A country in trouble can be rescued using only the screens |
| G7 | Gate review | The exit gate is shown working, with a report like Stage 1's |

G4 to G6 each extend the automated tour that plays the real client.

**How commands work.** The server decides everything. A preview shows price, materials, time and effects, and reserves nothing. The confirmation carries a maximum price, so a changed price is refused instead of silently charged. Accepted commands take effect in the running hour and show at the next hourly update.

## 4. Screens

Twelve of the 50 designed screens, grouped so that players do not get lost:

| Place | Mockups | Shows |
|---|---|---|
| Build | 12, 13, 14 | Catalog with locked items and why, plot choice with preview, projects in progress |
| Building | 15 | Staffing, inputs and outputs, condition, upgrade |
| Economy | 16, 17, 18, 21 | The three accounts, production chains with bottlenecks, stock, public budget |
| People | 19, 20 | Jobs and wages, welfare and its parts |
| Policies | 22 | Income tax, with the effect at current incomes |
| Recovery | 48 | Shortages, emergency purchases, credit and its limit |

**Differences from the mockups:** no pause or speed buttons, C and lots as units, no "dismantle" button (the rules do not define it), and no road or rail checks yet.

## 5. Decisions (all accepted)

| # | Question | Recommendation |
|---|---|---|
| S1 | How do countries get missing goods before the market exists? | Reserve purchases at 1.5 times the reference price, limited to an equal share per country: for example 300 lots of food, 80 of stone, 50 of timber, 15 of medicine, 10 of fuel and 4 of machinery. A delivery counts as the trade needed for civilization stage 2. **This is a new rule.** |
| S2 | Does it matter where a building stands? | Not yet. The player picks a plot, but its place has no economic effect. Roads and connections come later. |
| S3 | 3D buildings now? | No. Drawn 2.5D buildings that show construction, level and standstill. 3D models follow once the game is fun. |
| S4 | Income groups (postponed from decision D2)? | Keep one shared household account in Stage 2. Splitting it changes the whole balance, so it deserves its own test before the closed alpha. |
| S5 | Who pays for factories? | As in Stage 0: companies pay for commercial buildings, the treasury for clinics and schools. The player directs both, and every preview names the payer. |

## 6. Main risks

- **Too little to sell to.** If G1 confirms steady company losses without exports, the choices are to accept them until Stage 3, start Stage 3 sooner, or change the numbers. I will bring you the results before changing any balance number.
- **Medicine.** Without purchases it runs out after about 75 days, and sooner with more clinics. Three clinics emptied it within 30 days. The reserve share of 15 lots lasts one clinic about a week. A laboratory needs civilization stage 2, so the game should warn early.
- **Missing deposits.** Each location lacks one of four deposits, and the reserve share for it is small. Some factories may stand still until Stage 3, and the warnings must say so.
- **Too much information.** Twelve screens of numbers can overwhelm. The overview stays the starting point, and each warning leads to the screen that fixes it.
- **Not yet tested with people.** Stage 1's third gate point is still open. The same viewers could test the Stage 2 screens.

## 7. Working rules

As before: work on a `stage-2` branch, one commit per milestone, tests written from the specs, and no balance change without approval.
