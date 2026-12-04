"""Player search and filters for the All players tab, and quick picks for the Compare tab.

Pure functions on the player table, so they can be tested without Streamlit.
"""
import unicodedata

import pandas as pd

SET_PIECES = {"Penalties": "penalties_order", "Direct free kicks": "direct_freekicks_order",
              "Corners": "corners_and_indirect_freekicks_order"}
AVAILABILITY = ["Any", "Fit or doubtful", "Fit"]
# id: (column, ascending). Labels live in the app, because some name the gameweek window.
SORTS = {"xp_5": ("xp_5", False), "value": ("value", False), "xp_next": ("xp_next", False),
         "price_hi": ("price", False), "price_lo": ("price", True), "owned": ("selected_by_percent", False),
         "form": ("form", False), "points": ("total_points", False), "xgi": ("xgi_90_raw", False)}


def fold(text):
    """Lower case without accents, so 'odegaard' finds Ødegaard and 'muharemovic' Muharemović."""
    text = unicodedata.normalize("NFKD", str(text)).replace("ø", "o").replace("Ø", "O").replace("ß", "ss")
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def search(pool, query):
    """Players whose name or club contains every word of the query (accents ignored)."""
    words = fold(query).split()
    if not words:
        return pool
    hay = (pool["web_name"].astype(str) + " " + pool["first_name"].astype(str) + " " + pool["second_name"].astype(str)
           + " " + pool["team_name"].astype(str) + " " + pool["team_short"].astype(str)).map(fold)
    return pool[[all(w in h for w in words) for h in hay]]


def apply_filters(pool, query="", positions=(), clubs=(), price=None, availability="Any", min_minutes=0,
                  max_owned=100.0, min_xp=0.0, min_form=0.0, positive_value=False, set_pieces=(), sort="xp_5"):
    """The players that pass every filter, sorted. Empty filters (no positions, no clubs) mean all."""
    out = search(pool, query)
    if positions:
        out = out[out["position"].isin(positions)]
    if clubs:
        out = out[out["team_short"].isin(clubs)]
    if price:
        out = out[out["price"].between(price[0] - 1e-9, price[1] + 1e-9)]
    if availability == "Fit":
        out = out[out["available"] >= 1]
    elif availability == "Fit or doubtful":
        out = out[out["available"] > 0]
    out = out[(out["minutes"] >= min_minutes) & (out["selected_by_percent"] <= max_owned + 1e-9)]
    # A floor of zero means no floor: form goes negative after a red card or an own goal
    if min_xp > 0:
        out = out[out["xp_5"] >= min_xp - 1e-9]
    if min_form > 0:
        out = out[out["form"] >= min_form - 1e-9]
    if positive_value:
        out = out[out["value"] > 0]
    if set_pieces:
        takes = pd.Series(False, index=out.index)
        for duty in set_pieces:
            takes |= out[SET_PIECES[duty]].eq(1)
        out = out[takes]
    column, ascending = SORTS.get(sort, SORTS["xp_5"])
    return out.sort_values(column, ascending=ascending, na_position="last", kind="stable")


def describe(query="", positions=(), clubs=(), price=None, price_bounds=None, availability="Any", min_minutes=0,
             max_owned=100.0, min_xp=0.0, min_form=0.0, positive_value=False, set_pieces=(), **_):
    """Short labels for the filters in use, for the summary line above the table."""
    labels = []
    if query.strip():
        labels.append(f"“{query.strip()}”")
    if positions:
        labels.append(" or ".join(positions))
    if clubs:
        labels.append(", ".join(clubs) if len(clubs) <= 3 else f"{len(clubs)} clubs")
    if price and price_bounds and tuple(price) != tuple(price_bounds):
        labels.append(f"£{price[0]:.1f}m–£{price[1]:.1f}m")
    if availability != "Any":
        labels.append(availability.lower())
    if min_minutes:
        labels.append(f"{min_minutes:,}+ minutes")
    if max_owned < 100:
        labels.append(f"owned ≤{max_owned:.0f}%")
    if min_xp:
        labels.append(f"{min_xp:g}+ expected pts")
    if min_form:
        labels.append(f"form {min_form:.1f}+")
    if positive_value:
        labels.append("above the price line")
    if set_pieces:
        labels.append(" or ".join(s.lower() for s in set_pieces))
    return labels


# --- Compare: quick picks -----------------------------------------------------------------
def quick_pick(players, kind, n=3):
    """Ids for a ready-made comparison: the top captain options, or the best value in a position."""
    fit = players[(players["available"] >= 0.75) & (players["minutes"] >= 270)]
    if kind == "captain":
        return fit.nlargest(n, "xp_next")["id"].tolist()
    return fit[fit["position"] == kind].nlargest(n, "value")["id"].tolist()
