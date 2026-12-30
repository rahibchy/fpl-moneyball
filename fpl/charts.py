"""Plotly figures for the Insights and All players tabs.

Each builder takes plain DataFrames and returns a figure styled with the page's tokens
(fpl/theme.py, docs/design-principles.md): one colour, one meaning. Grey is context, green is in
your favour, red is against you, teal is a reference line, PL purple is neutral emphasis (a purple
ring marks your own players). Marks are thin, grids are hairlines, and only the few points that matter get a label.
Builders return None when there is nothing to draw (early season, an empty filter), so the page can
say so instead of showing an empty box. Names from the API are escaped: Plotly renders some HTML.
"""
from html import escape

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .theme import (ABOVE, BELOW, BORDER, COMPARE, FONT, OUTLINE, REFERENCE, SURFACE, TEXT1, TEXT2,
                    TEXT3)
from .theme import BAD_MARK as BAD
from .theme import GOOD_MARK as GOOD


def _e(text):
    """Escape a name for Plotly text, which understands a subset of HTML."""
    return escape(str(text), quote=False)


def _layout(fig, height, x_title=None, y_title=None, legend=True):
    fig.update_layout(
        height=height, margin=dict(l=8, r=16, t=40 if legend else 16, b=8),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font=dict(family=FONT, color=TEXT2, size=13),
        showlegend=legend,
        legend=dict(orientation="h", x=0, y=1.02, xanchor="left", yanchor="bottom", font=dict(color=TEXT2, size=12),
                    bgcolor="rgba(0,0,0,0)", itemclick=False, itemdoubleclick=False),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=OUTLINE, font=dict(color=TEXT1, family=FONT, size=13)),
        dragmode=False,
    )
    axis = dict(gridcolor=BORDER, linecolor=BORDER, zeroline=False, fixedrange=True, automargin=True,
                tickfont=dict(color=TEXT3, size=12), title_font=dict(color=TEXT3, size=12), title_standoff=8)
    fig.update_xaxes(**axis, title_text=x_title)
    fig.update_yaxes(**axis, title_text=y_title)
    return fig


def _points(df, name, color, size=9, ring=SURFACE, text=None, hover=None, symbol="circle", positions="top center"):
    """A scatter trace; markers carry a 2px surface ring so overlapping dots stay readable."""
    return go.Scatter(
        x=df["_x"], y=df["_y"], name=name, mode="markers+text" if text is not None else "markers",
        text=text, textposition=positions, textfont=dict(color=TEXT1, size=12, family=FONT),
        marker=dict(size=size, color=color, symbol=symbol, line=dict(color=ring, width=2)),
        customdata=hover, hovertemplate="%{customdata}<extra></extra>", cliponaxis=False)


# Where a label can sit relative to its dot: (plotly position, dx, dy) in pixels
_SPOTS = [("top center", 0, 1), ("bottom center", 0, -1), ("middle right", 1, 0), ("middle left", -1, 0),
          ("top right", 1, 1), ("top left", -1, 1)]


