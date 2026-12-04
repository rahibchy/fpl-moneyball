"""Checks for player search, filters and quick picks."""
import pandas as pd

from fpl import scout


def pool():
    rows = [
        ("Ødegaard", "Martin", "Ødegaard", "Arsenal", "ARS", "MID", 8.0, 1.0, 900, 20.0, 25.0, 5.0, 3.0, 1, None, 1),
        ("Muharemović", "Tarik", "Muharemović", "Leeds", "LEE", "DEF", 5.3, 1.0, 1000, 10.8, 23.7, 5.2, 8.4, None, None, None),
        ("Haaland", "Erling", "Haaland", "Man City", "MCI", "FWD", 15.7, 0.75, 1100, 76.4, 30.4, 5.2, -3.5, 1, None, None),
        ("Rodon", "Joe", "Rodon", "Leeds", "LEE", "DEF", 4.5, 0.0, 300, 1.0, 0.0, 0.0, float("nan"), None, None, None),
        ("Saka", "Bukayo", "Saka", "Arsenal", "ARS", "MID", 10.0, 1.0, 950, 30.0, 26.0, 6.0, 1.0, None, 1, 1),
    ]
    cols = ["web_name", "first_name", "second_name", "team_name", "team_short", "position", "price", "available",
            "minutes", "selected_by_percent", "xp_5", "form", "value", "penalties_order", "direct_freekicks_order",
            "corners_and_indirect_freekicks_order"]
    df = pd.DataFrame(rows, columns=cols)
    df["id"] = range(1, len(df) + 1)
    df["xp_next"] = df["xp_5"] / 5
    df["total_points"] = (df["xp_5"] * 3).astype(int)
    df["xgi_90_raw"] = 0.5
    return df


def names(df):
    return df["web_name"].tolist()


def test_search_ignores_accents_case_and_matches_clubs():
    assert names(scout.search(pool(), "odegaard")) == ["Ødegaard"]
    assert names(scout.search(pool(), "MUHAREMOVIC")) == ["Muharemović"]
    assert set(names(scout.search(pool(), "leeds"))) == {"Muharemović", "Rodon"}
    assert names(scout.search(pool(), "erling man")) == ["Haaland"]    # every word must match
    assert len(scout.search(pool(), "  ")) == 5


def test_filters_combine():
    df = scout.apply_filters(pool(), positions=["MID", "DEF"], availability="Fit", max_owned=25)
    assert names(df) == ["Ødegaard", "Muharemović"]                    # sorted by expected points
    assert names(scout.apply_filters(pool(), availability="Fit or doubtful", positive_value=True)) == \
        ["Saka", "Ødegaard", "Muharemović"]
    assert names(scout.apply_filters(pool(), clubs=["LEE"], min_minutes=500)) == ["Muharemović"]
    assert names(scout.apply_filters(pool(), price=(4.0, 6.0), sort="price_lo")) == ["Rodon", "Muharemović"]


def test_default_filters_keep_everyone_even_with_negative_form():
    df = pool()
    df.loc[df["web_name"] == "Rodon", "form"] = -0.5                    # a red card
    assert len(scout.apply_filters(df)) == 5
    assert "Rodon" not in names(scout.apply_filters(df, min_form=0.5))


def test_set_piece_filter_is_any_of():
    assert set(names(scout.apply_filters(pool(), set_pieces=["Penalties"]))) == {"Ødegaard", "Haaland"}
    assert set(names(scout.apply_filters(pool(), set_pieces=["Direct free kicks", "Corners"]))) == {"Ødegaard", "Saka"}


def test_sort_puts_missing_values_last():
    assert names(scout.apply_filters(pool(), sort="value"))[-1] == "Rodon"


def test_describe_lists_only_active_filters():
    assert scout.describe(price=(3.0, 16.0), price_bounds=(3.0, 16.0)) == []
    labels = scout.describe(query="sak", positions=["MID"], availability="Fit", max_owned=10, min_xp=1.5,
                            set_pieces=["Penalties"])
    assert labels == ["“sak”", "MID", "fit", "owned ≤10%", "1.5+ expected pts", "penalties"]


def test_quick_picks():
    p = pool()
    assert scout.quick_pick(p, "captain") == [3, 5, 1]                 # Haaland, Saka, Ødegaard by xp_next
    assert scout.quick_pick(p, "MID", n=2) == [1, 5]                    # best value midfielders
    assert scout.quick_pick(p, "GKP") == []
