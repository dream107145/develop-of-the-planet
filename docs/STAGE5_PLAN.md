# Stage 5 plan: closed alpha

**Status:** approved by the owner on 2026-12-24, including decisions W1 to W6 (V3-029 to V3-034). J1 to J5 are built; J6 and J7 are open. On a Linux machine of GitHub the J5 setup, backup, copy and drill work; the rented server is still to come.

**Goal:** 24 invited people play over the internet on one planet with 24 computer-run countries. The game stays correct, safe and fast, and we learn whether it is fun.

**Exit gate** (doc 11, with targets from docs 09 and 12):
1. No money, goods or countries are lost or doubled during the whole alpha.
2. The security tests pass, and a report from a player is handled by a person.
3. With 48 countries and 24 players at once, 95% of requests take less than 0.3 s, and 95% of changes reach the players within 2 s.
4. A backup is restored on another database, with at most 15 minutes of play lost and at most 4 hours of work.
5. Feedback from the players is collected and evaluated. **This needs real people.**

The open point of Stage 4 (do 80% of new players manage the first tasks alone?) is answered here too.

## 1. What I tested first

I put 48 active countries on a private test database, let them run for 14 planet days, and then let 24 simulated players use the real server at the same time. Test computer: the owner's PC, with other programs running and with the test database's safe writing to disk switched off, so a real server may differ.

| | Goal | A decision every 10 s per player | Every 30 s (computer busier) |
|---|---|---|---|
| Opening the country page (95% faster than) | 0.3 s | 0.16 s | 0.26 s |
| **Making a decision** (95% faster than) | 0.3 s | **0.42 s** | **0.75 s** |
| A change reaches the other players (95%) | 2 s | 0.9 s | 0.9 s |
| Simulating and saving one planet hour (typical) | – | 0.08 s | 0.13 s |

**What works:** simulating is cheap. A backup takes about 1 s and restoring it 2 to 3 s. The restored planet was identical, and every table had the same number of rows.

**What must be solved:**
- **Decisions are too slow.** Each decision locks and saves the whole planet, and then every player's game reads three full pages again, even if nothing of theirs changed.
- **Storage grows.** 14 planet days take about 120 MB, mostly the money records. In real time that is about 3 GB a year. At the speed of your own planet (60 times) it would be about 0.5 GB a day.
- **Fast time breaks the offline promise.** The game protects a country for 48 planet hours. At 60 times the normal speed that is only 48 real minutes, and the 7 days of the autopilot are under 3 hours. See decision W2.
- **Nobody can play over the internet yet.** There is no Windows program to hand out, no encrypted connection, no email check and no way to recover a password.

**After J1** (`LOAD_TEST=1 python -m pytest -s server/tests/test_load.py`; same computer, a decision every 10 s per player, now with safe writing to disk): 95% of decisions take less than 0.13 s and of pages less than 0.05 s, and 95% of changes reach the players within 0.5 s. A player's game now reads again only what concerns that player, and money records older than ten days are summed up.

**The alpha planet, simulated** (J2: 30 seeds, 90 days, `python -m simulation_lab.alpha`): with 24 computer-run countries and 24 players who look after their country never, rarely, half the time or nearly always, all countries stay solvent and supplied. Compared with the 24 players alone, 2.6 to 3.4 times as many goods are traded, and the players' development score differs by one point at most (81.9 instead of 82.8 on day 90). Players who never act stay at civilization stage 1 or 2; everyone else reaches stage 3 by day 90.

**Operation** (J5: [server guide](SERVER_GUIDE.md), `server/tests/test_backups.py`, `server/tests/test_watch.py`): a backup every ten minutes, copied to a second place, and restored once a week into a separate database, where the planet must live on for an hour with right sums. A restored planet develops exactly like the original. For 9 countries after 20 days (75,000 rows) the whole drill takes 1.1 s on the owner's PC. The watcher writes to the owner about a late clock, wrong sums, newly made money, a full disk, a missing or failed backup, a failed drill, and a server or database that does not answer. The files for the Linux server have not run anywhere yet: this computer has no Linux. A job for GitHub that sets up the whole server and loses its database on purpose is ready and runs with the next push.

## 2. Scope

**Included**
- 24 computer-run countries beside 24 places for invited players
- Invitations, email check, password recovery, and a second sign-in step for the administrator
- Limits against floods of requests
- Reporting names, renaming, suspending an account, and appeals
- Backups, a restore drill, monitoring and warnings
- A Windows program that testers can download
- A page for the owner with the health of the planet's economy
- Feedback from inside the game

**Not included:** language-model AI (Stage 6), chat (so there is nothing to mute or block yet), web, Android and other versions, payments, war.

## 3. Milestones

| # | Milestone | Done when |
|---|---|---|
| J1 | Speed under load | The test above is part of the project and meets gate point 3, with safe writing to disk switched on; old money records are summed up without changing any balance |
| J2 | 24 computer-run countries | The 30-seed suite passes with 24 computer-run countries and 24 players of mixed activity; 24 places always stay free for people |
| J3 | Accounts and protection | Tests cover invitations, email check, recovery, the administrator's second step, request limits, and every action against every role |
| J4 | Moderation | A name can be reported, a person decides, the player can appeal, and each step is recorded and can be undone |
| J5 | Operation | A server can be set up from a written guide; a restore drill meets gate point 4; warnings arrive for a late clock, wrong sums, a full disk or a failed backup |
| J6 | Program for testers | A downloaded program connects to the alpha server on a second Windows computer; feedback can be sent from the game |
| J7 | Alpha and gate review | First 3 to 5 people, then up to 24; report like Stage 4's |

J1 to J4 need nothing from you after approval. J5 can be prepared and tested on this computer. J6 and J7 need the server from W1.

## 4. Decisions

| # | Question | Recommendation |
|---|---|---|
| W1 | Where does the alpha run? | One rented Linux server with its own domain name, in your name. You choose the provider and the monthly limit; I prepare everything and list what to order. Not on your PC: it would have to run day and night and be open to the internet. |
| W2 | How fast is alpha time? | **4 times real time.** A planet day takes 6 real hours, a season 15 real days, and 48 hours of protection last 12 real hours, enough for a night's sleep. Your own planet can stay at 60. |
| W3 | How many computer-run countries? | 24 of 48, as doc 11 says. This replaces the present limit of one in six (V3-012) on the alpha planet only. They keep today's scripts, act like players and stay labelled. |
| W4 | Who can join? | Only people with an invitation code from you. One code makes one account. The email address is checked and used only for sign-in and recovery. This needs an email service, which you choose together with W1. |
| W5 | Who moderates? | You decide, with simple commands. Nothing is punished automatically. A suspended country stays on its autopilot and is not given away. |
| W6 | What do we store about players? | Email, name, password hash, sign-ins and game actions. Players can download and delete their data; money records stay, without the name. Before the first invitation you need a short privacy text and terms. I can draft them, but a lawyer should check them: doc 07 asks for this. |

## 5. Main risks

- **Too few people.** 24 active testers are hard to find. The planet also works with fewer, because the computer-run countries trade.
- **The first real use on the internet.** Everything so far ran on one computer. That is why 3 to 5 people start first.
- **Costs.** Server, domain and email cost money every month. Nothing is ordered without your decision.
- **Rule changes during the alpha.** They are announced, and never silently change a balance.

## 6. Working rules

As before: work on a `stage-5` branch, one commit per milestone, tests written from the specs, and no balance change without approval.
