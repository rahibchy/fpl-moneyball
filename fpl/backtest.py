"""The model's track record: what it would have projected before every gameweek since GW1, against
what happened.

FPL publishes every player's stats for each finished gameweek (event/{gw}/live). Adding up gameweeks
1 to k-1 gives each player's season totals exactly as they stood before gameweek k, so the unchanged
model can be run as it would have been at that deadline and its projections compared with the points
actually scored. Nothing from gameweek k or later reaches the projection for k (the tests check this).

Two things can't be replayed from public data, and both are stated on the page:
- Past injury flags aren't published. A player who missed the previous gameweek while his team played
  is treated as doubtful (50%); everyone else as fit.
- Players who changed club count for their current club, and fixtures moved after the fact sit in
  their new gameweek.

GW1 has no projection: before the first match there is nothing to project from.
"""
import numpy as np
import pandas as pd

from fpl import model, squad

STATS = ["minutes", "starts", "expected_goals", "expected_assists", "expected_goal_involvements",
         "expected_goals_conceded", "defensive_contribution", "saves", "bonus", "total_points",
         "goals_scored", "assists", "clean_sheets", "goals_conceded"]
DOUBTFUL = 50   # chance of playing given to a player who missed the previous gameweek while his team played
CALIBRATION_BINS = [0, 1, 2, 3, 4, 5, 6, 8, np.inf]


# --- Gameweek data ---------------------------------------------------------------------------
def live_frame(lives):
    """{gameweek: event/{gw}/live JSON} -> one row per player per gameweek, stats as numbers."""
    rows = []
    for gw, live in lives.items():
        for e in live.get("elements", []):
            stats = e.get("stats", {})
            rows.append({"id": e["id"], "gw": int(gw), **{k: float(stats.get(k) or 0) for k in STATS}})
    return pd.DataFrame(rows, columns=["id", "gw"] + STATS)


def finished_events(static):
    return [e["id"] for e in static["events"] if e.get("finished")]


def teams_playing(fixtures, gw):
    """{team id: matches in gameweek gw}."""
    counts = {}
    for f in fixtures:
        if f.get("event") == gw:
            for t in (f["team_h"], f["team_a"]):
                counts[t] = counts.get(t, 0) + 1
    return counts


# --- The game as it stood before gameweek k ------------------------------------------------------
def static_as_of(static, live, fixtures, k):
    """bootstrap-static as it stood before gameweek k: season totals from gameweeks before k, gameweek k
    as the next one, and fitness from the previous gameweek (see the module note)."""
    before = live[live["gw"] < k]
    totals = before.groupby("id")[STATS].sum()
    prev = live[live["gw"] == k - 1].set_index("id")["minutes"]
    played_prev = teams_playing(fixtures, k - 1)
    elements = []
    for e in static["elements"]:
        e = dict(e)
        t = totals.loc[e["id"]] if e["id"] in totals.index else None
        for stat in STATS:
            e[stat] = float(t[stat]) if t is not None else 0.0
        e["status"], e["chance_of_playing_next_round"] = "a", None
        missed = (t is not None and t["minutes"] > 0 and prev.get(e["id"], 0) == 0
                  and played_prev.get(e["team"], 0) > 0)
        if missed:
            e["status"], e["chance_of_playing_next_round"] = "d", DOUBTFUL
        elements.append(e)
    events = [dict(ev, is_current=ev["id"] == k - 1, is_previous=ev["id"] == k - 2, is_next=ev["id"] == k,
                   finished=ev["id"] < k) for ev in static["events"]]
    return {**static, "elements": elements, "events": events}


def fixtures_as_of(fixtures, k):
    """Every fixture before gameweek k played, nothing from k on (both flags: team_table counts either)."""
    out = []
    for f in fixtures:
        done = f.get("event") is not None and f["event"] < k
        out.append(dict(f, finished=done, started=done))
    return out


def project_gameweek(static, fixtures, live, k):
    """The model's projection for gameweek k, made with only what was known before k's deadline.
    Returns players with xp_next, xp_5 (and the model's other columns), or None if nothing had been played."""
    s, fx = static_as_of(static, live, fixtures, k), fixtures_as_of(fixtures, k)
    teams = model.team_table(s, fx)
    if not model.season_started(teams):
        return None
    _, _, _, players = model.build(s, fx)
    return players


