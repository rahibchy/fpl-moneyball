# FPL Moneyball

A live dashboard for Fantasy Premier League managers. It answers the questions you have before each deadline: **who should I bring in for my budget, who should I captain, whose fixtures are easiest, and what should I do with my own team?** It projects every player's expected points from the public FPL API, compares them with price, and refreshes every hour.

**[Open the live dashboard →](https://rahib-fpl-moneyball.streamlit.app)**

![Dashboard](docs/dashboard.png)

![My team: pitch view, captain and transfer advice](docs/my-team.png)

![Insights: value map, differentials, finishing, the market and team strength](docs/insights.png)

![All players: search, filters, and fixtures coloured by difficulty](docs/all-players.png)

![Compare: up to three players side by side](docs/compare.png)

| | |
|---|---|
| **Problem** | FPL managers pick players on past points, which lag. Underlying numbers show who is creating chances, but turning them into "who's worth the money for the next five weeks" across 600+ players takes hours. |
| **What it does** | Projects expected points for every player and fixture with FPL's own scoring rules, ranks players by points above what their price predicts, and shows the result as player cards built for a phone an hour before the deadline. |
| **Built by** | Rahib Mabsur Chowdhury: product idea, the points model, design and interface. |

## What's on the page

- **Header band.** The next gameweek's deadline with the time left as the biggest number (updated each time the page refreshes), and how fresh the data is.
- **Transfers.** One row of controls: position, budget, and rank by expected points (the default: money left in the bank scores nothing) or value for money (a *Filters* button holds a minutes floor, an ownership cap for differentials and "fit players only"). The top pick gets a full player card explaining where its points come from; the next nine follow as a ranked list with each player's fixtures as small chips and the other score (value or points) beside the price. Tap any row for that player's card.
- **Player cards.** Photo, club badge, price, value score, expected points, ownership, penalty and set-piece duties, availability flag and the next five fixtures as difficulty chips. Tap a card to see where its expected points come from, per-90 numbers, points and starts in the last six gameweeks, news, and whether a price change is building.
- **My team.** Enter your FPL team ID to see captain and line-up advice first, then your squad on a pitch with the best XI and captain for the next gameweek, how many expected points that adds over your current line-up, and the five single transfers that add the most over the next five gameweeks. Transfers use your real selling prices and bank, respect the three-per-club rule, and say whether each is worth a free transfer or a −4 hit. Tap any player on the pitch, or a name in the transfer list, for a small player card. The ID is kept in the page address, so you can bookmark it.
- **Insights.** Five charts, one question each, each with its numbers in a table underneath:
  - **Who's worth the money?** Price against expected points for one position, with the line of what the price usually buys; the five best-value players are labelled. With a team ID in the address, your own players are ringed.
  - **Differentials and traps.** Expected points against ownership (log scale): top-fifth scorers few managers own, and widely owned players outside the top fifth.
  - **Finishing.** Goals scored minus expected goals: who is scoring above or below the chances they get. Two neutral colours, not green and red, because beating your xG can be skill or luck.
  - **The market.** This gameweek's biggest net transfers in and out, often a sign of a price change to come.
  - **Team strength.** Every club's attack against its defence, with each club's badge and short name (badges that would overlap are nudged apart), the numbers behind fixture difficulty.
- **Captain.** The six players with the most expected points in the next gameweek alone, among players at least 75% likely to play.
- **Fixtures.** Every team's next five gameweeks, easiest run first, with doubles and blanks shown.
- **All players.** Search every player by name or club (accents and capitals don't matter, so `odegaard` finds Ødegaard). Filter by position, club, price and availability, and under *More filters* by minutes played, ownership (for differentials), expected points, form, set-piece duties and value. Sort by any of nine measures or any column. Each row shows expected points per gameweek as a mini bar chart, all on one scale. Value is green when clearly above the price line; below it stays plain, because the best premium players always sit below a straight line. Each gameweek's fixture is a cell coloured by difficulty. Doubtful players are amber and injured ones red. Click a name for the player card, or tick up to three rows and press **Compare**.
- **Compare.** Up to three players side by side. Start from a quick pick (this week's captain options, or the best value in each position), type names, or send them from All players. The table is FIFA style: on each row the best value is green ▲ and the worst red ▼, only when the gap is big enough to matter (180 minutes, a point of expected points). It also shows injury news, a button for each player's full card, and four charts:
  - expected points per gameweek;
  - where those points come from (goals, assists, clean sheets, defensive contributions, bonus);
  - actual points over the last ten gameweeks;
  - each player's fixtures.
- **Shareable links.** The open tab and your team ID live in the page address (`?tab=Insights&team=1234567`).

## How the numbers work

1. **Team strength.** A team's attack is its players' expected goals (xG) per match. Its defence is the xG its goalkeepers have faced per match. Both are pulled slightly towards the league average.
2. **Fixtures.** For each upcoming match, a team's expected goals for and against come from its own strength, the opponent's, and a 10% home advantage.
3. **Fixture difficulty** (1 easiest, 5 hardest) is the opponent's strength at that venue, from xG created and allowed, on fixed cut-offs so a 4 means the same every week. This is the Moneyball model's rating, **not FPL's official FDR**.
4. **Players.**
   - Per-90 rates (xG, xA, defensive contributions, saves) are pulled towards the position average for players with few minutes.
   - **Bonus** is predicted from chances, not from bonus already won (which carries the same finishing luck as goals): per position, a straight-line fit of bonus per 90 on expected attacking points and defensive actions (saves for keepers) per 90.
   - Expected minutes are minutes per team match this season, times FPL's chance-of-playing flag.
5. **Expected points per fixture**, using FPL's scoring rules:
   - appearance points;
   - goals (10 GKP, 6 DEF, 5 MID, 4 FWD) and assists (3);
   - clean sheets and goals conceded, from a Poisson model of goals against;
   - defensive contribution points (2 points for 10 defensive actions as a defender, 12 as a midfielder or forward);
   - saves (1 point per 3, scaled by how much the opponent attacks) and bonus (its attacking part scaled with the fixture, like goals).
6. **Your team.**
   - **Selling prices** follow FPL's rule: you keep half of any price rise (rounded down to £0.1m) and take all of a fall. The price you paid comes from your transfer history (the last time you bought the player, ignoring Free Hit weeks), or, for players held since the team was created, the price in the gameweek it joined (the start-of-season price for teams that began in GW1).
   - **Best XI** is the highest-scoring legal line-up (one keeper, 3–5 defenders, 2–5 midfielders, 1–3 forwards); the captain is its top scorer. Your own line-up is scored the way FPL plays it: a starter who won't play is auto-subbed from the bench, and the vice-captain takes the armband if the captain is out.
   - **A transfer's gain** is how much it raises your squad's best XI plus captain over the next five gameweeks, with a small weight (10%) on the bench as cover. Upgrading a bench player barely counts, on purpose.
7. **Value score.** A player's expected points over the next five gameweeks, minus what a straight line fitted to price predicts for that position. +8 means eight more expected points than a typical player at that price and position.

The model is in [`fpl/model.py`](fpl/model.py), with tests in [`tests/`](tests). The design decisions, sources and measured colour contrasts are in [`docs/design-principles.md`](docs/design-principles.md).

## Design

- **Premier League light theme.** A light page with white cards, PL purple for text and anything you can tap, a purple header band with the deadline countdown, and one meaning per colour: green = in your favour, red = against you, amber = doubtful. All colours live in `fpl/theme.py` and were checked for contrast and colour blindness. Method notes sit behind ? icons so the pages stay clean.
- **Fixture chips.** Green for easy, red for hard, in one chip style everywhere. The bright green and the red differ in lightness as well as hue, so colour-blind users can still tell them apart (checked with a colour-blindness simulator). Chips also use shape (solid for 1 and 5, tinted and outlined for 2 and 4, a plain outline for 3) and always print the opponent.
- **Measured contrast.** All text meets WCAG contrast, and keyboard focus shows a lilac ring.
- **Charts that say one thing.** Context in grey, only the few points that matter labelled (placed so labels never collide), thin marks and hairline grids. The Compare player colours (blue, gold, plum) stay clear of green and red. They were checked on white with a colour-blindness validator (worst colour-blind ΔE 12.2), and each chart has a table view.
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
fpl/squad.py               your team: selling prices, best XI, captain, transfer search
fpl/charts.py              Plotly figures for Insights and Compare
fpl/scout.py               player search, filters and quick picks for All players and Compare
fpl/theme.py               every colour, by role (fill, mark, text), with contrast notes
fpl/ui.py                  HTML for player cards, fixture chips, pitch view, transfers and fixture grid
tests/                     model, squad, chart and HTML tests (no network needed)
.streamlit/config.toml     theme
docs/design-principles.md  design research brief with sources
docs/dashboard.png         screenshots used in this README
docs/my-team.png
docs/insights.png
docs/all-players.png
docs/compare.png
```

## Version history

- **v1:** price vs ICT Index with an OLS trendline.
- **v2:** price vs xGI, xGI per 90, next five fixtures with difficulty ratings.
- **v2.1:** value score and top five picks, live season and gameweek header, hourly refresh, dark redesign.
- **v3 (current):** an expected-points model with FPL scoring, value per position, player cards with photos, a captain view, a fixture grid, an FPL-inspired, mobile-first redesign, a My team view with a pitch, line-up and transfer advice, an Insights tab of five charts, a searchable scouting table with filters, and a Compare tab.

## Limitations

- **Expected minutes use season totals.** Players back from injury, and new signings, can be under-rated. Check "Started X of the last 6" on the card.
- **Injured players stay at their flag for all five gameweeks.** A player flagged 0% scores nothing for all five, even if due back sooner.
- **Defensive contributions use a Poisson estimate.** The chance of reaching the threshold comes from the player's season rate, not the player's match-by-match record.
- **Players who moved between Premier League clubs this season count towards their new club's numbers.** The stats they built at their old club are included, which slightly skews both teams' strength. This matters most after the January window.
- **Some scoring isn't modelled:** cards, own goals, penalty saves and penalty misses.
- **My team shows the squad FPL has made public.** Transfers you've made for the coming gameweek stay private until its deadline, so the page uses your last published squad. FPL doesn't publish how many free transfers you have either, so you set that yourself.
- **Teams created mid-season use approximate purchase prices.** FPL doesn't publish what a new team paid for its first squad, so the page uses that gameweek's prices; a price change between joining and the deadline can put a selling price £0.1m out.
- **Transfer advice looks at one move at a time.** Each suggestion is the best single swap; two transfers together can beat two good singles.
- **The FPL API is public but undocumented.** It can change or rate-limit without notice.

Unofficial fan project, not affiliated with or endorsed by the Premier League or Fantasy Premier League. Player photos, club badges and data belong to their owners. Images load from the official sources and aren't stored in this repository.
