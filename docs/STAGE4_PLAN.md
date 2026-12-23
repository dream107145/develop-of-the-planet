# Stage 4 plan: goals and competition

**Status:** approved by the owner on 2026-12-24, including decisions U1 to U6, and built. See the [report](STAGE4_REPORT.md). The test with real people is still open.

**Goal:** a new player learns the basics on a private practice planet, always sees what to aim for, and can compare their country fairly with others of the same age.

**Exit gate** (doc 11, with targets from doc 09):
1. At least 80% of new testers finish the first real tasks without help, and reach their first trade decision within 15 minutes. **This needs real people (decision U6).**
2. Basic attempts to cheat in the rankings do not work.
3. Players who join late are compared fairly.
4. An outage changes no score.

## 1. What I tested first

I ran the score from doc 16, the National Development Index (0 to 100), on 480 scripted countries for 59 days.

| How often the player acts | Day 7 | Day 30 | Day 59 |
|---|---|---|---|
| Never | 58 | 58 | 58 |
| A quarter of the time | 65 | 69 | 81 |
| Always | 70 | 86 | 85 |

**What works:** playing pays off, and doing nothing does not. All five strategies end close together.

**Two problems to solve before anyone is ranked:**
- **A tiny contract would decide the ranking.** Contracts are worth 7 of the 100 points, and one very small contract with a friend already earns all 7. On day 59, only about 4 points separate the top tenth of active countries from the bottom tenth (decision U2).
- **Repeating one upgrade gets full marks.** The test counts every upgrade, and 94% of active countries reach the maximum by day 59. Doc 16 asks for *different* upgrades. Counted that way, scripted countries drop from about 85 to 73 points, because they upgrade only one kind of building (decision U3).

**Practice planet:** the server creates a small map in about 0.1 s and simulates a day on it in about 0.02 s. A private planet for each new player is therefore cheap.

## 2. Scope

**Included**
- Tutorial on a private practice planet with fast time
- Goals: civilization stages 1 to 3, and a next step that suits the country's situation
- Daily score, rankings by age group, and special rankings
- 60-day seasons with titles and medals
- Country profile with records, history and medals
- Recording of unusual trades and contracts, which Stage 3 left open

**Not included:** civilization stages 4 to 6 and research (their content does not exist yet; doc 16 says not to present them as near), separate challenge worlds, prizes with any effect on the game, military rankings, AI advice, chat.

## 3. Milestones

| # | Milestone | Done when |
|---|---|---|
| I1 | Score rules: contract and upgrade points, exact examples | Worked examples match by hand; the 30-seed suite runs with the new score; two friends with tiny contracts gain nothing |
| I2 | Daily scores and rankings on the server | The same data always gives the same scores; an outage or restart changes none; doc 16's rules for age groups and eligibility hold |
| I3 | Unusual trades and contracts are recorded and can be reviewed | Test cheaters are found; honest scripted players are rarely flagged, with the rate written down |
| I4 | Seasons, medals and history | A simulated season of 60 days ends with the right titles, exactly once, and changes no money or goods |
| I5 | Tutorial | A player finishes it in the real client in under 15 minutes; nothing from it reaches the real planet |
| I6 | Goals, rankings and profile screens | The automated tour uses all of them |
| I7 | Gate review | The gate is shown working, with a report like Stage 3's, and the test material for real people is ready |

## 4. Screens

| Place | Mockup | Shows |
|---|---|---|
| Tutorial | 07 | One task at a time, with the right place highlighted, and "Skip" |
| Goals | 29 | Stages 1 to 3, what is missing, and a suggested next step |
| Rankings | 30 | Your age group, the score and its seven parts, special rankings, and days left in the season |
| Profile | 50 | Flag, records, history and medals; other players see the public part |

**Differences from the mockups:** no bonuses for stages, no prizes such as credits or influence, no military or science ranking, and no game speed buttons outside the practice planet. Doc 16 forbids rewards that make a country stronger.

**The tutorial's five steps:** read your country's needs, build a farm, find out why a building stands still and fix it, buy a good and receive it, and set up the autopilot. A button moves time forward.

## 5. Decisions

| # | Question | Recommendation |
|---|---|---|
| U1 | Must players finish the tutorial? Doc 16 lists it as a condition for stage 1. | No, it can be skipped and repeated. It uses a private practice planet with computer-run neighbours, which is deleted afterwards. |
| U2 | How do contracts count, so that friends cannot cheat? | Full points need fulfilled contracts with **three different players**; one partner gives a third of the points. A contract must be worth at least **100,000 C** in total to count. Contracts are only possible between players, so on nearly empty planets these points are out of reach for everyone. **These are new numbers.** |
| U3 | Which upgrades count? | Five *different* kinds of building, as doc 16 says. Upgrading the same kind again still helps the economy, but not the technology score. I1 also teaches the scripted players to do this. |
| U4 | How do seasons run? | 60 planet days, counted from the start of each planet. Titles and medals only. Computer-run countries are shown, but have no place. Fewer than ten eligible players in an age group means a ranking without awards (doc 16). |
| U5 | What happens to unusual trades? | The server records them and holds the contract points involved until you decide with a simple command. It takes nothing away and bans nobody. A price alone never counts as proof: in my test, a quarter of honest trades were more than 25% below or 50% above the reference price. |
| U6 | Who tests with real people? Doc 09 asks for 12 to 20 testers, and no one but you has played yet. | You invite them, starting with three to five people as soon as I5 is ready. I prepare the task sheet, the questions and a results page. Until then, the first point of the gate stays open, and I will report it as open. |

## 6. Main risks

- **The first gate point is out of my hands.** Automated tests can show that the tutorial works, not that people understand it.
- **Testers need access.** The game runs only on your computer. Testers would have to come to it, or the game needs hosting with https, email verification and backups, which is planned for Stage 5.
- **Rankings feel empty at first.** Awards need ten players of similar age. Until then, a player mostly compares with their own past and with computer-run countries.
- **Scores are close together.** After U2 and U3 the differences should grow, but I1 has to show it.
- **Highlighting the right place in the tutorial** depends on every screen. Later screen changes can break it, so the automated tour will play the whole tutorial.

## 7. Working rules

As before: work on a `stage-4` branch, one commit per milestone, tests written from the specs, and no balance change without approval.