def place_labels(x, y, texts, all_x, all_y, width=460, height=300, log_x=False, keep_all=False):
    """Greedy label placement: each label takes the first spot that overlaps no earlier label and
    no dot, inside the plot. A label with no free spot is dropped (its tooltip still has it), unless
    keep_all: then it may sit over grey dots, as long as it overlaps no other label. Use keep_all when
    the text promises every highlighted point has a name ("the five best value players are labelled").
    Returns (texts, positions) for a plotly trace. Sizes are approximate, in pixels."""
    if len(all_x) == 0 or len(x) == 0:
        return [""] * len(texts), ["top center"] * len(texts)
    tx = np.log10 if log_x else (lambda v: np.asarray(v, dtype=float))
    ax, ay = tx(np.asarray(all_x, dtype=float)), np.asarray(all_y, dtype=float)
    x0, x1 = ax.min(), ax.max()
    y0, y1 = ay.min(), ay.max()
    sx = width / ((x1 - x0) or 1)
    sy = height / ((y1 - y0) or 1)
    dots = [((a - x0) * sx, (b - y0) * sy) for a, b in zip(ax, ay)]
    placed, out_text, out_pos = [], [], []
    for xv, yv, text in zip(tx(np.asarray(x, dtype=float)), y, texts):
        px, py = (xv - x0) * sx, (yv - y0) * sy
        w, h = 6.6 * len(text) + 4, 14
        choice = None
        for avoid_dots in ((True, False) if keep_all else (True,)):
            for name, dx, dy in _SPOTS:
                cx = px + dx * (w / 2 + 7)
                cy = py + dy * (h / 2 + 6)
                box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                if box[0] < -10 or box[2] > width + 10 or box[3] > height + 24:
                    continue
                hits_label = any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]) for b in placed)
                hits_dot = avoid_dots and any(box[0] - 4 < dx_ < box[2] + 4 and box[1] - 4 < dy_ < box[3] + 4
                                              for dx_, dy_ in dots if (dx_, dy_) != (px, py))
                if not hits_label and not hits_dot:
                    choice = (name, box)
                    break
            if choice:
                break
        if choice:
            placed.append(choice[1])
            out_text.append(text)
            out_pos.append(choice[0])
        else:
            out_text.append("")
            out_pos.append("top center")
    return out_text, out_pos


def _hover(df, window):
    return [f"<b>{_e(n)}</b> · {_e(t)} · £{p:.1f}m<br>{x:.1f} expected pts {window}<br>{o:.1f}% owned"
            for n, t, p, x, o in zip(df["web_name"], df["team_short"], df["price"], df["xp_5"],
                                     df["selected_by_percent"])]


# --- Insights --------------------------------------------------------------------------------
def value_map(pos_players, window, top=5):
    """Price against expected points for one position, with the fitted price line. The players
    furthest above the line (best value) are green and labelled. None if no player has a value yet."""
    df = pos_players[pos_players["value"].notna()].assign(_x=lambda d: d["price"], _y=lambda d: d["xp_5"])
    if df.empty:
        return None
    best = df.nlargest(top, "value")
    rest = df.drop(best.index)
    fig = go.Figure()
    fig.add_trace(_points(rest, "Other players", OUTLINE, hover=_hover(rest, window)))
    line = df.sort_values("price")
    fig.add_trace(go.Scatter(x=line["price"], y=line["value_fit"], mode="lines", name="What the price predicts",
                             line=dict(color=REFERENCE, width=2), hoverinfo="skip"))
    text, positions = place_labels(best["_x"], best["_y"], [_e(n) for n in best["web_name"]], df["_x"], df["_y"],
                                   keep_all=True)
    fig.add_trace(_points(best, f"Top {len(best)} value", GOOD, size=11, text=text, positions=positions,
                          hover=_hover(best, window)))
    _layout(fig, 420, x_title="Price (£m)", y_title=f"Expected points, {window}")
    fig.update_xaxes(tickprefix="£", ticksuffix="m")
    return fig


def ring_squad(fig, pos_players, mine, window, x="price"):
    """Ring your own players in purple on a value or ownership map (added after caching, so the cached
    figure doesn't depend on whose team is loaded). x: the column across."""
    shown = pos_players["value"].notna() if x == "price" else pos_players["minutes"] >= 270
    df = pos_players[shown & pos_players["id"].isin(mine)]
    if len(df):
        df = df.assign(_x=df[x].clip(lower=0.1), _y=df["xp_5"])
        fig.add_trace(_points(df, "Your squad", "rgba(0,0,0,0)", size=17, ring=TEXT1, hover=_hover(df, window)))
    return fig


