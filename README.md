# FPL Moneyball

A live dashboard for Fantasy Premier League managers. It answers the three questions you have before each deadline: **who should I bring in for my budget, who should I captain, and whose fixtures are easiest?** It projects every player's expected points from the public FPL API, compares them with price, and refreshes every hour.

**[Open the live dashboard →](https://rahib-fpl-moneyball.streamlit.app)**

![Dashboard](docs/dashboard.png)

| | |
|---|---|
| **Problem** | FPL managers pick players on past points, which lag. Underlying numbers show who is creating chances, but turning them into "who's worth the money for the next five weeks" across 600+ players takes hours. |
| **What it does** | Projects expected points for every player and fixture with FPL's own scoring rules, ranks players by points above what their price predicts, and shows the result as player cards built for a phone an hour before the deadline. |
| **Built by** | Rahib Mabsur Chowdhury: product idea, the points model, design and interface. |

## What's on the page

- **Deadline bar.** The next gameweek, its deadline, a live countdown and how fresh the data is.
- **Transfers.** Pick a position, set your budget (and optionally a minutes floor, an ownership cap for differentials, and "fit players only"). You get five player cards ranked by value and a chart showing how far ahead each player is.
- **Player cards.** Photo, club badge, price, value score, expected points, ownership, penalty and set-piece duties, availability flag and the next five fixtures as difficulty chips. Tap a card to see where its expected points come from, per-90 numbers, points and starts in the last six gameweeks, news, and FPL's price-change progress.
- **Captain.** The six players with the most expected points in the next gameweek alone, among players at least 75% likely to play.
- **Fixtures.** Every team's next five gameweeks, easiest run first, with doubles and blanks shown.
- **All players.** A searchable, sortable table of everyone with minutes.

## How the numbers work

1. **Team strength.** A team's attack is its players' expected goals (xG) per match. Its defence is the xG its goalkeepers have faced per match. Both are pulled slightly towards the league average.
2. **Fixtures.** For each upcoming match, a team's expected goals for and against come from its own strength, the opponent's, and a 10% home advantage.
3. **Fixture difficulty** (1 easiest, 5 hardest) is the opponent's strength at that venue, from xG created and allowed, on fixed cut-offs so a 4 means the same every week. This is the Moneyball model's rating, **not FPL's official FDR**.
4. **Players.**
   - Per-90 rates (xG, xA, defensive contributions, saves, bonus) are pulled towards the position average for players with few minutes.
   - Expected minutes are minutes per team match this season, times FPL's chance-of-playing flag.
5. **Expected points per fixture**, using FPL's scoring rules:
   - appearance points;
   - goals (10 GKP, 6 DEF, 5 MID, 4 FWD) and assists (3);
   - clean sheets and goals conceded, from a Poisson model of goals against;
   - defensive contribution points (2 points for 10 defensive actions as a defender, 12 as a midfielder or forward);
   - saves (1 point per 3, scaled by how much the opponent attacks) and bonus.
6. **Value score.** A player's expected points over the next five gameweeks, minus what a straight line fitted to price predicts for that position. +8 means eight more expected points than a typical player at that price and position.

The model is in [`fpl/model.py`](fpl/model.py), with tests in [`tests/`](tests). The design decisions, sources and measured colour contrasts are in [`docs/design-principles.md`](docs/design-principles.md).

## Design

- **FPL-inspired dark theme.** Purple surfaces, white for anything you can tap, and one meaning per colour: green = in your favour, magenta = against you, amber = doubtful.
- **Fixture chips.** These use green and magenta rather than FPL's red and green, so they work for colour-blind users. They also use shape (solid, outlined or plain) and always print the number.
- **Measured contrast.** All text meets WCAG contrast, and keyboard focus shows a lilac ring.
- **Mobile first.** Filters sit in the page, not a sidebar that phones hide. Cards stack, and nothing scrolls sideways at 320 px.
- **Fonts.** Barlow Condensed and Barlow (free, open licence), with tabular figures so numbers line up.

## Tech stack

Python, Streamlit, pandas, NumPy, Plotly, requests. Tests with pytest.

## Run it locally

```bash
git clone https://github.com/rahibchy/fpl-moneyball.git
cd fpl-moneyball
pip install -r requirements-dev.txt
streamlit run app.py
pytest
```

It opens at http://localhost:8501 and needs an internet connection for the FPL API.

## Project structure

```text
app.py                     page layout, styles and charts
fpl/data.py                FPL API calls and image URLs
fpl/model.py               team strength, fixtures, expected points, value score
fpl/ui.py                  HTML for player cards, fixture chips, deadline bar and fixture grid
tests/                     model and HTML tests (no network needed)
.streamlit/config.toml     theme
docs/design-principles.md  design research brief with sources
docs/dashboard.png         screenshot used in this README
```

## Version history

- **v1:** price vs ICT Index with an OLS trendline.
- **v2:** price vs xGI, xGI per 90, next five fixtures with difficulty ratings.
- **v2.1:** value score and top five picks, live season and gameweek header, hourly refresh, dark redesign.
- **v3 (current):** an expected-points model with FPL scoring, value per position, player cards with photos, a captain view, a fixture grid and an FPL-inspired, mobile-first redesign.

## Limitations

- **Expected minutes use season totals.** Players back from injury, and new signings, can be under-rated. Check "Started X of the last 6" on the card.
- **Injured players stay at their flag for all five gameweeks.** A player flagged 0% scores nothing for all five, even if due back sooner.
- **Defensive contributions use a Poisson estimate.** The chance of reaching the threshold comes from the player's season rate, not the player's match-by-match record.
- **Players who moved between Premier League clubs this season count towards their new club's numbers.** The stats they built at their old club are included, which slightly skews both teams' strength. This matters most after the January window.
- **Some scoring isn't modelled:** cards, own goals, penalty saves and penalty misses.
- **The FPL API is public but undocumented.** It can change or rate-limit without notice.

Unofficial fan project, not affiliated with or endorsed by the Premier League or Fantasy Premier League. Player photos, club badges and data belong to their owners. Images load from the official sources and aren't stored in this repository.
