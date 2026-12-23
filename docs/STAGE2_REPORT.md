# Stage 2 report: can a player run a country?

**Short answer:** yes. A player can build, upgrade, staff, tax and buy missing goods, see why something fails, and fix it. All three exit-gate points pass in automated tests. No balance number needs changing. Nobody outside the project has played it yet.

**Try it:** `python scripts/play.py` (setup is in the [README](../README.md)). It also updates an existing planet to the new rules.

| | |
|---|---|
| ![Choosing a plot for a farm](stage2/build.jpg) | ![An upgraded farm on the map](stage2/upgrade.jpg) |
| ![Production chains](stage2/production.jpg) | ![A country in crisis](stage2/recovery.jpg) |

The pictures come from the automated tour, which skips ahead to civilization stage 3 and causes the crisis on purpose.

## Exit gate

The main test plays a new country through the same server commands the game uses, once for each of the four combinations of deposits.

| Requirement | Evidence | Result |
|---|---|---|
| A building upgrade can be seen on the map | A farm reaches level 2 on its own plot, and the client shows it with a "2" badge | Pass |
| Materials, wages and taxes always reconcile | Every account's day adds up in the ledger, on every day of the test | Pass |
| A country survives its first 72 hours, and 48 hours while the player is away | At least 99% of essential needs were met every day and no debt was missed, in all four combinations | Pass |

These countries reached civilization stage 2 after three days and stage 3 after seven.

## Milestones

| # | Result |
|---|---|
| G1 Rules | Reserve purchases, next-day tax changes, the 48-hour queue limit and reasons for standstill. Doc 15's worked day is still exact. |
| G2 Commands | Repeating a command has one effect, a crash leaves nothing half-done, and nobody can command another player's country |
| G3 Plots | Each of the 100 plots holds at most one building, and plots always match the economy |
| G4 Construction | Preview, build, follow, cancel and upgrade on the map |
| G5 Economy and people | Accounts, budget, production chains, stock, jobs and welfare; warnings name the cause |
| G6 Policies and recovery | The tour rescues a country with no food and no public money, using only the screens |

**Tests:** 217 automated tests, including the client tour. The tour needs a screen, so it does not run on GitHub.

**Speed** with 48 countries on this computer: a planet hour takes about 57 ms, and 48 simultaneous building orders finish in 3.2 s. If all 48 players open their country at once right after a server start, it takes 2.3 s; after that, 0.3 s.

## The main risk: companies without exports

The plan warned that companies might keep losing money until trading arrives. The 30-seed test does not confirm this. It ran 1,440 scripted countries for 90 days with reserve purchases and no exports. All of them stayed solvent and covered essential needs.

| Day | Company money, middle country (start: 60M C) |
|---|---|
| 3 | 59.5M |
| 14 | 56.4M |
| 30 | 58.5M |
| 60 | 61.0M |
| 90 | 63.0M |

The worst country still had 35.9M C on day 90. With normal trading, the results are practically the same as in Stage 0, and every balance target gives the same result as before.

## Findings

**1. Without trade, progress depends on location and choices.** All countries reached civilization stage 2 by day 3, but only 70% reached stage 3 by day 30, and 14% upgraded a building. A smaller run (384 countries, 30 days) shows the pattern: 39% of countries without a stone deposit reached stage 3, against 77–82% elsewhere. The gate test shows that stage 3 is possible in a week in all four combinations. The scripted players were not tuned for reserve shares.

**2. Medicine is the most common shortage.** From day 30, clinics stood still in 45% of countries. In the smaller run, companies had run out of medicine in 75% of countries, but in none of those whose script put care first. So it is avoidable, and the game warns about it early.

**3. Consumer workshops often stand still.** By day 60 this affected 80% of countries, because a deposit or fuel is missing. Trading in Stage 3 should help.

**4. Doing nothing is safe but leads nowhere.** Countries that never build stay solvent at civilization stage 1. Their clinic is out of medicine by day 90.

**5. Hospitals and universities are still poor value**, as reported in Stage 1.

## Not done or not tested

- **Real players.** Stage 1's question, "do new viewers understand it without help?", is still open, and there are now many more screens.
- **Income groups.** Households still share one account. This needs its own test before the closed alpha (decision S4).
- **Other computers.** The client has run on one Windows PC.
- **Long real-time runs.** Days were simulated, not waited for.
- **Before inviting outsiders:** email verification, password recovery, https hosting and backups.

## Next

1. Show the game to three to five people. Use the four questions in the [Stage 1 report](STAGE1_REPORT.md) and ask them to build a farm and fix one warning.
2. Plan Stage 3: trading between countries. It should ease the shortages in findings 1 to 3.