def mark_squad(fig, mine):
    """Bold your own players' names, with a dot, on a bar chart built by _diverging."""
    bars = fig.data[0]
    bars.y = [f"<b>● {label}</b>" if int(i) in mine else label for i, label in zip(bars.ids, bars.y)]
    return fig


def ownership_map(pos_players, window, owned_line=10.0, top=5):
    """Ownership (log scale) against expected points. Differentials (low owned, high points) are
    green, traps (widely owned but outside the top fifth for expected points) red, the template (both) purple."""
    df = pos_players[pos_players["minutes"] >= 270].copy()
    if df.empty:
        return None
    df["_x"] = df["selected_by_percent"].clip(lower=0.1)
    df["_y"] = df["xp_5"]
    points_line = float(df["xp_5"].quantile(0.8))
    high_pts, high_own = df["_y"] >= points_line, df["_x"] >= owned_line
    groups = [
        ("Other players", ~high_pts & ~high_own, OUTLINE, False),
        ("Template: owned and scoring", high_pts & high_own, TEXT1, True),
        ("Differentials: scoring, rarely owned", high_pts & ~high_own, GOOD, True),
        ("Traps: widely owned, not top-fifth", ~high_pts & high_own, BAD, True),
    ]
    # Label the top few of each highlighted group, highest scorers first, placed so none collide
    wanted = pd.concat([df[mask].nlargest(top, "xp_5") for _, mask, _, label in groups if label]).sort_values(
        "xp_5", ascending=False)
    text, positions = place_labels(wanted["_x"], wanted["_y"], [_e(n) for n in wanted["web_name"]], df["_x"], df["_y"],
                                   log_x=True)
    labels = dict(zip(wanted.index, zip(text, positions)))
    fig = go.Figure()
    for name, mask, color, label in groups:
        g = df[mask]
        if g.empty:
            continue
        lt = [labels.get(i, ("", "top center")) for i in g.index]
        fig.add_trace(_points(g, name, color, size=10 if label else 8, text=[t for t, _ in lt] if label else None,
                              positions=[p for _, p in lt], hover=_hover(g, window)))
    fig.add_vline(x=owned_line, line=dict(color=OUTLINE, width=1))  # shapes take data values on a log axis
    fig.add_hline(y=points_line, line=dict(color=OUTLINE, width=1))
    # Annotations take log10 on a log axis (shapes take the data value)
    fig.add_annotation(x=np.log10(owned_line), y=0, yref="paper", text=f"{owned_line:.0f}% owned", showarrow=False,
                       xanchor="left", yanchor="bottom", xshift=4, font=dict(color=TEXT3, size=11))
    _layout(fig, 440, x_title="Owned by (% of managers, log scale)", y_title=f"Expected points, {window}")
    fig.update_xaxes(type="log", tickvals=[0.1, 0.3, 1, 3, 10, 30, 100], ticktext=["≤0.1", "0.3", "1", "3", "10", "30", "100"])
    return fig


def _diverging(df, value_col, label_col, pos_color, neg_color, fmt, hover, height_per=26, sides=None):
    """Horizontal bars either side of zero, biggest at the top of each side; value at the bar tip.
    sides: optional (left, right) words printed above each half. None when there are no bars to draw."""
    if df.empty:
        return None
    df = df.sort_values(value_col)
    colors = [pos_color if v > 0 else neg_color for v in df[value_col]]
    fig = go.Figure(go.Bar(
        x=df[value_col], y=df[label_col], ids=df["id"].astype(str), orientation="h", marker=dict(color=colors, cornerradius=4),
        width=0.62, text=[fmt(v) for v in df[value_col]], textposition="outside", cliponaxis=False,
        textfont=dict(color=TEXT1, size=12, family=FONT), customdata=hover,
        hovertemplate="%{customdata}<extra></extra>"))
    fig.add_vline(x=0, line=dict(color=OUTLINE, width=1))
    _layout(fig, max(220, len(df) * height_per + 60), legend=False)
    span = float(df[value_col].abs().max() or 1) * 1.5  # room for the value labels on a phone
    fig.update_xaxes(range=[-span, span], showticklabels=False, showgrid=False)
    if sides:
        fig.update_layout(margin=dict(t=34))
        for x, anchor, text in [(-0.02, "right", sides[0]), (0.02, "left", sides[1])]:
            fig.add_annotation(x=x * span, y=1, xref="x", yref="paper", yanchor="bottom", xanchor=anchor, text=text,
                               showarrow=False, font=dict(color=TEXT3, size=12))
    fig.update_yaxes(tickfont=dict(color=TEXT1, size=13), showgrid=False)
    return fig


