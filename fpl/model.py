"""The expected-points model and the value score.

Everything is computed from the public FPL API alone, and every step is simple enough to explain
on the page:

1. Team strength. Each team's attack is its players' total xG per match; its defence is the xG its
   goalkeepers conceded per match. Both are pulled slightly towards the league average so a few
   odd matches don't dominate.
2. Fixtures. For each upcoming match, a team's expected goals for and against come from its own
   strength, the opponent's, and home advantage. Fixture difficulty (1 easiest, 5 hardest) is the
   opponent's strength at that venue, on fixed cut-offs (DIFFICULTY_CUTS).
3. Players. Per-90 rates (xG, xA, defensive contributions, saves) are pulled towards the
   position average in proportion to how few minutes a player has. Expected minutes come from
   minutes per team match so far, times FPL's chance of playing. Bonus comes from a player's
   chances, not from the bonus they have already won (see bonus_rates).
4. Expected points per fixture, using FPL scoring: appearance, goals, assists, clean sheets, goals
   conceded, defensive contribution points, saves and bonus.
5. Value score: expected points over the next five gameweeks above what players at that price and
   position usually get (a straight line fitted per position).
"""
import math

import numpy as np
import pandas as pd

POSITIONS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
GOAL_POINTS = {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4}
CLEAN_SHEET_POINTS = {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0}
DC_THRESHOLD = {"GKP": None, "DEF": 10, "MID": 12, "FWD": 12}  # defensive contributions for 2 points
ASSIST_POINTS = 3
HOME_ADVANTAGE = 1.10    # home teams create about 10% more xG, away teams about 10% less
TEAM_PRIOR_GAMES = 3     # league-average matches added to each team's record
PLAYER_PRIOR_90S = 4     # position-average 90s added to each player's per-90 rates
HORIZON = 5              # gameweeks in the value window
MIN_MINUTES_FOR_VALUE = 270


def num(series):
    return pd.to_numeric(series, errors="coerce").fillna(0.0)


# --- Season -------------------------------------------------------------------------------
def season_meta(static):
    events = static["events"]
    current = next((e for e in events if e.get("is_current")), None)
    upcoming = next((e for e in events if e.get("is_next")), None)
    start_year = int(events[0]["deadline_time"][:4])
    return {
        "season": f"{start_year}/{(start_year + 1) % 100:02d}",
        "current_event": current["id"] if current else 0,
        "current_finished": bool(current and current.get("finished")),
        "next_event": upcoming["id"] if upcoming else None,
        "next_deadline": upcoming["deadline_time"] if upcoming else None,
        "total_players": static.get("total_players"),
    }


# --- Teams --------------------------------------------------------------------------------
def team_table(static, fixtures):
    """One row per team: ids, names, matches played, and attack/defence in xG per match."""
    teams = pd.DataFrame(static["teams"])[["id", "code", "name", "short_name"]]
    players = pd.DataFrame(static["elements"])
    fx = pd.DataFrame(fixtures)
    # Count matches that have kicked off, not just those FPL has marked finished: player totals update
    # live, while `finished` can lag a day or two behind the final whistle.
    started = fx["started"].fillna(False).astype(bool) if "started" in fx else fx["finished"]
    done = fx[started | fx["finished"]]
    played = pd.concat([done["team_h"], done["team_a"]]).value_counts()
    teams["played"] = teams["id"].map(played).fillna(0).astype(int)

    xg_for = num(players["expected_goals"]).groupby(players["team"]).sum()
    keepers = players[players["element_type"] == 1]
    xg_against = num(keepers["expected_goals_conceded"]).groupby(keepers["team"]).sum()

    games = teams["played"].clip(lower=1)
    raw_for = teams["id"].map(xg_for).fillna(0) / games
    raw_against = teams["id"].map(xg_against).fillna(0) / games
    w = teams["played"] / (teams["played"] + TEAM_PRIOR_GAMES)
    seen = teams["played"] > 0  # on the opening weekend, clubs yet to play would drag the average to zero
    mean_for, mean_against = (raw_for[seen].mean(), raw_against[seen].mean()) if seen.any() else (0.0, 0.0)
    teams["xg_for"] = w * raw_for + (1 - w) * mean_for
    teams["xg_against"] = w * raw_against + (1 - w) * mean_against
    return teams


