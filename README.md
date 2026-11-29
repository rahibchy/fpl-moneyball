# FPL Moneyball Dashboard

A Streamlit dashboard that looks for undervalued Fantasy Premier League players. It compares each player's price with their expected goal involvement (xGI) and shows every player's next five fixtures with FPL's difficulty rating, using live data from the public FPL API.

![Dashboard](docs/dashboard.png)

## What it does

- **Live data:** pulls players, teams and fixtures from the public FPL API (`bootstrap-static` and `fixtures` endpoints) on every load, cached for the session.
- **Price vs xGI chart:** plots each player's price against total xGI, with bubble size showing xGI per 90 minutes. An OLS trendline marks the expected xGI for each price, so players well above the line produce more than their price suggests.
- **Fixture view:** lists each player's next five fixtures as opponent, home or away, and FPL's difficulty rating (1 easiest, 5 hardest), shown in the chart tooltip and the table.
- **Filters:** position, price range and minimum minutes played, so low-minute players do not distort the per-90 numbers.
- **Data table:** all filtered players sorted by xGI per 90, with points, minutes and availability for the next round.

## How it works

1. Fetch the two API endpoints with `requests`.
2. Map team IDs to names and build each team's next five unfinished fixtures with their difficulty ratings.
3. Convert xG, xA and xGI to numbers and compute `xGI per 90 = xGI / minutes × 90`.
4. Filter by the sidebar inputs and plot with Plotly Express, using a statsmodels OLS trendline across all filtered players.

## Tech stack

Python, Streamlit, pandas, requests, Plotly Express, statsmodels.

## Run it locally

```bash
git clone https://github.com/rahibchy/fpl-moneyball.git
cd fpl-moneyball
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501. It needs an internet connection for the FPL API.

## Project structure

```text
app.py             Streamlit app: data loading, filters, chart and table
requirements.txt   Python dependencies
docs/dashboard.png Screenshot used in this README
```

## Version history

- **v1:** price vs ICT Index with an OLS trendline.
- **v2 (current):** price vs xGI, xGI per 90 and next-five fixtures with difficulty ratings.

## Limitations

- xGI totals favour players with more minutes; use the minutes filter or read the bubble size (xGI per 90).
- The FPL API is undocumented and can change or rate-limit without notice.

Built by Rahib Mabsur Chowdhury.