def finishing(players, min_minutes=450, each=8):
    """Goals minus expected goals this season: who is scoring above or below the chances they get.
    Two neutral tones, not green and red: beating your xG can be skill or luck, and it isn't a verdict."""
    df = players[(players["minutes"] >= min_minutes) & ((players["goals_scored"] > 0) | (players["expected_goals"] >= 1))]
    df = df.assign(diff=df["goals_scored"] - df["expected_goals"].astype(float))
    df = df[df["diff"].abs() >= 0.05]  # spot on: neither side
    pick = pd.concat([df.nlargest(each, "diff"), df.nsmallest(each, "diff")]).drop_duplicates("id")
    pick = pick.assign(label=[f"{_e(n)}  {_e(t)}" for n, t in zip(pick["web_name"], pick["team_short"])])
    hover = [f"<b>{_e(n)}</b> · {_e(t)}<br>{g:.0f} goals from {x:.1f} xG" for n, t, g, x in
             zip(pick["web_name"], pick["team_short"], pick["goals_scored"], pick["expected_goals"])]
    return _diverging(pick, "diff", "label", ABOVE, BELOW, lambda v: f"{v:+.1f}".replace("-", "−"), hover,
                      sides=("← Fewer goals", "More goals →"))


def compact(n):
    sign = "−" if n < 0 else "+"
    n = abs(n)
    return f"{sign}{n / 1e6:.1f}M" if n >= 1e6 else f"{sign}{n / 1e3:.0f}K" if n >= 1e3 else f"{sign}{n:.0f}"


def market(players, each=8):
    """Net transfers this gameweek: the crowd's biggest buys and sells. Neutral colours: popular
    isn't the same as good."""
    df = players.assign(net=players["transfers_in_event"] - players["transfers_out_event"])
    pick = pd.concat([df.nlargest(each, "net"), df.nsmallest(each, "net")]).drop_duplicates("id")
    pick = pick[pick["net"] != 0]
    pick = pick.assign(label=[f"{_e(n)}  {_e(t)}" for n, t in zip(pick["web_name"], pick["team_short"])])
    hover = [f"<b>{_e(n)}</b> · £{p:.1f}m<br>{i:,} in, {o:,} out" for n, p, i, o in
             zip(pick["web_name"], pick["price"], pick["transfers_in_event"], pick["transfers_out_event"])]
    return _diverging(pick, "net", "label", TEXT1, OUTLINE, compact, hover)


