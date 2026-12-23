# Stage 3 report: can countries trade?

**Short answer:** yes. Players can buy and sell on a planetary market, sign supply contracts, and leave an autopilot in charge. All exit-gate points pass, with medicine measured by the rule approved in V3-007. No balance number needs changing now, but medicine is still scarce around day 30. Nobody outside the project has played it yet.

**Try it:** `python scripts/play.py` (setup is in the [README](../README.md)). It updates an existing planet to the new rules and adds computer-run countries if fewer than eight countries are active.

| | |
|---|---|
| ![Buying steel with the full delivered price](stage3/order.jpg) | ![A shipment on the map](stage3/shipment.jpg) |
| ![Offering a supply contract](stage3/contract.jpg) | ![The autopilot and its limits](stage3/autopilot.jpg) |

The pictures come from the automated tour, which skips ahead to civilization stage 3.

## Exit gate

| Requirement | Evidence | Result |
|---|---|---|
| A delivered purchase settles exactly | Goods, 1% fee and transport match the preview to the last 0.01 C, through the same server commands the game uses | Pass |
| Partly filled orders and repeated commands lose or double nothing | One seller of 100 lots, six buyers of 30, every request sent four times at once: exactly 100 lots delivered, and all money and goods accounted for | Pass |
| At least three viable strategies | All five reach civilization stage 3, stay solvent and cover essential needs in every test country | Pass |
| Healthy market, at least 90% | Clinics received 97.1% of the medicine they needed on days 1–30, and 98.8% on days 31–90. Food: 99.9% of ordered lots arrived, in the test where countries depend on imports | Pass |
| 48 hours on autopilot within 10% of manual play (doc 09) | Welfare −0.04%, treasury +0.03%, company money +0.41% for the middle country. The worst single country lost 3.4% welfare | Pass |

The balance numbers come from the 30-seed test: 1,440 scripted countries for 90 days.

## Milestones

| # | Result |
|---|---|
| H1 Rules | Waiting orders match again every hour. Prices stay between 50% and 200% of the reference price. |
| H2 Market on the server | 48 players trading at once lose nothing, and a crash leaves nothing half-done |
| H3 Market screens | The tour buys, sells, cancels and follows a shipment on the map |
| H4 Contracts | Every delivery pays exactly, and a missed one costs only the agreed deposit |
| H5 Autopilot | It never exceeds its limits and stops when its permission ends |
| H6 Computer-run countries | Same commands and limits as players, and labelled everywhere |
| H7 Review | This report |

**Tests:** 302 automated tests, including the client tour. The tour needs a screen, so it does not run on GitHub.

**Speed** on this computer, while another heavy test was running:
- A planet hour with 48 busy trading countries takes 0.17 s on average.
- Half a year of stored trades does not slow it down. Loading such a planet takes 0.9 s.
- One order takes about 0.05 s. If 48 players order in the same second, the last one waits about 5 s, because orders on a planet are handled one after another.

## Findings

**1. Computer-run countries solve the empty-planet problem.** This is a single scripted player after 30 days (90 planets each):

| | Alone | With seven computer-run countries |
|---|---|---|
| Reached civilization stage 3 | 60% | 97% |
| Upgraded a building | 22% | 77% |
| Out of medicine | 76% | 24% |

**2. Medicine is still scarce around day 30.** Clinic supply falls to about 92% in the days after day 30, then recovers, reaching 100% by day 90. On full planets, 8.6% of countries had no medicine left on day 30. I found and fixed one fault in the scripts: countries whose laboratory had no fuel did not buy medicine. The total hardly changed, so the cause is too little medicine on the planet, not only the scripts.

**3. By the old measure, medicine would fail.** Only 3% of the medicine ordered before day 30 arrived. That number counts the same unmet need again twice a day, which is why V3-007 replaced it. For players it still means that medicine orders often wait.

**4. The market is quiet at first.** On planets with eight computer-run countries, about 11 deals happen in the first ten days, and about 150 in each ten days after that. Early players will mostly trade with the reserve or by contract.

**5. Late trade is mostly timber:** 87% of traded goods in the last week of the 90-day test. More kinds of buildings should change this.

## Choices I made that the plan left open

- A contract offer is valid for 3 days, and a contract lasts at least 2 days.
- Leaving a contract early costs as much as the three misses that would end it.
- A country can have 20 contracts and offers at a time.
- Computer-run countries do not sign contracts.
- They stay when more players arrive. Nobody can take over their countries yet.

## Not done or not tested

- **Real players.** The market is the most complex screen so far, and only scripts have used it.
- **Cheating between friends.** Price limits soften it, but unusual trades are not yet recorded for review, as the plan had promised. This belongs with moderation in Stage 5.
- **Other computers.** The client has run on one Windows PC.
- **Long real-time runs.** Days were simulated, not waited for.
- **Before inviting outsiders:** email verification, password recovery, https hosting and backups.

## Next

1. Show the game to three to five people, and ask them to buy one good and switch on the autopilot.
2. Plan Stage 4: goals, rankings and a tutorial.
