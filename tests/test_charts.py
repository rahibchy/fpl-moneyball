"""Checks for the chart builders: the right marks, the right colours, and labels only where they matter."""
import numpy as np
import pandas as pd

from fpl import charts


def players(n=40, seed=1):
    rng = np.random.default_rng(seed)
    price = rng.uniform(4.5, 12, n).round(1)
    xp = price * 2 + rng.normal(0, 3, n)
    fit = np.poly1d(np.polyfit(price, xp, 1))(price)
    return pd.DataFrame({
        "id": range(1, n + 1), "web_name": [f"P{i}" for i in range(1, n + 1)], "team_short": "ARS",
        "position": "MID", "price": price, "xp_5": xp, "value": xp - fit, "value_fit": fit,
        "selected_by_percent": rng.uniform(0, 60, n).round(1), "minutes": 900,
        "goals_scored": rng.integers(0, 8, n), "expected_goals": rng.uniform(0, 7, n).round(2),
        "transfers_in_event": rng.integers(0, 300_000, n), "transfers_out_event": rng.integers(0, 300_000, n),
    })


def trace(fig, name):
    return next(t for t in fig.data if t.name == name)


def test_value_map_labels_only_the_best_and_rings_your_squad():
    df = players()
    fig = charts.ring_squad(charts.value_map(df, "GW14–18"), df, (1, 2), "GW14–18")
    best = trace(fig, "Top 5 value")
    assert set(best.customdata) and len(best.x) == 5
    assert best.marker.color == charts.GOOD
    assert sum(bool(t) for t in best.text) <= 5
    assert trace(fig, "What the price predicts").line.color == charts.REFERENCE
    assert len(trace(fig, "Your squad").x) == 2
    assert trace(fig, "Other players").text is None   # context dots are never labelled


def test_placed_labels_never_overlap():
    x, y = [5.0, 5.05, 5.1, 9.0], [20.0, 20.1, 20.2, 10.0]
    texts, spots = charts.place_labels(x, y, ["Alpha", "Bravo", "Charlie", "Delta"], x, y)
    shown = [(t, s) for t, s in zip(texts, spots) if t]
    assert len({s for _, s in shown[:3]}) == len(shown[:3]) or len(shown) < 4  # crowded dots get different spots
    assert "Delta" in texts                                                   # an isolated dot keeps its label


def test_ownership_map_uses_a_log_axis_and_semantic_groups():
    fig = charts.ownership_map(players(), "GW14–18")
    assert fig.layout.xaxis.type == "log"
    assert fig.layout.shapes[0].x0 == 10.0   # a shape on a log axis takes the data value (10%), not log10
    assert [(a.text, a.showarrow) for a in fig.layout.annotations] == [("10% owned", False)]
    colours = {t.name: t.marker.color for t in fig.data}
    assert colours.get("Differentials: scoring, rarely owned", charts.GOOD) == charts.GOOD
    assert colours.get("Traps: owned, not scoring", charts.BAD) == charts.BAD


def test_finishing_is_goals_minus_xg_in_neutral_tones():
    df = players()
    fig = charts.finishing(df, each=3)
    bar = fig.data[0]
    diffs = (df["goals_scored"] - df["expected_goals"]).sort_values()
    assert len(bar.x) == 6
    assert min(bar.x) == diffs.iloc[0] and max(bar.x) == diffs.iloc[-1]
    assert all(c == (charts.ABOVE if v > 0 else charts.BELOW) for v, c in zip(bar.x, bar.marker.color))
    assert not {charts.GOOD, charts.BAD} & set(bar.marker.color)               # no verdict: not green or red
    assert [a.text for a in fig.layout.annotations] == ["← Fewer goals", "More goals →"]


def test_your_players_are_marked_on_the_bars_by_id_not_name():
    df = players().assign(web_name="Silva")          # shared names: only the right one is marked
    bars = charts.market(df).data[0]
    mine = int(bars.ids[3])
    marked = charts.mark_squad(charts.market(df), {mine}).data[0]
    assert [i for i, label in enumerate(marked.y) if "●" in label] == [3]