def season_started(teams):
    """False before the first match: there is nothing to project from yet."""
    return bool(teams["played"].sum() > 0 and teams["xg_for"].mean() > 0 and teams["xg_against"].mean() > 0)


# --- Fixtures -----------------------------------------------------------------------------
def fixture_runs(fixtures, teams, first_event, horizon=HORIZON):
    """One row per team per upcoming fixture in gameweeks first_event .. first_event+horizon-1.
    Doubles give two rows in one gameweek; a blank gives none."""
    columns = ["team", "event", "opponent", "home", "attack_mult", "goals_against", "shots_mult", "opp_strength",
               "kickoff_time", "difficulty", "att_difficulty", "def_difficulty"]
    if first_event is None:
        return pd.DataFrame(columns=columns)
    fx = pd.DataFrame(fixtures)
    fx = fx[(~fx["finished"]) & fx["event"].between(first_event, first_event + horizon - 1)]
    t = teams.set_index("id")
    avg_for, avg_against = t["xg_for"].mean(), t["xg_against"].mean()

    rows = []
    for _, f in fx.iterrows():
        for team, opp, home in ((f["team_h"], f["team_a"], True), (f["team_a"], f["team_h"], False)):
            venue = HOME_ADVANTAGE if home else 1 / HOME_ADVANTAGE
            attack_mult = t.at[opp, "xg_against"] / avg_against * venue
            goals_against = t.at[team, "xg_against"] * (t.at[opp, "xg_for"] / avg_for) / venue
            # Opponent strength at this venue: how much they create plus how little they allow
            opp_strength = (t.at[opp, "xg_for"] / avg_for) * venue ** -1 + (avg_against / t.at[opp, "xg_against"]) / venue
            # How much more than usual the opponent will shoot: scales a keeper's expected saves
            shots_mult = (t.at[opp, "xg_for"] / avg_for) / venue
            rows.append({"team": team, "event": int(f["event"]), "opponent": opp, "home": home,
                         "attack_mult": attack_mult, "goals_against": goals_against, "shots_mult": shots_mult,
                         "opp_strength": opp_strength, "kickoff_time": f["kickoff_time"]})
    runs = pd.DataFrame(rows)
    if runs.empty:
        return pd.DataFrame(columns=columns)
    runs["difficulty"] = runs["opp_strength"].map(difficulty)
    runs["att_difficulty"] = runs["attack_mult"].map(attack_difficulty)
    runs["def_difficulty"] = runs["shots_mult"].map(defence_difficulty)
    return runs.sort_values(["team", "event", "kickoff_time"]).reset_index(drop=True)


# Opponent strength is 2.0 for a league-average side on neutral ground (1.0 attack + 1.0 defence).
# Fixed cut-offs, so a 4 means the same thing every week: 1 = opponent about 20% or more below
# average, 3 = within about 7% of average, 5 = about 20% or more above.
DIFFICULTY_CUTS = (1.60, 1.86, 2.14, 2.40)


def difficulty(opp_strength):
    if opp_strength != opp_strength:  # NaN: no data to judge by, so call it average
        return 3
    return 1 + sum(opp_strength > cut for cut in DIFFICULTY_CUTS)


# Each half of the overall rating on its own, for one side of the pitch. Both are 1.0 for an average
# opponent on neutral ground; the cut-offs mirror DIFFICULTY_CUTS (about 7% and 20% either side).
SIDE_CUTS = (0.80, 0.93, 1.07, 1.20)


def attack_difficulty(attack_mult):
    """For attackers: how leaky the opponent's defence is at that venue (attack_mult; above 1 means more
    chances than usual). 1 = a defence that concedes 20%+ more than average, 5 = 20%+ less."""
    if attack_mult != attack_mult:
        return 3
    return 1 + sum(attack_mult < cut for cut in reversed(SIDE_CUTS))