# --- Replay -------------------------------------------------------------------------------
def replay(static, fixtures, lives):
    """One row per player per finished gameweek from GW2: the model's projection (xp), a simple
    baseline (points per appearance so far, times fitness, times matches that gameweek), and the
    points actually scored. GW1 has no projection."""
    live = live_frame(lives)
    frames = []
    for k in sorted(lives):
        if k < 2 or k not in finished_events(static):
            continue
        players = project_gameweek(static, fixtures, live, k)
        if players is None:
            continue
        before = live[live["gw"] < k]
        apps = before[before["minutes"] > 0].groupby("id").size()
        pts = before.groupby("id")["total_points"].sum()
        matches = teams_playing(fixtures, k)
        actual = live[live["gw"] == k].set_index("id")
        p = players[["id", "web_name", "position", "team", "xp_next", "xp_5", "available"]].copy()
        p["gw"] = k
        p["matches"] = p["team"].map(matches).fillna(0)
        ppg = (p["id"].map(pts).fillna(0) / p["id"].map(apps).replace(0, np.nan)).fillna(0)
        p["baseline"] = ppg * p["available"] * p["matches"]
        p["played_before"] = p["id"].map(apps).fillna(0) > 0
        p["actual"] = p["id"].map(actual["total_points"]).fillna(0)
        p["minutes"] = p["id"].map(actual["minutes"]).fillna(0)
        frames.append(p)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def rank_corr(a, b):
    """Spearman rank correlation, without scipy."""
    return float(pd.Series(a).rank().corr(pd.Series(b).rank()))


def scorecard(rep, static):
    """Per gameweek: rank correlation of the model and of the baseline with actual points (players who
    had played before), mean absolute error, and the model's captain (its top projection) against the
    player most managers captained."""
    by_id = {e["id"]: e for e in static["events"]}
    rows = []
    for k, g in rep.groupby("gw"):
        judged = g[g["played_before"]]
        pick = g.loc[g["xp_next"].idxmax()]
        crowd = by_id.get(k, {}).get("most_captained")
        crowd_row = g[g["id"] == crowd]
        rows.append({
            "gw": int(k),
            "model_corr": rank_corr(judged["xp_next"], judged["actual"]),
            "baseline_corr": rank_corr(judged["baseline"], judged["actual"]),
            "model_mae": float((judged["xp_next"] - judged["actual"]).abs().mean()),
            "baseline_mae": float((judged["baseline"] - judged["actual"]).abs().mean()),
            "captain": pick["web_name"], "captain_xp": float(pick["xp_next"]), "captain_pts": float(pick["actual"]),
            "crowd": crowd_row["web_name"].iloc[0] if len(crowd_row) else None,
            "crowd_pts": float(crowd_row["actual"].iloc[0]) if len(crowd_row) else np.nan,
        })
    return pd.DataFrame(rows)


def calibration(rep):
    """Projected points in bins against the average actually scored, for players who had played before."""
    judged = rep[rep["played_before"]].copy()
    judged["bin"] = pd.cut(judged["xp_next"], CALIBRATION_BINS, right=False)
    out = judged.groupby("bin", observed=True).agg(projected=("xp_next", "mean"), actual=("actual", "mean"),
                                                    players=("actual", "size")).reset_index()
    out["label"] = [f"{b.left:.0f}–{b.right:.0f}" if np.isfinite(b.right) else f"{b.left:.0f}+" for b in out["bin"]]
    return out.drop(columns="bin")


def typical_error(rep, top=60):
    """Mean absolute error of the projection for the players who matter (each gameweek's top
    projections), in points per gameweek."""
    top_rows = rep[rep["played_before"]].sort_values("xp_next", ascending=False).groupby("gw").head(top)
    return float((top_rows["xp_next"] - top_rows["actual"]).abs().mean()) if len(top_rows) else np.nan


# --- Your team, week by week ----------------------------------------------------------------
CAPTAIN_MULTIPLIER = {"3xc": 3}


def week_points(squad_rows, minutes, points, chip):
    """Points for a 15 played FPL's way. squad_rows: [(id, position, slot, is_captain, is_vice)], slots
    1-11 starting. A starter with no minutes is auto-subbed (squad.current_lineup); the vice takes the
    armband if the captain didn't play. Bench Boost counts all 15; Triple Captain triples the captain."""
    df = pd.DataFrame(squad_rows, columns=["id", "position", "slot", "is_captain", "is_vice_captain"])
    df["available"] = [1 if minutes.get(i, 0) > 0 else 0 for i in df["id"]]
    xi, captain = squad.current_lineup(df)
    counted = list(df["id"]) if chip == "bboost" else xi
    total = sum(points.get(i, 0) for i in counted)
    if captain is not None:
        total += points.get(captain, 0) * (CAPTAIN_MULTIPLIER.get(chip, 2) - 1)
    return float(total)


def model_lineup(squad_ids, positions, xp):
    """The model's XI, bench order and captain/vice for a squad, from its projections:
    [(id, position, slot, is_captain, is_vice)]."""
    df = pd.DataFrame({"id": squad_ids, "position": [positions.get(i) for i in squad_ids],
                       "xp": [xp.get(i, 0.0) for i in squad_ids]})
    xi, bench = squad.best_xi(df, score="xp")
    cap, vice = squad.captain_pick(df, xi, score="xp")
    order = list(xi) + list(bench)
    return [(i, positions.get(i), n + 1, i == cap, i == vice) for n, i in enumerate(order)]


