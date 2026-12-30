"""Checks for the expected-points model, on small hand-made data (no network)."""
import copy
import math

import pytest

from conftest import element
from fpl import model


def test_season_meta(league):
    meta = model.season_meta(league[0])
    assert meta["season"] == "2026/27"
    assert meta["next_event"] == 11
    assert meta["current_event"] == 10


def test_team_strength_ranks_the_strong_team_first(league):
    teams = model.team_table(*league).set_index("id")
    assert teams.loc[1, "xg_for"] > teams.loc[2, "xg_for"]
    assert teams.loc[1, "xg_against"] < teams.loc[2, "xg_against"]
    assert (teams["played"] == 10).all()


def test_doubles_and_blanks(league):
    static, fixtures = league
    teams = model.team_table(static, fixtures)
    runs = model.fixture_runs(fixtures, teams, first_event=11, horizon=2)
    assert len(runs[(runs.team == 2) & (runs.event == 12)]) == 2
    assert runs[(runs.team == 4) & (runs.event == 12)].empty
    assert runs["difficulty"].between(1, 5).all()


def test_home_advantage(league):
    static, fixtures = league
    teams = model.team_table(static, fixtures)
    runs = model.fixture_runs(fixtures, teams, first_event=11, horizon=2)
    home = runs[(runs.team == 1) & (runs.event == 11)].iloc[0]
    away = runs[(runs.team == 1) & (runs.event == 12)].iloc[0]
    assert home["home"] and not away["home"]
    assert home["attack_mult"] > away["attack_mult"]  # same opponent, so only the venue differs


def test_poisson_helpers():
    assert model.poisson_at_least(0, 3) == 0
    assert model.poisson_at_least(2.0, 0) == pytest.approx(1.0)
    assert model.poisson_at_least(2.0, 1) == pytest.approx(1 - math.exp(-2))
    # E[floor(X/2)] for small means is about zero, and grows with the mean
    assert model.expected_conceded_deduction(0.01) < 0.001
    assert model.expected_conceded_deduction(2.0) > model.expected_conceded_deduction(1.0)


def test_availability_flags():
    assert model.availability("a", None) == 1.0
    assert model.availability("d", 75) == 0.75
    assert model.availability("i", 0) == 0.0
    assert model.availability("u", float("nan")) == 0.0


def test_injured_player_scores_nothing(league):
    static, fixtures = league
    static["elements"][-1]["status"], static["elements"][-1]["chance_of_playing_next_round"] = "i", 0
    _, _, _, players = model.build(static, fixtures)
    injured = players[players["id"] == static["elements"][-1]["id"]].iloc[0]
    assert injured["xp_5"] == pytest.approx(0)
    assert math.isnan(injured["value"])


def test_double_gameweek_beats_blank(league):
    _, _, _, players = model.build(*league, horizon=2)
    fwd = players[players["position"] == "FWD"].set_index("team")
    assert fwd.loc[2, "xp_5"] > fwd.loc[4, "xp_5"]  # team 2 plays three times, team 4 once


def test_per_gameweek_points_add_up(league):
    meta, _, _, players = model.build(*league, horizon=2)
    for r in players.itertuples():
        assert len(r.xp_gws) == 2
        assert sum(r.xp_gws) == pytest.approx(r.xp_5, abs=0.02)
        assert r.xp_gws[0] == pytest.approx(r.xp_next, abs=0.01)
    fwd = players[players["position"] == "FWD"].set_index("team")
    assert 0.0 in fwd.loc[4, "xp_gws"]   # a blank gameweek is a zero, not a missing entry


def test_finished_season_still_builds(league):
    static, fixtures = league
    for e in static["events"]:
        e["is_next"], e["is_current"], e["finished"] = False, e["id"] == static["events"][-1]["id"], True
    meta, _, runs, players = model.build(static, fixtures)
    assert meta["next_event"] is None
    assert runs.empty and (players["xp_5"] == 0).all()
    assert all(v == [] for v in players["xp_gws"])


def test_started_matches_count_as_played(league):
    """Player totals update live, so a kicked-off match must count even before FPL marks it finished."""
    static, fixtures = league
    fixtures = [dict(f) for f in fixtures]
    for f in fixtures:
        f["started"] = f["finished"]
    fixtures[-4]["started"] = True  # GW11: team 1 v team 2 is under way
    played = model.team_table(static, fixtures).set_index("id")["played"]
    assert played[1] == 11 and played[2] == 11 and played[3] == 10


def test_pre_season_has_no_projections(league):
    assert model.season_started(model.team_table(*league))
    static, fixtures = copy.deepcopy(league)
    for e in static["elements"]:
        for k in ("minutes", "starts", "defensive_contribution", "saves", "bonus"):
            e[k] = 0
        for k in ("expected_goals", "expected_assists", "expected_goals_conceded"):
            e[k] = "0.0"
    fixtures = [dict(f, finished=False) for f in fixtures]
    teams = model.team_table(static, fixtures)
    assert not model.season_started(teams)
    assert model.difficulty(float("nan")) == 3  # never shows "easiest" for want of data