def defence_difficulty(shots_mult):
    """For defenders and keepers: how dangerous the opponent's attack is at that venue (shots_mult).
    1 = an attack 20%+ below average, 5 = 20%+ above."""
    if shots_mult != shots_mult:
        return 3
    return 1 + sum(shots_mult > cut for cut in SIDE_CUTS)


# --- Players ------------------------------------------------------------------------------
def availability(status, chance):
    """Probability a player is available, from FPL's status and chance-of-playing flags."""
    if chance is not None and not (isinstance(chance, float) and math.isnan(chance)):
        return float(chance) / 100
    return 1.0 if status == "a" else 0.0


def player_table(static, teams):
    p = pd.DataFrame(static["elements"]).copy()
    p["position"] = p["element_type"].map(POSITIONS)
    p["price"] = p["now_cost"] / 10
    for col in ["minutes", "starts", "expected_goals", "expected_assists", "expected_goal_involvements",
                "defensive_contribution", "saves", "bonus", "form", "selected_by_percent",
                "total_points", "points_per_game", "cost_change_event", "cost_change_start",
                "transfers_in_event", "transfers_out_event", "price_change_percent"]:
        p[col] = num(p[col]) if col in p else 0.0

    t = teams.set_index("id")
    p["team_code"] = p["team"].map(t["code"])
    p["team_name"] = p["team"].map(t["name"])
    p["team_short"] = p["team"].map(t["short_name"])
    team_games = p["team"].map(t["played"]).clip(lower=1)

    # Per-90 rates, pulled towards the position average by PLAYER_PRIOR_90S of average play. The
    # average comes from regulars (half their team's minutes or more), so it works from gameweek 1.
    nineties = p["minutes"] / 90
    regulars = p["minutes"] >= 0.5 * team_games * 90
    if not regulars.any():
        regulars = p["minutes"] > 0
    for stat in ["expected_goals", "expected_assists", "defensive_contribution", "saves", "bonus"]:
        raw = np.where(nineties > 0, p[stat] / nineties.replace(0, np.nan), 0.0)
        p[f"{stat}_raw90"] = raw
        pos_mean = p[regulars].groupby("position")[stat].sum() / (p[regulars].groupby("position")["minutes"].sum() / 90)
        prior = p["position"].map(pos_mean).fillna(0)
        p[f"{stat}_90"] = (nineties * p[f"{stat}_raw90"] + PLAYER_PRIOR_90S * prior) / (nineties + PLAYER_PRIOR_90S)

    p["xg_90"], p["xa_90"] = p["expected_goals_90"], p["expected_assists_90"]
    p["bonus_base_90"], p["bonus_attack_90"] = bonus_rates(p, regulars)
    p["xgi_90_raw"] = p["expected_goals_raw90"] + p["expected_assists_raw90"]

    # Minutes: share of team matches started, minutes per start, and FPL's availability flag
    p["available"] = [availability(s, c) for s, c in zip(p["status"], p["chance_of_playing_next_round"])]
    p["start_share"] = (p["starts"] / team_games).clip(upper=1)
    p["mins_per_start"] = np.where(p["starts"] > 0, (p["minutes"] / p["starts"].replace(0, np.nan)).clip(upper=90), 0)
    p["exp_minutes"] = p["available"] * (p["minutes"] / team_games).clip(upper=90)
    p["p_60"] = p["available"] * p["start_share"] * (p["mins_per_start"] / 75).clip(upper=1)
    # Chance of getting on at all: starts, plus sub appearances estimated from minutes beyond what the
    # starts account for (about 80 a start, about 25 a sub appearance). A backup keeper gets almost none.
    sub_share = ((p["minutes"] - p["starts"] * 80).clip(lower=0) / 25 / team_games).clip(upper=0.5)
    p["p_play"] = p["available"] * (p["start_share"] + sub_share).clip(upper=1)
    p["set_pieces"] = [set_piece_label(r) for r in p.to_dict("records")]
    return p


