import pandas as pd

from fpl import planner

CHIPS = [{"name": "wildcard", "start_event": 2, "stop_event": 19}, {"name": "wildcard", "start_event": 20, "stop_event": 38},
         {"name": "bboost", "start_event": 1, "stop_event": 19}, {"name": "bboost", "start_event": 20, "stop_event": 38},
         {"name": "3xc", "start_event": 1, "stop_event": 19}, {"name": "3xc", "start_event": 20, "stop_event": 38}]


def test_blanks_doubles_and_unscheduled():
    fixtures = [{"event": 30, "team_h": 1, "team_a": 2}, {"event": 30, "team_h": 1, "team_a": 3},
                {"event": 31, "team_h": 2, "team_a": 3}, {"event": None, "team_h": 1, "team_a": 4}]
    counts = planner.match_counts(fixtures, [1, 2, 3, 4], [30, 31])
    assert counts.loc[1, 30] == 2 and counts.loc[4, 30] == 0
    assert planner.blanks_and_doubles(counts) == [(30, [4], [1]), (31, [1, 4], [])]
    assert planner.unscheduled(fixtures) == 1


def test_chip_windows_first_half_first():
    assert [w[0] for w in planner.chip_windows(CHIPS)][:3] == ["wildcard", "bboost", "3xc"]
    assert planner.chip_windows(CHIPS)[3] == ("wildcard", 20, 38)


def test_chip_status_with_and_without_a_team():
    windows = planner.chip_windows(CHIPS)
    used = [{"name": "bboost", "event": 2}]
    mine = {(s["chip"], s["start"]): s for s in planner.chip_status(windows, used, first=14)}
    assert mine[("bboost", 1)]["state"] == "used" and mine[("bboost", 1)]["played"] == 2
    assert mine[("3xc", 1)]["state"] == "left"
    assert mine[("3xc", 20)]["state"] == "later"
    late = {(s["chip"], s["start"]): s["state"] for s in planner.chip_status(windows, used, first=25)}
    assert late[("3xc", 1)] == "missed" and late[("bboost", 20)] == "left"
    anyone = {(s["chip"], s["start"]): s["state"] for s in planner.chip_status(windows, None, first=25)}
    assert anyone[("3xc", 1)] == "over" and anyone[("bboost", 1)] == "over"


def test_best_captain_and_bench_weeks():
    players = pd.DataFrame([
        {"id": i, "web_name": f"P{i}", "position": pos, "team": i, "minutes": 900, "status": "a", "xp_gws": xp}
        for i, (pos, xp) in enumerate([("GKP", [4, 4]), ("GKP", [1, 3]), ("DEF", [4, 4]), ("DEF", [4, 4]), ("DEF", [4, 4]),
                                       ("DEF", [2, 3]), ("DEF", [1, 1]), ("MID", [5, 9]), ("MID", [5, 5]),
                                       ("MID", [5, 5]), ("MID", [5, 5]), ("MID", [2, 2]), ("FWD", [6, 6]),
                                       ("FWD", [3, 3]), ("FWD", [1, 1])])])
    cap = planner.best_captain_by_week(players, [20, 21])
    assert list(cap["name"]) == ["P12", "P7"] and list(cap["xp"]) == [6, 9]
    bench = planner.bench_by_week(players[["id", "position", "web_name"]], players, [20, 21])
    assert len(bench) == 2 and bench.loc[0, "names"].startswith("P1,")  # the spare keeper sits first
    best = planner.best_week(bench, "bench", 20, 38)
    assert int(best["gw"]) == int(bench.loc[bench["bench"].idxmax(), "gw"])
    assert planner.best_week(bench, "bench", 30, 38) is None
