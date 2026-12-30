# What each tab does

My team, Insights and Accuracy were photographed on 30 December 2026, before the GW19 deadline; the other screenshots are from 4 December, before GW14. [Back to the README](../README.md)

## Transfers

Choose a position and a budget, and rank by expected points or by value for money. The top pick gets a full card showing where its points come from; the next nine follow as a list with each player's fixtures. *Filters* holds a minutes floor, an ownership cap and "fit players only".

With your team ID entered, the budget starts at your bank plus what your lowest-projected player in that position sells for, players you own are left out, and every row says which of your players it would replace and what that adds. Rows marked **=** are too close to No. 1 to call.

## My team

![My team: four numbered steps on the left, the team after each step on the right](my-team.png)

How to get from the team you have to the one the model would pick, in numbered steps. Step 1 sets the line-up and step 2 the captain: both are free, and the top of the page shows your expected points before and after them. Step 3 is the transfer that adds the most over five gameweeks, and step 4 the best one for the team you'd have after it (more steps if you hold more free transfers). *Why?* on each transfer shows where the extra points come from and both players' fixtures. The pitch shows the team today or after any step.

Transfers use your real selling prices and bank, respect the three-per-club rule, and say whether each is worth a free transfer or a 4-point hit. The squad in the picture is a made-up sample. The ID is kept in the page address, so you can bookmark it.

![Your season: overall rank, and your line-ups against the model's](your-season.png)

**Your season** shows your overall rank after every gameweek and what the model's line-up and captain would have scored from the squad you had that week. In this example the manager's own picks beat the model's by 73 points.

## Insights

![Insights: value, ownership, finishing, the market and team strength](insights.png)

Each chart's title says what it found this week. With a team ID set, your own players are ringed or marked with a dot.

- **Value.** Price against expected points for one position, with the five best-value players labelled.
- **Differentials and traps.** Expected points against ownership.
- **Finishing.** Goals minus expected goals.
- **The market.** This gameweek's biggest net transfers in and out.
- **Team strength.** Every club's attack against its defence: the numbers behind fixture difficulty.

## Captain

![Captain: top pick, widely owned picks and differentials](captain.png)

The top pick for the next gameweek among players at least 75% likely to play, then widely owned picks (10% or more) and differentials (under 10%). Each shows its chance of 10 or more points, which is 20 or more with the armband.

## Fixtures and season planner

![Season planner: chips left and the best weeks for them](season-planner.png)

Every team's next five gameweeks, easiest run first, for everyone, attackers or defenders. Below that, blanks and doubles for the rest of the season, every chip window, and the best week left for Triple Captain and (with your squad) Bench Boost.

## All players

![All players: search, filters and fixtures coloured by difficulty](all-players.png)

Search by name or club (accents and capitals don't matter), filter, and sort by any of nine measures or any column. Click a name for the player card, or tick up to three rows to compare them.

## Compare

![Compare: up to three players side by side](compare.png)

On each row the best value is green and the worst red, only when the gap is big enough to matter. Four panels show expected points per gameweek, where those points come from, points over the last ten gameweeks, and fixtures.

## Accuracy

![Accuracy: gameweeks won, projected against scored points, one gameweek's top picks, and captains](track-record.png)

The model checked against what happened, replayed from GW2 with only what was known at each deadline: how many gameweeks it ordered players better than points per game, whether players projected to score more did, its ten highest projections for any gameweek you open (misses included), and its captains against the crowd's.

## Links and versions

The open tab and your team ID live in the page address, for example `?tab=Insights&team=1234567`.

- **v1:** price against FPL's ICT Index, with a trend line.
- **v2:** price against expected goal involvement (xGI), with the next five fixtures.
- **v2.1:** value score, top five picks and hourly refresh.
- **v3 (current):** the expected-points model, team advice, track record, captain chances and season planner.

The design rules, sources and contrast measurements are in [design-principles.md](design-principles.md).