def bonus_rates(p, regulars):
    """Expected bonus per 90 from a player's chances rather than the bonus they have won. Bonus already won
    carries the same finishing luck that xG removes from goals, so it is predicted instead: for each
    position, a straight-line fit across this season's regulars of bonus per 90 on expected attacking
    points per 90 (xG and xA at FPL's points) and on defensive actions per 90; keepers on saves alone.
    Slopes can't be negative (more chances never means less bonus): a variable whose slope comes out
    negative is dropped and the line refitted. The intercept is left as fitted, so the fit stays centred on
    the position's real average; the per-fixture total is floored at zero instead (see fixture_points).
    Returns (base, attack) per 90: the attack part is later scaled by each fixture's attack multiplier.
    Falls back to the position's average bonus when there are fewer than 5 regulars to fit."""
    attack_raw = p["expected_goals_raw90"] * p["position"].map(GOAL_POINTS) + p["expected_assists_raw90"] * ASSIST_POINTS
    attack = p["xg_90"] * p["position"].map(GOAL_POINTS) + p["xa_90"] * ASSIST_POINTS
    gk = p["position"] == "GKP"
    other_raw = np.where(gk, p["saves_raw90"], p["defensive_contribution_raw90"])
    other = np.where(gk, p["saves_90"], p["defensive_contribution_90"])
    base, att = pd.Series(0.0, index=p.index), pd.Series(0.0, index=p.index)
    for pos in POSITIONS.values():
        fit_rows = regulars & (p["position"] == pos) & (p["minutes"] > 0)
        rows = p["position"] == pos
        y = p.loc[fit_rows, "bonus_raw90"].to_numpy(dtype=float)
        if len(y) < 5:
            base[rows] = float(y.mean()) if len(y) else 0.0
            continue
        x = {"attack": attack_raw[fit_rows].to_numpy(dtype=float), "other": other_raw[fit_rows.to_numpy()]}
        used = ["other"] if pos == "GKP" else ["attack", "other"]
        slopes = {}
        while used:                                      # non-negative least squares, for two variables
            design = np.column_stack([np.ones_like(y)] + [x[k] for k in used])
            fit = dict(zip(used, np.linalg.lstsq(design, y, rcond=None)[0][1:]))
            negative = [k for k in used if fit[k] < 0]
            if not negative:
                slopes = fit
                break
            used.remove(min(negative, key=fit.get))
        b1, b2 = slopes.get("attack", 0.0), slopes.get("other", 0.0)
        a = y.mean() - b1 * x["attack"].mean() - b2 * x["other"].mean()
        base[rows] = a + b2 * other[rows.to_numpy()]
        att[rows] = b1 * attack[rows]
    return base, att


def set_piece_label(r):
    duties = []
    if r.get("penalties_order") == 1:
        duties.append("Pens")
    if r.get("direct_freekicks_order") == 1:
        duties.append("FKs")
    if r.get("corners_and_indirect_freekicks_order") == 1:
        duties.append("Corners")
    return " · ".join(duties)


# --- Expected points ----------------------------------------------------------------------
def poisson_at_least(mean, k):
    """P(X >= k) for X ~ Poisson(mean)."""
    if mean <= 0:
        return 0.0
    term, cdf = math.exp(-mean), 0.0
    for i in range(k):
        cdf += term
        term *= mean / (i + 1)
    return max(0.0, 1 - cdf)


