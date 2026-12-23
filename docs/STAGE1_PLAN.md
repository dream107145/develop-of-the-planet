# Stage 1 plan: playable foundation

**Status:** approved by the owner on 2026-12-24, including E1–E4.

**Goal:** a person can sign in, see a fictional planet, claim a country and watch it live on a server. This is the first version you can open and look at.

**Exit gate** (doc 11):
1. Two users racing for the same country produce exactly one owner.
2. A country's starting money and goods are released exactly once, even after retries and crashes.
3. New viewers can read the map and the country's finances without help.

## 1. Scope

**Included:** accounts and login, one generated planet with 48 country slots, claiming and naming a country, the Stage 0 economy running in real time on the server, a read-only country dashboard, and a Windows desktop client.

**Not included:** building, policies and trade screens (Stages 2 and 3), tutorial, rankings, AI countries, chat, web and mobile builds, 3D building models, public hosting.

The country will run on its own but offer few choices until Stage 2.

## 2. How it fits together

```
Godot 4 client  →  FastAPI server  →  PostgreSQL + PostGIS
                        ↑                     ↑
                   app/domain  ←  simulation worker
```

- **One source of rules.** The server and worker both use the Stage 0 engine. The client never calculates money, goods or ownership.
- **Database:** accounts, postings, stock, buildings, slots and ownership are real tables with constraints. Only short-lived counters, such as rounding remainders, are stored as JSON.
- **Each simulated hour of a planet is saved in one transaction,** covering all its countries, because trades cross borders. A crash leaves either the whole hour or none of it, and a unique key stops the same hour being processed twice.
- **Claiming a country is one transaction.** Unique constraints on the slot, and on the user and planet, decide a race. The program does not rely on checking first.
- **Time runs at real speed.** Tests can use a faster clock. There are no pause or fast-forward buttons.

## 3. Milestones

**Progress:** all milestones are done; see the [Stage 1 report](STAGE1_REPORT.md). One exit-gate point still needs real viewers. CI has not run yet, because nothing has been pushed to GitHub.

| # | Milestone | Done when |
|---|---|---|
| F0 | Server skeleton, database migrations, dependencies, CI with a database | A health check passes locally and in CI |
| F1 | Saving and loading the economy | Doc 15's worked day is exact when run through the database; killing the worker mid-run gives the same final state |
| F2 | Accounts and login | Passwords are hashed; sessions expire and can be revoked; login attempts are rate-limited; one user cannot read another's private data |
| F3 | Planet generator and map API | The same seed always gives the same map; 48 valid regions with no overlaps; land area within ±5% |
| F4 | Claiming a country | 100 simultaneous claims on one slot give 1 success and 99 clean refusals, with money still conserved |
| F5 | Simulation worker and live updates | 48 countries keep up with real time; after an outage every missed hour is processed once, in order |
| F6 | Godot client | Sign in → planet → country → claim → dashboard works from start to finish |
| F7 | Gate review | Exit gate shown working, with a report like Stage 0's |

F6 can begin once F3's API is agreed.

## 4. Client screens

Seven of the 50 designed screens. Layout and style follow the mockups; content follows the specs.

| Screen | Shows |
|---|---|
| 01 Main menu | Continue, sign in, settings, exit |
| 02 Login | Sign in and register |
| 03 Planet selection | The one available planet, its age and free slots |
| 04 Planet map | Regions, borders, claimed and free countries |
| 05 Country selection | Land, deposits, trade distance and starting assets, with at least three to compare |
| 06 Country creation | Name, flag, capital and focus, then one confirmation |
| 08 Country overview | Map, the three separate accounts, essential needs, food reserve, welfare, server time |

**Differences from the mockups**
- C instead of $, and lots instead of tonnes or megawatts
- No pause or speed buttons
- An invented planet instead of Earth
- No production bonus for the chosen focus; it only sets suggested goals
- No social login buttons

## 5. What is needed on this machine

| Tool | Status | Action |
|---|---|---|
| Python 3.11 | Installed | None |
| PostgreSQL 18 | Installed, with a separate `develop_planet_dev` database and user | None |
| PostGIS | Installed (3.7.0) and enabled in that database | None |
| Godot 4 | Installed (4.8, standard) | None |
| Python packages | Partly installed | Added to the project during F0 |

The database password goes into a local `.env` file that git ignores. It should not be sent in chat.

## 6. Decisions

The owner accepted all four recommendations.

| # | Question | Recommendation |
|---|---|---|
| E1 | Use the PostgreSQL already on this machine, or Docker? | The existing PostgreSQL, with its own database and user. Other databases are not touched. |
| E2 | Is email verification and password recovery needed now? | Not yet. It needs an email provider. It becomes required before anyone outside the team is invited. |
| E3 | Which platform first? | Windows desktop. Web and mobile follow once the map's speed is measured. |
| E4 | How detailed should the first map be? | A stylized 2.5D map with colored regions, terrain and icons. Realistic terrain and 3D buildings come later. |

## 7. Main risks

- **Database speed.** The engine takes milliseconds per country-day in memory, but saving is slower. First measurement (F1): one hour of a 48-country planet takes about 0.15 seconds to simulate and save. F5: a clock that keeps the planet in memory needs about 0.03 seconds per hour.
- **Map quality.** A generated map can look dull or unfair. `scripts/render_map.py` draws several seeds side by side for comparison. The development planet uses seed 1.
- **Rules may still change.** Each slot stores its own list of deposits, so the number of deposit types can change later without rebuilding the map.

## 8. Working rules

As in Stage 0: one reviewable commit per milestone, tests written from the specs, and no balance changes without approval. Work continues on a `stage-1` branch.