def test_market_uses_neutral_colours_and_compact_labels():
    fig = charts.market(players(), each=3)
    assert set(fig.data[0].marker.color) <= {charts.TEXT1, charts.OUTLINE}   # popular isn't "good"
    assert charts.compact(564_337) == "+564K" and charts.compact(-1_250_000) == "−1.2M"


def test_team_strength_puts_the_best_defence_at_the_top():
    teams = pd.DataFrame({"name": ["A", "B", "C"], "code": [3, 4, 5], "xg_for": [1.2, 1.5, 1.8],
                          "xg_against": [1.0, 1.4, 1.9]})
    fig = charts.team_strength(teams, lambda c: f"https://x/{c}.svg")
    lo, hi = fig.layout.yaxis.range
    assert lo > hi                      # reversed: fewer conceded is higher up
    assert len(fig.layout.images) == 3  # a badge per club
    assert all(t.hovertemplate for t in fig.data)


def test_keep_all_labels_every_point_even_in_a_crowd():
    # five highlighted points inside a dense cloud: without keep_all some go unlabelled, with it none do
    rng = np.random.default_rng(1)
    cx, cy = rng.uniform(0, 10, 400), rng.uniform(0, 10, 400)
    x, y, names = [2, 4, 5, 6, 8], [5, 5, 5, 5, 5], ["Alpha", "Bravo", "Charlie", "Delta", "Echo"]
    loose, _ = charts.place_labels(x, y, names, cx, cy)
    kept, _ = charts.place_labels(x, y, names, cx, cy, keep_all=True)
    assert "" in loose and kept == names


def test_badges_on_the_same_spot_are_spread_apart():
    teams = pd.DataFrame({"name": ["City", "Bournemouth", "Leeds"], "short_name": ["MCI", "BOU", "LEE"],
                          "code": [43, 91, 2], "xg_for": [1.80, 1.80, 1.20], "xg_against": [1.27, 1.28, 1.60]})
    fig = charts.team_strength(teams, lambda c: f"https://x/{c}.svg")
    (a, b) = [(i.x, i.y) for i in fig.layout.images][:2]
    sx = 1000 / (max(i.x for i in fig.layout.images) - min(i.x for i in fig.layout.images))
    sy = 380 / (max(i.y for i in fig.layout.images) - min(i.y for i in fig.layout.images))
    assert ((a[0] - b[0]) * sx) ** 2 + ((a[1] - b[1]) * sy) ** 2 >= 30 ** 2   # no longer on top of each other
    assert list(fig.data[0].text) == ["MCI", "BOU", "LEE"]


def test_comparison_charts_one_colour_per_player():
    rows = [{"id": 1, "web_name": "A", "xp_gws": [5, 4, 6]}, {"id": 2, "web_name": "B", "xp_gws": [3, 3, 3]}]
    fig = charts.compare_upcoming(rows, [14, 15, 16], {})
    assert [t.marker.color for t in fig.data] == list(charts.COMPARE[:2])
    hist = {1: [{"round": r, "total_points": p} for r, p in [(12, 2), (13, 9)]], 2: []}
    fig = charts.compare_history(rows, hist)
    assert len(fig.data) == 1 and list(fig.data[0].y) == [2, 9]   # no history: no line, no crash


def test_nothing_to_draw_returns_none():
    early = players().assign(value=float("nan"), minutes=0, goals_scored=0, expected_goals=0.0,
                             transfers_in_event=0, transfers_out_event=0)
    assert charts.value_map(early, "GW1–5") is None          # no value scores in the first gameweeks
    assert charts.ownership_map(early, "GW1–5") is None
    assert charts.finishing(early) is None
    assert charts.market(early) is None
    assert charts.compare_history([{"id": 1, "web_name": "A"}], {1: []}) is None
    assert charts.place_labels([], [], [], [], []) == ([], [])


def test_history_lines_share_one_window_with_gaps():
    rows = [{"id": 1, "web_name": "A"}, {"id": 2, "web_name": "B"}]
    hist = {1: [{"round": r, "total_points": 1} for r in range(5, 15)],
            2: [{"round": r, "total_points": 2} for r in range(4, 15) if r != 10]}
    fig = charts.compare_history(rows, hist, last=10)
    assert list(fig.data[0].x) == list(fig.data[1].x) == list(range(5, 15))   # same ten gameweeks, in order
    assert np.isnan(fig.data[1].y[list(fig.data[1].x).index(10)])            # B's missing week is a gap


