# FPL Moneyball

A live dashboard that finds undervalued Fantasy Premier League players: the ones producing more expected goal involvement (xGI) than their price suggests, shown with their next five fixtures and how hard those fixtures are. It runs on the current season's data from the public FPL API and refreshes every hour.

**[Open the live dashboard →](https://rahib-fpl-moneyball.streamlit.app)**

![Dashboard](docs/dashboard.png)

| | |
|---|---|
| **Problem** | FPL managers pick players on past points, which lag. Underlying numbers like xGI show who is creating chances, but comparing them against price across 600+ players is slow. |
| **What it does** | Fits a price-vs-xGI trendline on the players you filter, ranks everyone by how far they sit above it, and surfaces the top five with their upcoming fixture difficulty. |
| **Built by** | Rahib Mabsur Chowdhury: product idea, metric design, data pipeline and interface. |

## Features

- **Always the current season.** Season, gameweek, last update time and the next deadline are read from the API and shown at the top, so it is clear the data is live.
- **Value score.** For the players shown, an OLS line predicts xGI from price. A player's value score is how far their xGI sits above that line; the table and the top picks are sorted by it.
- **Top 5 value picks** as cards: price, team, value score and the next fixture with its difficulty.
- **Market map.** Price against total xGI. Top picks are highlighted and labelled, marker shape shows position and size shows xGI per 90 minutes.
- **Fixture view.** Each player's next five fixtures as opponent, home or away, and FPL's difficulty rating (1 easiest, 5 hardest).
- **Filters.** Position, price range and minimum minutes, so low-minute players do not distort per-90 numbers.

## How it works

1. Fetch `bootstrap-static` (players, teams, gameweeks) and `fixtures` from the FPL API, cached for one hour.
2. Find the current gameweek and next deadline; build each team's next five unfinished fixtures with difficulty ratings.
3. Compute `xGI per 90 = xGI / minutes × 90` for every player.
4. Filter, fit `xGI = a × price + b` on the filtered players, and compute `value score = xGI − (a × price + b)`.
5. Render with Streamlit and Plotly in a dark, single-accent theme (`.streamlit/config.toml`).

## Tech stack

Python, Streamlit, pandas, NumPy, Plotly Express, statsmodels (chart trendline), requests.

## Run it locally

```bash
git clone https://github.com/rahibchy/fpl-moneyball.git
cd fpl-moneyball
pip install -r requirements.txt
streamlit run app.py
```

It opens at http://localhost:8501 and needs an internet connection for the FPL API.

## Project structure

```text
app.py                  data loading, value score, page layout and chart
requirements.txt        pinned Python dependencies
.streamlit/config.toml  theme (colours, fonts, corner radius)
docs/dashboard.png      screenshot used in this README
```

## Version history

- **v1:** price vs ICT Index with an OLS trendline.
- **v2:** price vs xGI, xGI per 90, next five fixtures with difficulty ratings.
- **v2.1 (current):** value score and top five picks, live season and gameweek header, hourly refresh, error handling, redesigned dark interface.

## Limitations

- xGI is a season total, so it favours players with more minutes; the value score compares like with like only within your filters.
- The FPL API is public but undocumented, and can change or rate-limit without notice.
