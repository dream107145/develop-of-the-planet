# Stage 3 plan: trade between countries

**Status:** approved by the owner on 2026-12-24, including T1 to T5. Built: see [STAGE3_REPORT.md](STAGE3_REPORT.md).

**Goal:** a player can buy and sell on a planetary market, agree regular deliveries with another country, and leave the game for two days with an autopilot that follows their limits.

**Exit gate** (doc 11, with targets from doc 09):
1. A delivered purchase settles exactly, to the last 0.01 C.
2. Partly filled orders and repeated commands never lose or double anything.
3. At least three different strategies are viable.
4. The market is healthy: at least 90% of funded, reasonably priced essential orders arrive on time. Medicine counts by what clinics receive (V3-007).

Doc 09 also asks that 48 hours on autopilot end within 10% of careful manual play. Stage 0 tested this with scripts; Stage 3 repeats it with the real autopilot.

## 1. What I tested first

The market engine exists since Stage 0, but players cannot reach it. I ran scripted countries for 30 days on planets with 2 to 48 active countries (560 countries for each kind of trade).

| Active countries | Reached civilization stage 3 | Upgraded a building | Out of medicine on day 30 |
|---|---|---|---|
| Any number, no trade (Stage 2 today) | 68–69% | 12–13% | 73–76% |
| 2, with trade | 65% | 31% | 62% |
| 4, with trade | 92% | 71% | 21% |
| 8, with trade | 100% | 89% | 10% |
| 16, with trade | 100% | 95% | 9% |
| 48, with trade | 100% | 91% | 11% |

"With trade" means an open market plus Stage 2's reserve shares. This is a quick test, not the 30-seed suite; H1 repeats it properly.

- **Trade solves most of the shortages from Stage 2**, once about eight countries take part.
- **A planet with two or three players has almost nobody to trade with.** That will be normal in early tests (decision T1).
- **The reserve does not need to sell more.** In Stage 0's tests it also offered goods on the market every day. Without those offers, progress is about the same from four countries up. Medicine is a little scarcer (decision T2).

**Two faults to fix in the engine:**
- If a transport terminal is full, two matching orders stay unmatched, even after there is room again.
- Goods can be sold for 0.01 C per lot. Two friends, or one person with two accounts, could hand over a whole country's stock. Doc 02 forbids such direct transfers (decision T5).

## 2. Scope

**Included**
- Market with buy and sell orders, price history and a full price preview (goods, 1% fee, transport)
- Shipments on the map, with arrival time and terminal capacity
- Supply contracts between two countries
- Autopilot for buying, selling, staffing and the approved building plan
- Messages about deliveries, orders and contract offers

**Not included:** tariffs (the specs fix them at 0% for now), chat, treaties and shared projects, tutorial and rankings (Stage 4), complete AI governments (Stage 5), road and rail networks, the 47 expansion buildings.

## 3. Milestones

| # | Milestone | Done when |
|---|---|---|
| H1 | Rules: waiting orders match again every hour, price limits, order limits | Both faults are fixed and tested; doc 15's worked day is still exact; the 30-seed suite runs with 2 to 48 active countries, with a written result |
| H2 | Market on the server: preview, order, cancel, order book, price history | 48 players trading at once lose nothing; repeating a command has one effect; a crash at any step leaves nothing half-done; the hourly update stays fast after months of trades |
| H3 | Market and shipment screens | A player buys, sells, cancels and follows a shipment on the map |
| H4 | Supply contracts | Both sides must agree; every delivery pays exactly; a missed delivery costs only the agreed deposit |
| H5 | Autopilot | It never exceeds its limits and stops when its permission ends; 48 hours away land within 10% of manual play |
| H6 | Computer-run neighbours, if T1 is accepted | They use the same commands and limits as players and are labelled everywhere |
| H7 | Gate review | The exit gate is shown working, with a report like Stage 2's |

H3 to H6 each extend the automated tour that plays the real client.

## 4. Screens

| Place | Mockups | Shows |
|---|---|---|
| Trade: market | 23, 24 | Prices, own stock, order book, and an order form with the full delivered price |
| Trade: shipments | 25 | Goods on the way, arrival times, terminal use |
| Trade: contracts | 26 | Offers, active contracts, reliability of the partner |
| Autopilot | 47 | Rules with their limits and end date, and what each one did |
| Messages | 46 | Deliveries, filled orders, contract offers, autopilot actions |

**Differences from the mockups:** C and lots as units; no pause or speed buttons; no fleets, trains or terminal expansion, because the rules do not define them; no free-form "if this, then that" editor, only a fixed list of safe rules; no defense rules.

## 5. Decisions (all accepted)

| # | Question | Recommendation |
|---|---|---|
| T1 | What if a planet has too few players to trade? | Add **simple computer-run countries** when a planet has fewer than eight active countries. They follow the scripts from our tests, without a language model, and are clearly labelled. At least 40 of the 48 countries stay free for people. Doc 11 plans AI governments for Stage 5; this brings a small part forward. |
| T2 | Does the reserve sell on the open market? | No. Keep Stage 2's equal share per country as a safety net. The market price then comes from the countries themselves. |
| T3 | What are the contract terms? The specs ask for a limited deposit but give no number. | From civilization stage 2, for at most 30 days. Each delivery is paid from money set aside the day before. Each side deposits 10% of the total value. A missed delivery costs the side at fault 10% of that delivery's value, paid from its deposit. Three misses end the contract. **These are new numbers.** |
| T4 | What may the autopilot do? | Buy when stock is low, sell surplus, pause factories without materials, and start projects from a building plan you approved. Each rule has a price limit and a daily spending limit. It never borrows, changes taxes or signs contracts. It is off until you switch it on, and permission ends after 7 days unless renewed. |
| T5 | How do we prevent gifts disguised as sales? | Allow prices only between 50% and 200% of the reference price, on the market and in contracts, and at most 20 open orders per country. **These are new numbers**, and H1 tests whether they hinder honest trade. |

## 6. Main risks

- **Price limits soften abuse but do not end it.** Someone with two countries can still sell at half price. The server will record unusual trade patterns for review; judging them needs a person and belongs to Stage 5.
- **Computer-run countries could crowd out people.** They get no advantage, and a planet that already has eight active countries gets no new ones.
- **Medicine stays the weakest good.** About one country in ten still ran out, even with trade. H1 shows whether that comes from the scripts or the rules. I will bring you the result before changing any balance number.
- **Many deals are timber.** Stage 0 found that about 87% of traded goods were timber, so the market may feel one-sided until more buildings arrive.
- **More screens, still no outside players.** The market is the most complex screen so far. Testing Stage 2 with three to five people now would show problems before Stage 3 builds on them.

## 7. Working rules

As before: work on a `stage-3` branch, one commit per milestone, tests written from the specs, and no balance change without approval.