def test_names_are_escaped_for_plotly():
    df = players()
    df.loc[0, ["web_name", "value"]] = ["<b>Bad</b>", 99.0]
    fig = charts.value_map(df, "GW14–18")
    best = next(t for t in fig.data if t.name == "Top 5 value")
    assert any("&lt;b&gt;Bad" in c for c in best.customdata)
    assert all("<b>Bad" not in (t or "") for t in best.text)


def test_finishing_skips_players_spot_on():
    df = players().assign(goals_scored=3, expected_goals=3.0)
    df.loc[0, "expected_goals"] = 1.0
    fig = charts.finishing(df, each=3)
    assert list(fig.data[0].x) == [2.0]


def test_breakdown_skips_empty_parts_and_keeps_negatives():
    parts = [("g", "Goals"), ("cs", "Clean sheets"), ("con", "Goals conceded")]
    rows = [{"id": 1, "web_name": "A", "g": 4.0, "cs": 0.0, "con": -1.5},
            {"id": 2, "web_name": "B", "g": 2.0, "cs": 0.01, "con": float("nan")}]
    fig = charts.compare_breakdown(rows, parts)
    assert list(fig.data[0].y) == ["Goals", "Goals conceded"]       # nobody earns from clean sheets: left out
    assert list(fig.data[0].x) == [4.0, -1.5] and list(fig.data[1].x) == [2.0, 0.0]
    assert [t.marker.color for t in fig.data] == list(charts.COMPARE[:2])
    assert charts.compare_breakdown([{"id": 1, "web_name": "A", "g": 0.0}], parts) is None


def test_track_record_charts_compare_the_model_with_a_grey_rival():
    card = pd.DataFrame({"gw": [2, 3], "model_corr": [0.4, 0.5], "baseline_corr": [0.3, 0.5],
                         "captain": ["A", "B"], "captain_pts": [8.0, 2.0], "crowd": ["C", "C"], "crowd_pts": [13.0, 9.0]})
    fig = charts.track_accuracy(card)
    assert [t.name for t in fig.data] == ["Points per game so far", "This model"]
    assert fig.data[0].line.color == charts.OUTLINE and fig.data[1].line.color == charts.TEXT1
    captains = charts.captain_weeks(card)
    assert list(captains.data[0].y) == [-10, -14]                                  # doubled, model minus crowd
    cal = pd.DataFrame({"projected": [0.4, 2.5], "actual": [0.8, 2.5], "players": [100, 10], "label": ["0–1", "2–3"]})
    bands = charts.track_bands(cal)
    assert [t.name for t in bands.data] == ["Projected", "Scored"] and list(bands.data[1].x) == [0.8, 2.5]
    assert charts.track_bands(cal.iloc[0:0]) is None and charts.captain_weeks(card.iloc[0:0]) is None
    assert charts.track_accuracy(card.iloc[0:0]) is None


def test_season_charts_skip_gw1_and_round_the_rank_axis():
    hist = pd.DataFrame({"gw": [1, 2, 3], "points": [41.0, 121.0, 36.0], "model": [float("nan"), 106.0, 40.0],
                         "overall_rank": [6_875_541, 912_695, 2_523_055], "chip": [None, "bboost", None]})
    bars = charts.season_lineups(hist)
    assert list(bars.data[0].x) == [2, 3] and list(bars.data[0].y) == [-15, 4]
    rank = charts.season_rank(hist)
    assert rank.layout.yaxis.autorange == "reversed"
    assert list(rank.layout.yaxis.ticktext) == ["1M", "2M", "5M"]


def test_chip_weeks_marks_the_best_week():
    per_week = pd.DataFrame({"gw": [18, 19, 20, 21], "xp": [5.0, 6.5, 7.2, 6.0]})
    fig = charts.chip_weeks(per_week, "xp", {19, 20}, ["a", "b", "c", "d"], "pts", windows=[20])
    bar = fig.data[0]
    assert bar.marker.color[1] == bar.marker.color[2] != bar.marker.color[0]
    assert list(bar.text) == ["", "6.5", "7.2", ""]
    assert charts.chip_weeks(per_week.iloc[0:0], "xp", set(), [], "pts") is None