def expected_floor(mean, per):
    """E[floor(X / per)] for X ~ Poisson(mean): FPL scores some stats per block, such as 1 point per
    3 saves or −1 per 2 goals conceded, so a 0.33 points per save would overstate them."""
    if mean <= 0:
        return 0.0
    total, term = 0.0, math.exp(-mean)
    for k in range(0, int(mean * 4 + 25)):
        if k:
            term *= mean / k
        total += (k // per) * term
    return total


def expected_conceded_deduction(goals_against):
    """E[floor(X / 2)] for X ~ Poisson(goals_against): FPL takes 1 point per 2 goals conceded."""
    return expected_floor(goals_against, 2)


def fixture_points(player, fixture):
    """Expected FPL points for one player in one fixture. Returns a dict of the parts."""
    pos = player["position"]
    share = player["exp_minutes"] / 90
    attack = fixture["attack_mult"]
    ga = fixture["goals_against"]
    p60 = player["p_60"]

    parts = {
        "appearance": player["p_play"] + p60,
        "goals": share * player["xg_90"] * attack * GOAL_POINTS[pos],
        "assists": share * player["xa_90"] * attack * ASSIST_POINTS,
        "clean_sheet": p60 * math.exp(-ga) * CLEAN_SHEET_POINTS[pos],
        # Deductions apply whenever the player is on the pitch, so scale by expected minutes
        "conceded": -share * expected_conceded_deduction(ga) if pos in ("GKP", "DEF") else 0.0,
        "saves": share * expected_floor(player["saves_90"] * fixture["shots_mult"], 3) if pos == "GKP" else 0.0,
        "bonus": share * max(player["bonus_base_90"] + player["bonus_attack_90"] * attack, 0.0),
        "defensive": 0.0,
    }
    threshold = DC_THRESHOLD[pos]
    if threshold and player["mins_per_start"] > 0:
        per_start = player["defensive_contribution_90"] * player["mins_per_start"] / 90
        parts["defensive"] = 2 * player["available"] * player["start_share"] * poisson_at_least(per_start, threshold)
    return parts


def expected_points(players, runs, first_event, horizon=HORIZON):
    """Adds xp_next (next gameweek), xp_5 (next `horizon` gameweeks), the parts of xp_5, and xp_gws:
    expected points per gameweek of the window (doubles summed, blanks 0)."""
    out = players.copy()
    by_team = {team: g.to_dict("records") for team, g in runs.groupby("team")} if not runs.empty else {}
    part_names = ["appearance", "goals", "assists", "clean_sheet", "conceded", "saves", "bonus", "defensive"]
    # After GW38 there is no next gameweek: nothing to project, but the page must still load
    events = [] if first_event is None else [e for e in range(first_event, first_event + horizon) if e <= 38]
    xp_next, xp_5, xp_gws, parts_5 = [], [], [], {k: [] for k in part_names}
    for r in out.to_dict("records"):
        totals = dict.fromkeys(part_names, 0.0)
        per_gw = dict.fromkeys(events, 0.0)
        for f in by_team.get(r["team"], []):
            parts = fixture_points(r, f)
            for k in part_names:
                totals[k] += parts[k]
            if f["event"] in per_gw:
                per_gw[f["event"]] += sum(parts.values())
        xp_next.append(per_gw.get(first_event, 0.0))
        xp_gws.append([round(v, 2) for v in per_gw.values()])
        xp_5.append(sum(totals.values()))
        for k in part_names:
            parts_5[k].append(totals[k])
    out["xp_next"], out["xp_5"], out["xp_gws"] = xp_next, xp_5, xp_gws
    for k in part_names:
        out[f"xp5_{k}"] = parts_5[k]
    return out


def add_value(players):
    """Value score: xp_5 above a straight line of xp_5 on price, fitted separately per position on
    players with enough minutes to judge. Players without enough minutes get no score."""
    out = players.copy()
    out["value"] = np.nan
    out["value_fit"] = np.nan
    eligible = (out["minutes"] >= MIN_MINUTES_FOR_VALUE) & (out["available"] > 0)
    for pos in POSITIONS.values():
        mask = eligible & (out["position"] == pos)
        group = out[mask]
        if len(group) < 5 or group["price"].nunique() < 2:
            continue
        slope, intercept = np.polyfit(group["price"], group["xp_5"], 1)
        out.loc[out["position"] == pos, "value_fit"] = slope * out.loc[out["position"] == pos, "price"] + intercept
        out.loc[mask, "value"] = group["xp_5"] - (slope * group["price"] + intercept)
    return out


def build(static, fixtures, horizon=HORIZON):
    """Everything the page needs: season info, teams, fixture runs and scored players."""
    meta = season_meta(static)
    teams = team_table(static, fixtures)
    first = meta["next_event"]
    runs = fixture_runs(fixtures, teams, first, horizon)
    players = add_value(expected_points(player_table(static, teams), runs, first, horizon))
    return meta, teams, runs, players


# --- The spread of outcomes ------------------------------------------------------------------
def simulate_points(player, fixtures, n=20000, seed=0):
    """n simulated FPL scores for one player over the given fixtures (a gameweek: doubles add up), drawn
    from the same pieces as fixture_points, with the same averages: whether he plays and for 60 minutes,
    goals and assists as Poisson draws, his team's goals conceded as a Poisson draw (clean sheets and
    deductions), saves, defensive contribution points (per start), and bonus. Bonus follows the
    attacking returns (two for a goal, one for an assist, one for a defender's or keeper's clean sheet,
    at most three), thinned or topped up at random so its average matches the model's expected bonus.
    The average of the draws is expected points; the spread is what a captain's ceiling needs."""
    rng = np.random.default_rng(seed)
    pos = player["position"]
    total = np.zeros(n)
    p_play = float(player["p_play"])
    p_60 = min(float(player["p_60"]), p_play)
    share_if_playing = min(player["exp_minutes"] / 90 / p_play, 1.0) if p_play > 0 else 0.0
    for f in fixtures:
        u = rng.random(n)
        plays, full = u < p_play, u < p_60
        attack, ga = f["attack_mult"], f["goals_against"]
        goals = rng.poisson(max(player["xg_90"] * attack * share_if_playing, 0), n) * plays
        assists = rng.poisson(max(player["xa_90"] * attack * share_if_playing, 0), n) * plays
        conceded = rng.poisson(ga, n)
        clean = full & (conceded == 0)
        pts = plays * 1.0 + full * 1.0 + goals * GOAL_POINTS[pos] + assists * ASSIST_POINTS
        pts += clean * CLEAN_SHEET_POINTS[pos]
        # Deductions and saves count while he is on the pitch, so (like fixture_points) they scale with
        # expected minutes: a draw for "on for this part of the match" given that he plays
        on = plays & (rng.random(n) < share_if_playing)
        if pos in ("GKP", "DEF"):
            pts -= on * (conceded // 2)
        if pos == "GKP":
            pts += on * (rng.poisson(max(player["saves_90"] * f["shots_mult"], 0), n) // 3)
        threshold = DC_THRESHOLD[pos]
        if threshold and player["mins_per_start"] > 0 and p_play > 0:
            per_start = player["defensive_contribution_90"] * player["mins_per_start"] / 90
            starts = plays & (rng.random(n) < min(player["available"] * player["start_share"] / p_play, 1.0))
            pts += 2 * (starts & (rng.random(n) < poisson_at_least(per_start, threshold)))
        # Bonus: tied to returns, then scaled to the model's expected bonus for this fixture
        bonus = np.minimum(2 * goals + assists + (clean if pos in ("GKP", "DEF") else 0), 3).astype(float)
        want = player["exp_minutes"] / 90 * max(player["bonus_base_90"] + player["bonus_attack_90"] * attack, 0.0)
        have = bonus.mean()
        if have > want:
            bonus *= rng.random(n) < (want / have)
        elif want > have and p_play > 0:
            bonus += plays * (rng.random(n) < min((want - have) / p_play, 1.0))
        total += pts + bonus
    return total


def haul_chance(player, fixtures, at_least=10, n=20000, seed=0):
    """Chance of at least `at_least` points (a haul: 20+ as captain)."""
    if not fixtures:
        return 0.0
    return float((simulate_points(player, fixtures, n, seed) >= at_least).mean())
