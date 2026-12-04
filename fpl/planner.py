"""The rest of the season: blank and double gameweeks, which chips are left, and the weeks where Triple
Captain and Bench Boost would earn the most by the model's projections.

Weeks far ahead are projected with today's form and fitness and the fixtures as scheduled now. Doubles
are usually announced late, and a double gameweek nearly always beats a single one for either chip, so
the best weeks here are a plan to revisit, not a fixed answer.
"""
import pandas as pd

from . import squad as squad_mod

CHIP_NAMES = {"wildcard": "Wildcard", "freehit": "Free Hit", "bboost": "Bench Boost", "3xc": "Triple Captain"}
CHIP_ORDER = list(CHIP_NAMES)
LAST_GW = 38


def remaining_events(first):
    return [] if first is None else list(range(first, LAST_GW + 1))


def match_counts(fixtures, team_ids, events):
    """Team × gameweek table of how many matches each club plays (0 a blank, 2 a double)."""
    counts = pd.DataFrame(0, index=list(team_ids), columns=list(events), dtype=int)
    for f in fixtures:
        e = f.get("event")
        if e in counts.columns:
            for t in (f["team_h"], f["team_a"]):
                if t in counts.index:
                    counts.loc[t, e] += 1
    return counts


def blanks_and_doubles(counts):
    """[(gameweek, [teams blanking], [teams with a double])] for gameweeks that have either."""
    out = []
    for e in counts.columns:
        col = counts[e]
        blank, double = list(col.index[col == 0]), list(col.index[col >= 2])
        if blank or double:
            out.append((int(e), blank, double))
    return out


def unscheduled(fixtures):
    """Matches with no gameweek yet (postponed, or waiting on a cup run): they become doubles later."""
    return sum(1 for f in fixtures if f.get("event") is None)


def chip_windows(static_chips):
    """[(chip, start, stop)], the first half of the season's windows first, each half in the order Wildcard,
    Free Hit, Bench Boost, Triple Captain."""
    rows = [(c["name"], int(c["start_event"]), int(c["stop_event"])) for c in static_chips if c["name"] in CHIP_NAMES]
    return sorted(rows, key=lambda r: (r[2], CHIP_ORDER.index(r[0])))


def chip_status(windows, used, first):
    """One row per chip window: name, start, stop, and its state: 'used' (with the gameweek), 'left'
    (can still be played), 'missed' (window over, never played) or 'later' (window not open yet). used:
    [{'name', 'event'}] from the team's history; None when no team is loaded (every window then reads
    'left', 'later' or 'over')."""
    rows = []
    for name, start, stop in windows:
        played = None if used is None else next(
            (u["event"] for u in used if u["name"] == name and start <= u["event"] <= stop), None)
        if played is not None:
            state = "used"
        elif first is None or first > stop:
            state = "over" if used is None else "missed"
        elif first < start:
            state = "later"
        else:
            state = "left"
        rows.append({"chip": name, "label": CHIP_NAMES[name], "start": start, "stop": stop, "state": state,
                     "played": played})
    return rows


def best_captain_by_week(players, events, min_minutes=270):
    """Per gameweek, the player with the most expected points (from xp_gws, built over the rest of the
    season), among players with enough minutes who aren't ruled out for good. DataFrame: gw, name, xp."""
    pool = players[(players["minutes"] >= min_minutes) & (players["status"] != "u")]
    rows = []
    for i, e in enumerate(events):
        xp = pool["xp_gws"].map(lambda v: v[i] if i < len(v) else 0.0)
        if xp.empty:
            continue
        j = xp.idxmax()
        rows.append({"gw": e, "name": pool.loc[j, "web_name"], "xp": float(xp[j])})
    return pd.DataFrame(rows, columns=["gw", "name", "xp"])


def bench_by_week(squad, players, events):
    """Per gameweek, what Bench Boost would add with your current squad: the expected points of the four
    players outside that week's best XI. DataFrame: gw, bench (points), names."""
    xp = players.set_index("id")["xp_gws"]
    rows = []
    for i, e in enumerate(events):
        pts = [(pid, pos, float(xp[pid][i]) if pid in xp.index and i < len(xp[pid]) else 0.0)
               for pid, pos in zip(squad["id"], squad["position"])]
        xi, bench, _ = squad_mod._best_xi(pts)
        by_id = {p[0]: p[2] for p in pts}
        names = dict(zip(squad["id"], squad["web_name"]))
        rows.append({"gw": e, "bench": sum(by_id[b] for b in bench), "names": ", ".join(names[b] for b in bench)})
    return pd.DataFrame(rows, columns=["gw", "bench", "names"])


def best_week(per_week, column, start, stop):
    """The row with the highest `column` inside a chip window, or None."""
    inside = per_week[(per_week["gw"] >= start) & (per_week["gw"] <= stop)]
    return None if inside.empty else inside.loc[inside[column].idxmax()]
