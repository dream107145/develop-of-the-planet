# Stage 4 report: goals and competition

**Short answer:** Stage 4 is built, and three of the four gate points pass. The first one is still open, because it needs real people: do new players manage the first tasks without help? Everything for that test is ready in the [guide for the host](playtest/HOST_GUIDE.md).

**Try it:** `python scripts/play.py` (setup is in the [README](../README.md)). It updates an existing planet to the new rules. The practice planet is in the main menu.

| | |
|---|---|
| ![The tutorial shows which button to use next](stage4/tutorial.jpg) | ![Goals and useful next steps](stage4/goals.jpg) |
| ![Rankings within one age group](stage4/rankings.jpg) | ![A country's records and story](stage4/profile.jpg) |

The pictures come from the automated tour, which skips ahead to civilization stage 3.

## Exit gate

| Requirement | Evidence | Result |
|---|---|---|
| At least 80% of new testers finish the first real tasks without help, and make their first trade decision within 15 minutes | The automated tour finishes the whole tutorial through the real buttons. That shows that it works, not that people understand it | **Open** |
| Basic ranking cheats do not work | Two friends who trade in circles, give goods away or sign tiny contracts every day score no more than friends who each buy one ordinary lot a day. Circles and gifts are found and recorded | Pass |
| Late joiners are compared fairly | Countries that join on day 40 are ranked apart from the older ones. At the same age, they score no lower than the first countries did | Pass, with a limit (finding 2) |
| An outage changes no score | Two equal planets, one updated every hour and one stopped for five days, end with exactly the same rankings | Pass |

The 30-seed test (1,440 scripted countries for 90 days) also passes all earlier balance targets with the new rules.

## Milestones

| # | Result |
|---|---|
| I1 Score rules | Contracts need three different partners, and only different kinds of upgrades count. Worked examples match by hand |
| I2 Rankings | One score with seven parts, five special rankings and three age groups |
| I3 Unusual trades | Recorded with the reason. The points wait for your decision |
| I4 Seasons | A season of 60 days ends once, with the right medals, and changes no money or goods |
| I5 Tutorial | Five tasks on a private planet, which leaves nothing behind when it is deleted |
| I6 Goals, rankings, profile | The tour uses all three |
| I7 Review | This report, and the material for testers |

**Tests:** 346 automated tests, including the client tour. The tour needs a screen, so it does not run on GitHub.

**Update rehearsal:** on a private copy of your planet, the update kept every country, caught up on 241 hours in 10 seconds, and all accounts added up.

## Findings

**1. Active countries still score almost the same.** The plan hoped that the new rules would spread the scores. They did not: on day 59, the best and worst tenth of always-active scripted countries are 2.7 points apart, compared with about 4 before. Playing or not still matters a lot (10 planets of 48 countries):

| | Score |
|---|---|
| Never playing | 58 |
| Always playing, day 7 | 68 |
| Always playing, day 30 | 86 |
| Always playing, day 59 | 87 |

The scripts all play in a similar way and sign no contracts, which are worth up to 7 points. Real players will probably differ more, but only real play can show that.

**2. The middle age group is wide.** "Growth" runs from day 15 to day 60, as doc 16 says. A country in its third week has about 71 points and competes with countries at 87. Within the first two weeks this problem does not exist.

**3. Starting late is even an advantage in the first weeks.** In one test, countries that joined on day 40 scored about 74 at two weeks of age, and the first countries about 64. The older planet already sells cement and steel.

**4. One small delivery a day is worth up to 4 points.** Doc 16 counts whether goods were delivered, not how many. Everyone can do this, so it is no cheat, but it is an easy habit to exploit.

**5. Honest trade is rarely flagged.** On planets with eight active countries, about one case came up in 23 weeks of planet time. With 48 countries, none came up in 16 weeks.

**6. Medicine is still scarce around day 33.** Clinics then receive 92% of what they need. This is about the same as in Stage 3.

## Choices I made that the plan left open

- **What counts as unusual:** goods worth 100,000 C sent back and forth within seven days, or 700,000 C of value given away. The limits come from measuring honest scripted trade.
- While a case is open, the two countries also have no place in the trade ranking.
- Trade with the planetary reserve does not count as a trading partner.
- A country's first, incomplete day has no score.
- There is no "most improved" ranking. Every country starts equal, so it would show the same order as the main one.
- The practice planet lasts 30 days, and a new one replaces the old one.

## Not done or not tested

- **Real players.** No one outside the project has played yet.
- **A full season with real players.** Medals need ten players in an age group, so small planets will only have a ranking.
- **Other computers.** The client has run on one Windows PC.
- **Before inviting outsiders over the internet:** email verification, password recovery, https hosting and backups. Until then, testers have to play on your computer.

## Next

1. Invite three to five people and write the results into the [guide for the host](playtest/HOST_GUIDE.md).
2. Fix what confuses more than one of them.
3. Decide, with those results, whether findings 1, 2 and 4 need new score rules.