def spread(x, y, width, height, gap, steps=80):
    """Nudge points apart until no two are closer than gap pixels (on a width x height plot), so badges
    that sit on almost the same spot both stay visible. Returns new x, y in data units."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    sx = width / ((x.max() - x.min()) or 1)
    sy = height / ((y.max() - y.min()) or 1)
    px, py = x * sx, y * sy
    for _ in range(steps):
        moved = False
        for i in range(len(px)):
            for j in range(i + 1, len(px)):
                dx, dy = px[j] - px[i], py[j] - py[i]
                d = (dx * dx + dy * dy) ** 0.5
                if d < gap:
                    if d < 1e-6:
                        dx, dy, d = 1.0, 0.0, 1.0
                    push = (gap - d) / 2 + 0.5
                    px[i] -= dx / d * push
                    py[i] -= dy / d * push
                    px[j] += dx / d * push
                    py[j] += dy / d * push
                    moved = True
        if not moved:
            break
    return px / sx, py / sy


def team_strength(teams, badge_url, width=960, height=420, badge_px=34):
    """Attack (xG per match) against defence (xG conceded per match, reversed so up is better),
    with club badges as the markers, each labelled with the club's short name, and the league average
    as the cross. Badges that would overlap are nudged apart; the hover keeps the exact numbers."""
    df = teams.copy()
    span_x = (df["xg_for"].max() - df["xg_for"].min()) or 1
    span_y = (df["xg_against"].max() - df["xg_against"].min()) or 1
    # width x height: the plot area on a desktop page. The axis ranges add 8% a side, so the data span gets
    # width / 1.16 pixels. The gap leaves room for the badge and the short name under it.
    bx, by = spread(df["xg_for"], df["xg_against"], width / 1.16, height / 1.16, gap=badge_px + 18)
    label = df["short_name"] if "short_name" in df else df["name"]
    # The short name sits under each badge as the trace's text, so a phone stylesheet can hide it where
    # the plot is too narrow for labels (the badges shrink with the plot; the text would not)
    fig = go.Figure(go.Scatter(
        x=bx, y=by, mode="markers+text", marker=dict(size=badge_px, color="rgba(0,0,0,0)"),
        text=[_e(s) for s in label], textposition="bottom center", textfont=dict(color=TEXT2, size=10),
        customdata=[f"<b>{_e(n)}</b><br>{f:.2f} xG per match<br>{a:.2f} xG conceded per match<br>"
                    "<i>(model estimate, steadied early in the season)</i>"
                    for n, f, a in zip(df["name"], df["xg_for"], df["xg_against"])],
        hovertemplate="%{customdata}<extra></extra>"))
    # Badge box in data units: badge_px on a plot of about width x height pixels (the ranges below add 8% a side)
    sizex, sizey = badge_px * span_x * 1.16 / width, badge_px * span_y * 1.16 / height
    for code, x, y, short in zip(df["code"], bx, by, label):
        fig.add_layout_image(source=badge_url(code), x=x, y=y, xref="x", yref="y", sizex=sizex, sizey=sizey,
                             xanchor="center", yanchor="middle", layer="above")

    mx, my = df["xg_for"].mean(), df["xg_against"].mean()
    fig.add_vline(x=mx, line=dict(color=REFERENCE, width=1))
    fig.add_hline(y=my, line=dict(color=REFERENCE, width=1))
    for x, y, xa, ya, text in [(1, 1, "right", "top", "Strong at both ends"), (0, 1, "left", "top", "Solid, few goals"),
                               (1, 0, "right", "bottom", "Goals at both ends"), (0, 0, "left", "bottom", "Struggling")]:
        fig.add_annotation(x=x, y=y, xref="paper", yref="paper", text=text, showarrow=False, xanchor=xa, yanchor=ya,
                           font=dict(color=TEXT3, size=12))
    _layout(fig, 480, x_title="Attack: expected goals per match", y_title="Defence: expected goals conceded per match",
            legend=False)
    pad_x, pad_y = span_x * 0.08, span_y * 0.08
    fig.update_xaxes(range=[min(bx) - pad_x, max(bx) + pad_x])
    fig.update_yaxes(range=[max(by) + pad_y, min(by) - pad_y])  # reversed: up is better
    return fig


# --- Head to head ------------------------------------------------------------------------------
def compare_upcoming(rows, events, opponents):
    """Expected points per gameweek for up to three players, side by side.
    opponents: {player id: [fixture label per gameweek]} for the hover."""
    fig = go.Figure()
    labels = [f"GW{e}" for e in events]
    for i, r in enumerate(rows):
        name = _e(r["web_name"])
        fig.add_trace(go.Bar(x=labels, y=r["xp_gws"], name=name, marker=dict(color=COMPARE[i], cornerradius=4),
                             customdata=opponents.get(r["id"], [""] * len(events)),
                             hovertemplate=f"<b>{name}</b> %{{x}} %{{customdata}}<br>%{{y:.1f}} expected pts"
                                           "<extra></extra>"))
    _layout(fig, 300, y_title="Expected points")
    fig.update_layout(barmode="group", bargap=0.45, bargroupgap=0.2)
    return fig


def _num(v):
    return 0.0 if v is None or v != v else float(v)


def compare_breakdown(rows, parts):
    """Where each player's expected points come from: goals, assists, clean sheets and so on, one bar
    per player in each part. parts: [(column, label)]. A part worth under 0.05 points to everyone is
    left out. None if there is nothing to show (no fixtures left)."""
    shown = [(c, label) for c, label in parts if any(abs(_num(r.get(c))) >= 0.05 for r in rows)]
    if not shown:
        return None
    labels = [label for _, label in shown]
    fig = go.Figure()
    for i, r in enumerate(rows):
        name = _e(r["web_name"])
        fig.add_trace(go.Bar(y=labels, x=[_num(r.get(c)) for c, _ in shown], orientation="h", name=name,
                             marker=dict(color=COMPARE[i], cornerradius=4),
                             hovertemplate=f"<b>{name}</b> %{{y}}<br>%{{x:+.1f}} expected pts<extra></extra>"))
    _layout(fig, 70 + len(shown) * (14 * len(rows) + 24), x_title="Expected points")
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.12)
    fig.update_yaxes(autorange="reversed", showgrid=False)      # the biggest parts (goals) at the top
    fig.update_xaxes(zeroline=True, zerolinecolor=OUTLINE, zerolinewidth=1)
    return fig


def compare_history(rows, histories, last=10):
    """Points per gameweek over the same last few gameweeks for every player, one line each. A
    gameweek a player has no record for (a blank, or before he joined) is a gap in his line.
    None if no player has any history."""
    per_player = {}
    for r in rows:
        hist = pd.DataFrame(histories.get(r["id"]) or [])
        if not hist.empty:
            per_player[r["id"]] = hist.groupby("round")["total_points"].sum()
    if not per_player:
        return None
    rounds = sorted(set().union(*(s.index for s in per_player.values())))[-last:]
    fig = go.Figure()
    for i, r in enumerate(rows):
        if r["id"] not in per_player:
            continue
        name = _e(r["web_name"])
        y = per_player[r["id"]].reindex(rounds)
        fig.add_trace(go.Scatter(x=rounds, y=y.values, name=name, mode="lines+markers", connectgaps=False,
                                 line=dict(color=COMPARE[i], width=2),
                                 marker=dict(size=8, color=COMPARE[i], line=dict(color=SURFACE, width=2)),
                                 hovertemplate=f"<b>{name}</b> GW%{{x}}<br>%{{y}} pts<extra></extra>"))
    _layout(fig, 300, y_title="Points scored")
    fig.update_xaxes(tickmode="array", tickvals=rounds, ticktext=[f"GW{r}" for r in rounds])
    fig.update_layout(hovermode="x unified")
    return fig


# --- Track record ------------------------------------------------------------------------------
# The model is drawn in purple and whatever it is compared with in grey: the comparison is context.
def _line(x, y, name, color, hover, dash=None, width=2):
    return go.Scatter(x=x, y=y, name=name, mode="lines+markers", line=dict(color=color, width=width, dash=dash),
                      marker=dict(size=8, color=color, line=dict(color=SURFACE, width=2)),
                      customdata=hover, hovertemplate="%{customdata}<extra></extra>", cliponaxis=False)


def _gw_axis(fig, gws):
    """Gameweeks as plain numbers under one axis title, so the labels never need turning on a phone."""
    fig.update_xaxes(tickvals=list(gws), ticktext=[str(g) for g in gws], showgrid=False, tickangle=0,
                     title_text="Gameweek")


def _rank_ticks(lo, hi):
    """Round rank values (1k, 2k, 5k, 10k ...) between lo and hi, with their short labels."""
    vals = [m * 10 ** e for e in range(0, 9) for m in (1, 2, 5)]
    inside = [v for v in vals if lo / 1.3 <= v <= hi * 1.3] or [lo, hi]

    def short(v):
        return f"{v / 1e6:g}M" if v >= 1e6 else f"{v / 1e3:g}k" if v >= 1e3 else f"{v:g}"
    return inside, [short(v) for v in inside]


def track_accuracy(card):
    """How well each gameweek's projections ordered the players, against a simple baseline (points per
    appearance so far): rank correlation with the points actually scored. None if nothing to show."""
    if card.empty:
        return None
    fig = go.Figure()
    fig.add_trace(_line(card["gw"], card["baseline_corr"], "Points per game so far", OUTLINE,
                        [f"GW{g}: points per game so far {b:.2f}" for g, b in zip(card["gw"], card["baseline_corr"])],
                        dash="dot"))
    fig.add_trace(_line(card["gw"], card["model_corr"], "This model", TEXT1,
                        [f"<b>GW{g}</b><br>This model {m:.2f}<br>Points per game so far {b:.2f}"
                         for g, m, b in zip(card["gw"], card["model_corr"], card["baseline_corr"])]))
    _layout(fig, 320, y_title="Rank correlation with points scored")
    _gw_axis(fig, card["gw"])
    lo = min(card["model_corr"].min(), card["baseline_corr"].min())
    fig.update_yaxes(range=[max(0, lo - 0.08), 1], tickformat=".1f")
    return fig


def track_bands(cal):
    """Players grouped by projected points: what was projected (purple) against what they scored (green)."""
    if cal.empty:
        return None
    fig = go.Figure()
    for col, name, color in [("projected", "Projected", TEXT1), ("actual", "Scored", GOOD)]:
        fig.add_trace(go.Bar(
            y=[f"{lab} pts" for lab in cal["label"]], x=cal[col], name=name, orientation="h",
            marker=dict(color=color, cornerradius=4), text=[f"{v:.1f}" for v in cal[col]], textposition="outside",
            cliponaxis=False, textfont=dict(color=TEXT1, size=12, family=FONT),
            customdata=[f"<b>Projected {lab} points</b><br>{p:.1f} projected on average<br>{a:.1f} scored on average<br>"
                        f"{n:,} player-gameweeks" for lab, p, a, n in
                        zip(cal["label"], cal["projected"], cal["actual"], cal["players"])],
            hovertemplate="%{customdata}<extra></extra>"))
    _layout(fig, 70 + 46 * len(cal))
    fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08)
    fig.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(color=TEXT1, size=13))
    fig.update_xaxes(range=[0, float(max(cal["projected"].max(), cal["actual"].max())) * 1.12], showticklabels=False,
                     showgrid=False)
    return fig


def captain_weeks(card):
    """Captain points (doubled) per gameweek: the model's captain minus the player most managers captained.
    Purple: the model's scored more; grey: the crowd's did."""
    df = card.dropna(subset=["crowd_pts"])
    if df.empty:
        return None
    return _weekly(df["gw"], 2 * (df["captain_pts"] - df["crowd_pts"]), "Model's captain minus the crowd's",
                   [f"<b>GW{g}</b><br>Model: {_e(c)}, {2 * p:.0f}<br>Most captained: {_e(w)}, {2 * q:.0f}" for g, c, p, w, q in
                    zip(df["gw"], df["captain"], df["captain_pts"], df["crowd"], df["crowd_pts"])])


def _weekly(gws, diff, y_title, hover):
    """One bar per gameweek above or below zero, with its value."""
    fig = go.Figure(go.Bar(
        x=gws, y=diff, marker=dict(color=[ABOVE if d > 0 else BELOW for d in diff], cornerradius=4), width=0.6,
        text=[f"{d:+.0f}".replace("-", "−") if d else "0" for d in diff], textposition="outside", cliponaxis=False,
        textfont=dict(color=TEXT1, size=11, family=FONT), outsidetextfont=dict(color=TEXT1, size=11, family=FONT),
        insidetextfont=dict(color=TEXT1, size=11, family=FONT), customdata=hover,
        hovertemplate="%{customdata}<extra></extra>"))
    fig.add_hline(y=0, line=dict(color=OUTLINE, width=1))
    _layout(fig, 300, y_title=y_title, legend=False)
    _gw_axis(fig, gws)
    span = float(diff.abs().max() or 1) * 1.3
    fig.update_yaxes(range=[-span, span], zeroline=False)
    return fig


def season_rank(hist):
    """Overall rank after each gameweek (log scale, better is up)."""
    df = hist.dropna(subset=["overall_rank"])
    df = df[df["overall_rank"] > 0]
    if df.empty:
        return None
    fig = go.Figure(_line(df["gw"], df["overall_rank"], "Overall rank", TEXT1,
                          [f"<b>GW{g}</b><br>Overall rank {int(r):,}" for g, r in zip(df["gw"], df["overall_rank"])]))
    _layout(fig, 300, y_title="Overall rank", legend=False)
    _gw_axis(fig, df["gw"])
    vals, text = _rank_ticks(df["overall_rank"].min(), df["overall_rank"].max())
    fig.update_yaxes(type="log", autorange="reversed", tickvals=vals, ticktext=text)
    return fig


def season_lineups(hist):
    """Per gameweek: what the model's line-up and captain from the same squad would have scored, minus
    what the team scored. Above zero, the model's choices would have scored more. GW1 has no projection."""
    df = hist.dropna(subset=["model"])
    if df.empty:
        return None
    return _weekly(df["gw"], df["model"] - df["points"], "Model's line-up minus yours",
                   [f"<b>GW{g}</b>{' · ' + _e(c) if isinstance(c, str) else ''}<br>You scored {p:.0f}<br>"
                    f"The model's line-up and captain: {m:.0f}" for g, c, p, m in
                    zip(df["gw"], df["chip"], df["points"], df["model"])])


