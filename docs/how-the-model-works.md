# How the model works

The model is in [`fpl/model.py`](../fpl/model.py), the team advice in [`fpl/squad.py`](../fpl/squad.py) and the replay in [`fpl/backtest.py`](../fpl/backtest.py). Everything is computed from the public FPL API. [Back to the README](../README.md)

## From matches to expected points

1. **Team strength.** A team's attack is its players' expected goals (xG) per match. Its defence is the xG its goalkeepers have faced per match. Both are pulled slightly towards the league average, by adding three average matches to each record.
2. **Fixtures.** For each upcoming match, a team's expected goals for and against come from its own strength, the opponent's, and a 10% home advantage.
3. **Fixture difficulty** (1 easiest, 5 hardest) is the opponent's strength at that venue, from xG created and allowed. The cut-offs are fixed, so a 4 means the same every week. It is this model's rating, not FPL's official one. It can also be shown for attackers only (how many chances the opponent gives away) or defenders only (how dangerous the opponent's attack is).
4. **Players.**
   - Rates per 90 minutes (xG, xA, defensive contributions, saves) are pulled towards the position average, most strongly for players with few minutes.
   - Bonus is predicted from chances and defensive actions, not from bonus already won, which carries the same finishing luck as goals. For each position, a straight line is fitted to bonus per 90 on expected attacking points and defensive actions per 90 (saves for goalkeepers).
   - Expected minutes are minutes per team match this season, times FPL's chance-of-playing flag.
5. **Expected points per fixture** use FPL's scoring rules:
   - appearance points;
   - goals (10 for a goalkeeper, 6 defender, 5 midfielder, 4 forward) and assists (3);
   - clean sheets and goals conceded, from a Poisson model of goals against;
   - defensive contributions: 2 points for 10 actions as a defender, or 12 as a midfielder or forward;
   - saves (1 point per 3, scaled by how much the opponent attacks) and bonus (its attacking part is scaled with the fixture, like goals).
6. **Value** is a player's expected points over the next five gameweeks, minus what a straight line fitted to price predicts for that position. +8 means eight more expected points than a typical player at that price and position. Players need 270 minutes to get a value.

## Advice for your team

- **Selling prices** follow FPL's rule: you keep half of any price rise (rounded down to £0.1m) and take all of a fall. The price you paid comes from the last time you bought the player, ignoring Free Hit weeks. For players held since the team was created, it is the price in the gameweek the team joined.
- **Best XI** is the highest-scoring legal line-up: one goalkeeper, 3 to 5 defenders, 2 to 5 midfielders and 1 to 3 forwards. The captain is its top scorer.
- **Your own line-up** is scored the way FPL plays it. A starter with no chance of playing is replaced from the bench, and the vice-captain takes the armband if the captain is out.
- **A transfer's gain** is how much it raises your best XI plus captain over the next five gameweeks, with a 10% weight on the bench as cover. Upgrading a bench player barely counts, on purpose.

## Measuring the model

**Track record.** Before every finished gameweek from GW2, the model is re-run with only what was known at that deadline: season totals rebuilt from FPL's data for the earlier weeks, and fixtures not yet played. It is then scored on what happened. GW1 has no projection, because no matches had been played. The comparison is a simple rival: each player's points per appearance so far, with the same fitness rule and doubles counted.

**Your season.** The same replay scores your own team. From the squad you had each week, the model picks its XI and captain, and both line-ups are scored with FPL's rules, automatic substitutions and chips.

**How sure is a ranking?** Every pair of players among each week's top 60 projections is checked: did the one projected higher score more? For five gameweeks, the projection is the one made before the first of them. Below a certain gap that happens barely more often than a coin toss. Players inside the gap are marked **=** (level). The app measures it again as the season goes on, and it moves around:

| Replay of 2026/27 | One gameweek | Five gameweeks |
|---|---|---|
| GW2 to GW13 | 2 points (55% in the right order) | 12 points (52%) |
| GW2 to GW16 | 1 point (55%) | 6 points (53%) |
| GW2 to GW17 | 1 point (55%) | 4 points (53%) |

Until the replay has run on the server, the app uses the GW2 to GW17 figures.

**Chance of a haul.** Each captain option gets 20,000 simulated matches, built from the same pieces as the projection: whether he plays and for 60 minutes, goals and assists as random (Poisson) draws, goals conceded, saves, defensive contributions, and bonus tied to his returns. The simulations average to the projection. Checked on GW2 to GW13 of 2026/27, over each week's 40 highest projections (480 player-weeks), the model expected 9% to reach 10 points and 8% did. The highest chances ran too high: for the 60 highest, it expected 16% and 12% did. Read them as a ranking more than exact odds.

**Chip weeks.** These use each player's expected points for every gameweek left, from today's numbers. The best Triple Captain week has the highest single projection. The best Bench Boost week is the one where the four players outside your best XI project the most.

## Limitations

- **Expected minutes use season totals.** New signings and players back from injury can be under-rated. Check "Started X of the last 6" on the card.
- **Injured players keep their flag for all five gameweeks.** A player flagged 0% scores nothing for all five, even if due back sooner.
- **Defensive contributions are an estimate.** The chance of reaching the threshold comes from the player's season rate, not a match-by-match record.
- **Players who changed Premier League club count towards their new club.** The stats they built at the old club move with them, which slightly skews both teams' strength. This matters most after the January window.
- **Some scoring isn't modelled:** cards, own goals, penalty saves and penalty misses.
- **My team uses your last published squad.** Transfers for the coming gameweek stay private until its deadline. FPL doesn't publish your free transfers either, so you set that yourself.
- **Teams created mid-season use approximate purchase prices,** so a selling price can be £0.1m out.
- **The replay can't see past injury news.** FPL doesn't publish old fitness flags, so a player who missed the previous gameweek while his team played counts as 50% likely to play. Rescheduled matches count in the gameweek they were finally played.
- **Your season replays line-ups, not transfers.** It doesn't say what squad the model would have built.
- **Chip weeks far ahead are rough.** They use today's form, fitness and fixtures. Doubles are usually announced a few weeks ahead, and nearly always beat a single gameweek for Bench Boost and Triple Captain.
- **Transfer advice looks at one move at a time.** Two transfers together can beat two good singles.
- **The FPL API is public but undocumented.** It can change or limit requests without notice.