def test_bonus_comes_from_chances_not_bonus_already_won(league):
    """Two midfielders with the same chances get the same expected bonus, however much bonus each has won."""
    static, fixtures = copy.deepcopy(league)
    mids = [e for e in static["elements"] if e["element_type"] == 3]
    fwds = [mids[6], mids[9]]                            # teams 3 and 4, same xG, xA and price
    fwds[0]["bonus"], fwds[1]["bonus"] = 0, 30           # very different bonus
    players = model.player_table(static, model.team_table(static, fixtures)).set_index("id")
    a, b = players.loc[fwds[0]["id"]], players.loc[fwds[1]["id"]]
    assert a["bonus_base_90"] + a["bonus_attack_90"] == pytest.approx(b["bonus_base_90"] + b["bonus_attack_90"])
    assert (players["bonus_attack_90"] >= 0).all()                     # more chances never means less bonus
    # the fit is centred: over the regulars it was fitted on, predicted bonus averages the bonus actually won
    reg = players[players["minutes"] >= 450]
    for pos, g in reg.groupby("position"):
        if len(g) >= 5:
            assert (g["bonus_base_90"] + g["bonus_attack_90"]).mean() == pytest.approx(g["bonus_raw90"].mean(), abs=0.02)


def test_clubs_yet_to_play_do_not_lower_the_average(league):
    """Opening weekend: only clubs 1 and 2 have played. The others start at those two clubs' average."""
    static, fixtures = league
    for e in static["elements"]:
        if e["team"] in (3, 4):
            e.update(minutes=0, starts=0, expected_goals="0", expected_goals_conceded="0")
    for f in fixtures:
        f["finished"] = f["id"] == 1
    teams = model.team_table(static, fixtures).set_index("id")
    assert teams.at[3, "xg_against"] == pytest.approx(teams.loc[[1, 2], "xg_against"].mean())
    assert teams.at[3, "xg_against"] > 1


def test_early_season_prior_is_not_zero(league):
    """With nobody near 900 minutes (gameweek 3, say), rates must still shrink towards a real average."""
    static, fixtures = league
    for e in static["elements"]:
        e["minutes"] = 270
    players = model.player_table(static, model.team_table(static, fixtures))
    fwd = players[players["position"] == "FWD"]
    assert (fwd["xg_90"] > 0.5 * fwd["expected_goals_raw90"]).all()


def test_saves_points_use_whole_blocks_of_three():
    # 3 saves on average is worth less than 1 point: two saves score nothing
    assert model.expected_floor(3.0, 3) < 0.75
    assert model.expected_floor(3.0, 3) == pytest.approx(0.665, abs=0.01)
    assert model.expected_floor(0, 3) == 0


def test_backup_keeper_gets_no_free_appearance_points(league):
    static, fixtures = league
    static["elements"].append(element(999, 1, 1, 40, 20, 0, xgc="0.3", saves=1))
    players = model.player_table(static, model.team_table(static, fixtures)).set_index("id")
    assert players.loc[999, "p_play"] < 0.1


def test_value_is_relative_within_position(league):
    _, _, _, players = model.build(*league)
    scored = players.dropna(subset=["value"])
    for pos, group in scored.groupby("position"):
        if len(group) >= 5:
            assert abs(group["value"].mean()) < 1e-6  # residuals of a least-squares line average zero


def test_attackers_and_defenders_get_their_own_difficulty(league):
    static, fixtures = league
    teams = model.team_table(static, fixtures)
    runs = model.fixture_runs(fixtures, teams, first_event=11, horizon=1)
    # Team 1 is strong at both ends: facing them is hard for attackers and for defenders
    against_1 = runs[runs["opponent"] == 1].iloc[0]
    assert against_1["att_difficulty"] >= 4 and against_1["def_difficulty"] >= 4
    assert set(runs["att_difficulty"]) | set(runs["def_difficulty"]) <= {1, 2, 3, 4, 5}
    assert model.attack_difficulty(1.0) == 3 and model.attack_difficulty(1.3) == 1 and model.attack_difficulty(0.7) == 5
    assert model.defence_difficulty(1.0) == 3 and model.defence_difficulty(0.7) == 1 and model.defence_difficulty(1.3) == 5


def test_simulated_points_average_to_the_projection(league):
    _, _, runs, players = model.build(*league, horizon=1)
    by_team = {t: g.to_dict("records") for t, g in runs.groupby("team")}
    for p in players[players["minutes"] > 0].to_dict("records"):
        games = by_team.get(p["team"], [])
        sims = model.simulate_points(p, games, n=40000, seed=1)
        assert abs(sims.mean() - p["xp_next"]) < 0.15, p["web_name"]
        assert 0 <= model.haul_chance(p, games, n=4000) <= 1


def test_no_game_no_haul_and_a_double_raises_the_ceiling(league):
    _, _, runs, players = model.build(*league, horizon=1)
    p = players.sort_values("xp_next").iloc[-1].to_dict()
    games = runs[runs["team"] == p["team"]].to_dict("records")
    assert model.haul_chance(p, []) == 0
    assert model.haul_chance(p, games * 2, at_least=6) > model.haul_chance(p, games, at_least=6)


def test_simulation_matches_the_projection_for_part_timers():
    """Defenders and keepers who often go off early: deductions, saves and defensive contributions
    must average to fixture_points too, not only for 90-minute regulars."""
    fixture = {"attack_mult": 1.1, "goals_against": 1.6, "shots_mult": 1.2}
    base = {"xg_90": 0.08, "xa_90": 0.1, "saves_90": 0.0, "defensive_contribution_90": 11.0, "mins_per_start": 60,
            "bonus_base_90": 0.1, "bonus_attack_90": 0.2, "available": 1.0, "start_share": 0.8,
            "p_play": 0.85, "p_60": 0.4, "exp_minutes": 52.0}
    for pos, extra in (("DEF", {}), ("GKP", {"saves_90": 3.2, "defensive_contribution_90": 0.0})):
        p = {**base, **extra, "position": pos}
        want = sum(model.fixture_points(p, fixture).values())
        got = model.simulate_points(p, [fixture], n=200000, seed=3).mean()
        assert abs(got - want) < 0.03, (pos, got, want)