# --- Season planner ---------------------------------------------------------------------------
def chip_weeks(per_week, column, best, hover, y_title, windows=()):
    """Bars per remaining gameweek of what a chip would earn (column), the best week in each chip window
    in purple and the rest in grey. hover: one line per row. windows: gameweeks where a chip window
    starts, marked with a thin line so the halves of the season read apart."""
    if per_week is None or per_week.empty:
        return None
    colors = [ABOVE if g in best else OUTLINE for g in per_week["gw"]]
    fig = go.Figure(go.Bar(
        x=per_week["gw"], y=per_week[column], marker=dict(color=colors, cornerradius=4), width=0.6,
        text=[f"{v:.1f}" if g in best else "" for g, v in zip(per_week["gw"], per_week[column])],
        textposition="outside", cliponaxis=False, textfont=dict(color=TEXT1, size=11, family=FONT),
        customdata=hover, hovertemplate="%{customdata}<extra></extra>"))
    for g in windows:
        if per_week["gw"].min() < g <= per_week["gw"].max():
            fig.add_vline(x=g - 0.5, line=dict(color=BORDER, width=1, dash="dot"))
    _layout(fig, 280, y_title=y_title, legend=False)
    gws = list(per_week["gw"])
    _gw_axis(fig, [g for g in gws if g % 2 == 0] if len(gws) > 12 else gws)  # 25 labels don't fit a phone
    top = float(per_week[column].max() or 1)
    fig.update_yaxes(range=[0, top * 1.18], rangemode="tozero")
    return fig