def team_history(picks_by_gw, history, rep, live, positions):
    """One row per gameweek the team played: its points as FPL scored them (before hits), the points
    the same squad would have scored with the model's line-up and captain (same chip), and its overall
    rank. Gameweeks with no projection (GW1) have the model's points empty.
    picks_by_gw: {gw: entry/{id}/event/{gw}/picks JSON}; live: live_frame(); positions: {player id: position}."""
    chips = {c["event"]: c["name"] for c in history.get("chips", [])}
    official = {h["event"]: h for h in history.get("current", [])}
    rows = []
    for gw in sorted(picks_by_gw):
        picks = picks_by_gw[gw]
        if not picks or gw not in official:
            continue
        week = live[live["gw"] == gw].set_index("id")
        minutes, points = week["minutes"].to_dict(), week["total_points"].to_dict()
        chip = chips.get(gw)
        mine = [(p["element"], positions.get(p["element"]), p["position"], p["is_captain"], p["is_vice_captain"])
                for p in picks["picks"]]
        yours = week_points(mine, minutes, points, chip)
        xp = rep[rep["gw"] == gw].set_index("id")["xp_next"].to_dict() if len(rep) else {}
        model_pts = (week_points(model_lineup([m[0] for m in mine], positions, xp), minutes, points, chip)
                     if xp else np.nan)
        h = official[gw]
        rows.append({"gw": gw, "points": float(h["points"]), "yours_rescored": yours, "model": model_pts,
                     "overall_rank": h.get("overall_rank"), "chip": chip})
    return pd.DataFrame(rows)


# --- How close is too close to call ------------------------------------------------------------
# Measured on the replay of 2026/27, GW2-16: among each week's 60 highest projections, pairs closer than
# these gaps finished in the projected order only about half the time (55% within 1 point for one
# gameweek, 53% within 6 points over five). Used until the replay has been run on this server (tie_gaps).
TIE_DEFAULTS = {"week": 1.0, "window": 6.0, "week_acc": 0.55, "window_acc": 0.53, "source": "GW2–16 of 2026/27"}
WEEK_BINS = (0, 0.25, 0.5, 1, 1.5, 2, 3, 5, 100)
WINDOW_BINS = (0, 0.5, 1, 2, 3, 4, 6, 8, 12, 100)


def _pairs(df, top=60):
    """Every pair among each gameweek's top projections: the projected gap, and whether the actual
    points came out in the projected order (pairs that scored the same are left out)."""
    out = []
    for _, g in df.groupby("gw"):
        g = g.nlargest(top, "xp_next")
        x, a = g["xp_next"].to_numpy(), g["actual"].to_numpy()
        i, j = np.triu_indices(len(g), 1)
        keep = a[i] != a[j]
        out.append(pd.DataFrame({"gap": np.abs(x[i] - x[j])[keep],
                                 "right": (np.sign(x[i] - x[j]) == np.sign(a[i] - a[j]))[keep]}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["gap", "right"])


def _threshold(pairs, bins, enough=100, sure=0.6):
    """The smallest gap from which every band (with enough pairs) puts at least `sure` of pairs in the
    right order, and how often pairs closer than that came out right."""
    pairs = pairs.assign(band=pd.cut(pairs["gap"], bins))
    acc = pairs.groupby("band", observed=True)["right"].agg(["mean", "size"])
    acc = acc[acc["size"] >= enough]
    gap = float(bins[-2])
    for band in reversed(acc.index):
        if acc.at[band, "mean"] < sure:
            break
        gap = float(band.left)
    below = pairs.loc[pairs["gap"] < gap, "right"]
    return gap, float(below.mean()) if len(below) else float("nan")


def tie_gaps(rep, horizon=model.HORIZON):
    """How far apart two projections must be before the model's order is worth trusting, measured on the
    replay: for one gameweek, and for `horizon`-gameweek windows. A window is judged on the projection made
    before its first deadline, as the app shows it, not on later weekly ones that had seen some of the results."""
    judged = rep[rep["played_before"]]
    if judged["gw"].nunique() < 3:
        return dict(TIE_DEFAULTS)
    week, week_acc = _threshold(_pairs(judged), WEEK_BINS)
    gws = sorted(judged["gw"].unique())
    windows = []
    for k in gws:
        span = [g for g in gws if k <= g < k + horizon]
        if len(span) == horizon:
            scored = rep[rep["gw"].isin(span)].groupby("id")["actual"].sum()
            w = judged[judged["gw"] == k]
            windows.append(pd.DataFrame({"gw": k, "xp_next": w["xp_5"], "actual": w["id"].map(scored)}))
    if not windows:
        return {**TIE_DEFAULTS, "week": week, "week_acc": week_acc, "source": f"GW{gws[0]}–{gws[-1]}"}
    window, window_acc = _threshold(_pairs(pd.concat(windows)), WINDOW_BINS)
    return {"week": week, "window": window, "week_acc": week_acc, "window_acc": window_acc,
            "source": f"GW{gws[0]}–{gws[-1]}"}
