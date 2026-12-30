"""Checks for the replay: nothing from a gameweek leaks into its own projection, and team scoring
follows FPL's rules (no network)."""
import copy

import pandas as pd
import pytest

from fpl import backtest, model

STAT_KEYS = {"expected_goals": "expected_goals", "expected_assists": "expected_assists",
             "expected_goals_conceded": "expected_goals_conceded", "defensive_contribution": "defensive_contribution",
             "saves": "saves", "bonus": "bonus", "minutes": "minutes", "starts": "starts"}


def lives_from(static, gameweeks=range(1, 11)):
    """Spread each player's season totals evenly over the finished gameweeks, two points a match."""
    n = len(gameweeks)
    lives = {}
    for gw in gameweeks:
        elements = []
        for e in static["elements"]:
            stats = {k: float(e[v]) / n for k, v in STAT_KEYS.items()}
            stats["total_points"] = 2.0 if e["minutes"] else 0.0
            elements.append({"id": e["id"], "stats": {k: str(v) for k, v in stats.items()}})
        lives[gw] = {"elements": elements}
    return lives


def test_adding_up_gameweeks_gives_the_season_totals(league):
    static, fixtures = league
    live = backtest.live_frame(lives_from(static))
    before_11 = backtest.static_as_of(static, live, fixtures, 11)
    for original, rebuilt in zip(static["elements"], before_11["elements"]):
        assert rebuilt["minutes"] == pytest.approx(original["minutes"])
        assert rebuilt["expected_goals"] == pytest.approx(float(original["expected_goals"]))
    assert model.season_meta(before_11)["next_event"] == 11


def test_a_gameweek_never_sees_its_own_results(league):
    static, fixtures = league
    lives = lives_from(static)
    live = backtest.live_frame(lives)
    before = backtest.project_gameweek(static, fixtures, live, 6).set_index("id")["xp_next"]
    changed = copy.deepcopy(lives)
    for gw in (6, 7, 8, 9, 10):  # a striker scores a hatful from GW6 on
        for e in changed[gw]["elements"]:
            if e["id"] == 8:
                e["stats"].update(expected_goals="5.0", minutes="90", total_points="25")
    after = backtest.project_gameweek(static, fixtures, backtest.live_frame(changed), 6).set_index("id")["xp_next"]
    assert after.equals(before)
    # ...while the projection for GW7 does see what happened in GW6
    later = backtest.project_gameweek(static, fixtures, backtest.live_frame(changed), 7).set_index("id")["xp_next"]
    assert later[8] > backtest.project_gameweek(static, fixtures, live, 7).set_index("id")["xp_next"][8]


def test_missing_the_last_gameweek_counts_as_doubtful(league):
    static, fixtures = league
    lives = lives_from(static)
    for e in lives[5]["elements"]:
        if e["id"] == 8:
            e["stats"]["minutes"] = "0"
    players = backtest.project_gameweek(static, fixtures, backtest.live_frame(lives), 6).set_index("id")
    assert players.at[8, "available"] == 0.5 and players.at[7, "available"] == 1.0


def test_replay_starts_at_gw2_and_scores_against_what_happened(league):
    static, fixtures = league
    rep = backtest.replay(static, fixtures, lives_from(static))
    assert sorted(rep["gw"].unique()) == list(range(2, 11))   # GW1 has nothing to project from
    assert (rep.loc[rep["played_before"], "actual"] == 2).all()
    card = backtest.scorecard(rep, static)
    assert len(card) == 9 and {"model_corr", "baseline_corr", "captain"} <= set(card.columns)
    cal = backtest.calibration(rep)
    assert cal["players"].sum() == rep["played_before"].sum()


def test_five_week_gaps_judge_the_projection_made_before_the_first_week(league):
    static, fixtures = league
    lives = lives_from(static)
    before = backtest.replay(static, fixtures, lives)
    for e in lives[7]["elements"]:   # what happens in GW7 can't change the five-week projection made before GW6
        e["stats"].update(expected_goals="5.0", minutes="90")
    after = backtest.replay(static, fixtures, lives)
    assert after.loc[after["gw"] <= 7, "xp_5"].equals(before.loc[before["gw"] <= 7, "xp_5"])
    # Early five-week projections in the right order, later weekly ones misleading: the early ones are judged
    n = 40
    rep = pd.concat([pd.DataFrame({"id": range(n), "gw": gw, "played_before": True, "xp_next": range(n, 0, -1),
                                   "xp_5": [0.5 * i for i in range(n)], "actual": [float(i) for i in range(n)]})
                     for gw in range(2, 9)])
    assert backtest.tie_gaps(rep)["window"] == 0


def squad_rows():
    # (id, position, slot, captain, vice): 1-11 start in a 4-4-2, 12-15 the bench
    positions = ["GKP"] + ["DEF"] * 4 + ["MID"] * 4 + ["FWD"] * 2 + ["GKP", "DEF", "MID", "FWD"]
    return [(i, positions[i - 1], i, i == 10, i == 9) for i in range(1, 16)]


def test_week_points_follow_fpl_rules():
    minutes = {i: 90 for i in range(1, 16)}
    points = {i: 2 for i in range(1, 16)}
    points[10], points[9], points[13] = 10, 6, 7
    # nine starters on 2, the vice (9) on 6, the captain (10) on 10 and doubled
    assert backtest.week_points(squad_rows(), minutes, points, None) == 9 * 2 + 6 + 10 * 2
    assert backtest.week_points(squad_rows(), minutes, points, "3xc") == 9 * 2 + 6 + 10 * 3
    # the captain (a forward) doesn't play: the first bench outfielder (13, on 7) comes on and the vice doubles
    minutes[10], points[10] = 0, 0
    assert backtest.week_points(squad_rows(), minutes, points, None) == 9 * 2 + 7 + 6 * 2
    # Bench Boost: all 15 count, and the vice still doubles
    assert backtest.week_points(squad_rows(), minutes, points, "bboost") == sum(points.values()) + 6


def test_model_lineup_uses_its_projections():
    positions = {r[0]: r[1] for r in squad_rows()}
    xp = {i: 1.0 for i in positions}
    xp[13] = 9.0                                                   # a benched midfielder it rates highly
    lineup = backtest.model_lineup(list(positions), positions, xp)
    starters = [r for r in lineup if r[2] <= 11]
    assert any(r[0] == 13 for r in starters)
    assert next(r for r in lineup if r[3])[0] == 13               # and captains
