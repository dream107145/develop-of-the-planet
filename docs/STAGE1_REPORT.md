# Stage 1 report: can someone found a country and watch it live?

**Short answer:** yes. A player can register, look at the planet, compare countries, found one and follow it on a live server. Two of the three exit-gate points are proven by tests. The third, "new viewers understand it without help", still needs real people.

**Try it:** `python scripts/play.py` (setup is in the [README](../README.md)).

| | |
|---|---|
| ![Planet map with a comparison](stage1/map.jpg) | ![A country's land](stage1/country.jpg) |
| ![Founding a country](stage1/found.jpg) | ![Country overview after three days](stage1/overview.jpg) |

## Exit gate

| Requirement | Evidence | Result |
|---|---|---|
| Two users racing for one country produce exactly one owner | 100 players claimed the same country at once: 1 success and 99 clear refusals, in each of 20 repeated runs | Pass |
| Starting money and goods are released exactly once, even after retries and crashes | Eight simultaneous retries paid once. A crash at each of the 30 database steps of a claim left no trace, and the next try worked. | Pass |
| New viewers can read the map and finances without help | Checked only by the developer, from screenshots | **Not proven** |

To close the third point, show the game to three to five people who have not seen it. Without helping, ask them:
1. Which countries are free?
2. What does this country have in the ground?
3. How much money does the government have, and whose is the rest?
4. Are the people getting enough food?

## Milestones

| # | Result |
|---|---|
| F0 Server skeleton | Works on this computer. **The GitHub checks have never run**, because nothing has been pushed. |
| F1 Saving the economy | Doc 15's worked day is exact through the database. Killing the worker mid-run gives the same final state. |
| F2 Accounts | Hashed passwords, sessions that expire and can be revoked, limits on sign-in attempts |
| F3 Planet and map | Same seed, same map; 48 countries without overlaps; land area within 5% |
| F4 Claiming | See the exit gate |
| F5 Real-time clock | After an outage, every missed hour is processed once and in order, also with two clocks running or a lost database connection |
| F6 Client | An automated tour presses the real buttons, from registration to a running country. It also loses a race, survives a server restart and signs out. |

**Speed:** with 48 countries and 48 connected players on this computer, an hour is saved in about 25 ms (54 ms at most). All 48 screens show the new numbers within half a second.

**Fixed after the review:** losing the database at exactly the wrong moment could stop the clock for good (4 of 30 tries). It now reconnects after any error (60 of 60).

**Tests:** 140 automated tests, including the client tour. The tour needs a screen, so it runs only when asked and not on GitHub.

## Findings

**1. A country without decisions slowly loses company money.** In the tour, companies lost about 7,900 C a day out of 60 million. That is harmless, and expected until players can build in Stage 2. The overview shows such a loss as a note. It becomes a warning if a year at that rate would use up the money. That limit is my choice and is not in the specs.

**2. There is little to do after founding.** Building, policies and trade are not in this stage, and the game says so for buildings.

**3. Hospitals and universities are poor value** beside clinics and schools. This needs rebalancing before those buildings are added.

## Not done or not tested

- **Before inviting outsiders:** email verification, password recovery, https hosting and backups. The client refuses unencrypted connections to other computers.
- **Other computers:** the client has run on one Windows PC with an RTX 3050. Weaker graphics, other systems, web and mobile are untested.
- **Installer:** the game starts through Godot. There is no separate program file yet.
- **Long runs:** the clock was tested with moved start times and short runs, not over days of real time.
- **Accessibility:** keyboard control, larger text and reduced motion exist. Screen readers are untested.
- **Map detail:** hills and ground texture inside a country are decoration. Deposits, borders and terrain types come from the server.

## Next

1. Push to GitHub, so that the automatic checks run.
2. Show the game to a few people, with the questions above.
3. Plan Stage 2: building, production and policies, with a warning when a building lacks materials.
