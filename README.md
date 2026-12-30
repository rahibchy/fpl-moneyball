# FPL Moneyball

[![Tests](https://github.com/rahibchy/fpl-moneyball/actions/workflows/tests.yml/badge.svg)](https://github.com/rahibchy/fpl-moneyball/actions/workflows/tests.yml)

A live dashboard that tells Fantasy Premier League managers who to buy, who to captain and what to change in their own team before each deadline.

**[Open the live dashboard](https://rahib-fpl-moneyball.streamlit.app)** (no login needed)

![Transfers tab: the best midfielders by expected points, with the top pick explained](docs/dashboard.png)

| | |
|---|---|
| **Problem** | Most managers pick players on past points, which are partly luck. The numbers that show who is creating chances are public, but turning them into "who is worth the money for the next five weeks" for every player takes hours. |
| **What it does** | Projects each player's points for the next five gameweeks with FPL's own scoring rules, compares that with price, and gives a direct answer. Data comes from the public FPL API and refreshes hourly. |
| **My role** | Rahib Mabsur Chowdhury: product idea, points model, design and interface. |

## What you can do with it

- **Transfers:** set a position and a budget, get the best ten players, and see where the top pick's points come from.
- **My team:** enter your FPL team ID to see, step by step, how to improve it: line-up, captain, then the best transfers in order, using your real selling prices and bank.
- **Captain:** the top pick, then safe choices and rarely owned ones, each with the chance of scoring 10 or more.
- **Fixtures and season planner:** every club's next five matches by difficulty, blank and double gameweeks, and the best weeks left for your chips.
- **Insights:** charts for value, ownership, finishing, the transfer market and team strength.
- **Accuracy:** how the model's past projections turned out, gameweek by gameweek, misses included.
- **All players and Compare:** search and filter the full list, then put up to three players side by side.

[More on each tab, with screenshots](docs/features.md)

## How it works

1. Rate every club's attack and defence from expected goals (xG), a measure of the chances created and allowed.
2. Use both clubs' ratings and home advantage to estimate the goals in each upcoming match.
3. Combine that with each player's own chances, defensive work and minutes, and score it with FPL's rules.
4. Fit a line of expected points against price for each position. A player's **value** is how far above that line they sit.

It is a transparent statistical model, not machine learning, and every step can be explained on the page. [Full method](docs/how-the-model-works.md)

## Does it work?

The app checks itself. It re-runs the model before every past gameweek using only what was known at that deadline, then compares the projections with what happened. For gameweeks 2 to 17 of 2026/27 (16 gameweeks, checked on 30 December 2026):

| Check | Model | Compared with |
|---|---|---|
| Ranking players (average rank correlation, 1 is perfect) | **0.53** | 0.49 for points per game so far |
| Gameweeks where it ranked players better | **14 of 16** | 1 level, 1 worse |
| Average miss for each week's 60 highest projections | **2.9 points** | |
| Captain points from its top pick | **252** | 248 for the most-captained player |

So it ranks players a little better than points per game, and its captain picks have done about as well as following the crowd (they were 10 points behind after gameweek 13). Close calls are near a coin toss: players within 4 points of each other over five gameweeks finished in the projected order only 53% of the time, so the app marks them as level. The live site updates these figures as the season goes on.

![Accuracy tab: gameweeks won, projected against scored points, one gameweek's top picks, and captains](docs/track-record.png)

## Run it locally

You need Python 3.12 or later and an internet connection for the FPL API.

```bash
git clone https://github.com/rahibchy/fpl-moneyball.git
cd fpl-moneyball
python -m venv .venv
```

Activate the environment with `.venv\Scripts\activate` on Windows or `source .venv/bin/activate` on macOS and Linux, then:

```bash
pip install -r requirements-dev.txt
streamlit run app.py
```

The dashboard opens at http://localhost:8501. To run the tests, which need no network, use `pytest`.

**Built with** Python, Streamlit, pandas, NumPy and Plotly.

## Project structure

```text
app.py              the page: tabs, controls and styles
fpl/data.py         FPL API calls and image addresses
fpl/model.py        team strength, fixtures, expected points, value, haul simulation
fpl/squad.py        your team: selling prices, best XI, captain, transfers
fpl/backtest.py     the replay that measures the model
fpl/planner.py      blanks, doubles, chips and the best weeks for them
fpl/scout.py        search and filters
fpl/charts.py       Plotly charts
fpl/ui.py           player cards, fixture chips and the pitch
fpl/theme.py        colours
tests/              pytest suite
docs/               method, features, design notes, screenshots
```

## Limitations

- Expected minutes come from season totals, so new signings and players back from injury can be under-rated.
- An injured player keeps today's fitness flag for all five gameweeks.
- Cards, own goals, penalty saves and penalty misses are not modelled.
- Transfer advice picks the best single swap, then the best one after it. It does not search for pairs that only work together.
- FPL keeps your latest transfers private until the deadline, so My team uses your last published squad.
- The FPL API is public but undocumented, and can change without notice.

[All known limitations](docs/how-the-model-works.md#limitations)

Unofficial fan project, not affiliated with the Premier League or Fantasy Premier League. Player photos, club badges and data belong to their owners and are loaded from the official sources. The screenshots in `docs/` show some of them.

## Licence

The code is under the [MIT licence](LICENSE). It does not cover FPL data, player photos or club badges.
