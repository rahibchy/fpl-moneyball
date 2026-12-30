"""HTML builders for the page: player cards, fixture chips, the deadline bar and the fixture ticker.

Pure functions that return strings, so they can be tested. Rules they follow (see
docs/design-principles.md):
- Every name goes through escape(); numbers sit in .num spans (tabular figures, never wrapping).
- The output has no blank lines and no deep indentation. Streamlit renders it through Markdown,
  where a blank line or a 4-space indent would turn the rest of the block into a code block.
- One colour, one meaning: green = in your favour, red = against you, amber = doubt.
"""
from datetime import datetime, timezone
from html import escape

MINUS = "−"


# --- Numbers ------------------------------------------------------------------------------
def signed(x, digits=1):
    """+5.3 / −0.4 with a true minus sign; 0.0 shows unsigned."""
    text = f"{abs(x):.{digits}f}"
    if text == f"{0:.{digits}f}":
        return text
    return ("+" if x > 0 else MINUS) + text


def price(x):
    return f"£{x:.1f}m"


def signed_price(x):
    """+£0.3m / −£0.2m."""
    return ("+" if x > 0 else MINUS if x < 0 else "") + f"£{abs(x):.1f}m"


def pct(x):
    return f"{x:.1f}%"


def num(text, cls=""):
    return f'<span class="num {cls}">{escape(str(text))}</span>'


def countdown(deadline, now=None):
    """'1 d 7 h', '3 h 20 min', '12 min', or None once the deadline has passed."""
    now = now or datetime.now(timezone.utc)
    seconds = int((deadline - now).total_seconds())
    if seconds <= 0:
        return None
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return f"{days} d {hours} h"
    if hours:
        return f"{hours} h {minutes} min"
    return f"{max(minutes, 1)} min"


# --- Availability -------------------------------------------------------------------------
def availability_flag(status, chance):
    """FPL's own convention: doubtful players show their chance of playing in amber; injured,
    suspended or unavailable players show 'Out'. Fit players show nothing."""
    if status == "a":
        return ""
    if status == "d" and chance is not None and chance == chance and chance > 0:
        return f'<span class="flag doubt" title="Chance of playing next round">{num(f"{chance:.0f}%")}</span>'
    label = {"s": "Suspended", "u": "Unavailable", "n": "Not in squad"}.get(status, "Out")
    return f'<span class="flag out">{label}</span>'


# --- Fixtures -----------------------------------------------------------------------------
def chip(opponent, home, level, title=""):
    """One fixture: opponent code over venue and difficulty. Difficulty 1-2 green, 3 plain,
    4-5 red; solid for the extremes, outlined for the mild ones; the digit is always printed."""
    venue = "H" if home else "A"
    tip = f' title="{escape(title, quote=True)}"' if title else ""
    return (f'<span class="chip d{level}"{tip}><b>{escape(opponent)}</b>'
            f'<span class="num">{venue}·{level}</span></span>')


def blank_chip(event):
    return f'<span class="chip blank" title="No match in gameweek {event}"><b>—</b><span class="num">GW{event}</span></span>'


def fixture_strip(team_runs, events, short_names):
    """Chips for each gameweek in `events`: two for a double, a dash for a blank."""
    by_event = {}
    for f in team_runs:
        by_event.setdefault(f["event"], []).append(f)
    parts = []
    for event in events:
        games = by_event.get(event, [])
        if not games:
            parts.append(blank_chip(event))
        for f in games:
            opp = short_names.get(f["opponent"], "?")
            parts.append(chip(opp, f["home"], f["difficulty"],
                              f"GW{event}: {opp} ({'home' if f['home'] else 'away'}), difficulty {f['difficulty']} of 5"))
    return f'<div class="strip">{"".join(parts)}</div>'


# --- Player card --------------------------------------------------------------------------
PART_LABELS = [("xp5_goals", "Goals"), ("xp5_assists", "Assists"), ("xp5_clean_sheet", "Clean sheets"),
               ("xp5_defensive", "Defensive contributions"), ("xp5_saves", "Saves"), ("xp5_bonus", "Bonus"),
               ("xp5_appearance", "Playing time"), ("xp5_conceded", "Goals conceded")]


def points_breakdown(p):
    """Where the expected points come from, as a small bar list (largest first)."""
    return bar_list([(label, p[key]) for key, label in PART_LABELS if abs(p.get(key, 0)) >= 0.05])


def bar_list(parts, plus=False):
    """[(label, value)] as thin bars, largest first, on one scale. plus: print a + on gains (differences)."""
    if not parts:
        return ""
    top = max(abs(v) for _, v in parts) or 1
    rows = []
    for label, value in sorted(parts, key=lambda kv: -kv[1]):
        width = abs(value) / top * 100
        cls = "neg" if value < 0 else ""
        rows.append(f'<div class="bk-row"><span>{escape(label)}</span><span class="bk-bar"><i class="{cls}" style="width:{width:.0f}%">'
                    f'</i></span>{num(signed(value) if plus or value < 0 else f"{value:.1f}")}</div>')
    return f'<div class="bk">{"".join(rows)}</div>'


def recent_form(history, last=6):
    """Points in the last few gameweeks as tiny bars, plus how many of them the player started."""
    rows = [h for h in history if h.get("minutes") is not None][-last:]
    if not rows:
        return ""
    peak = max(max(h.get("total_points", 0) for h in rows), 1)
    bars = []
    for h in rows:
        pts = h.get("total_points", 0)
        height = max(pts, 0) / peak * 100
        bars.append(f'<span class="fm-col" title="GW{h.get("round")}: {pts} pts, {h.get("minutes", 0)} min">'
                    f'<i style="height:{height:.0f}%"></i><span class="num">{pts}</span></span>')
    starts = sum(1 for h in rows if h.get("starts", 0))
    return (f'<div class="fm"><div class="fm-bars">{"".join(bars)}</div>'
            f'<div class="fm-note">Started {starts} of the last {len(rows)} gameweeks</div></div>')


def player_card(p, photo, badge, strip, headline, headline_label, history=None, window="", expanded=False,
                compact=False):
    """One player. The summary is what you scan; tapping it opens the detail.

    p: a player row as a dict. headline: the number the list is ranked by (already formatted).
    """
    name = escape(p["web_name"])
    alt = escape(f"{p['first_name']} {p['second_name']}", quote=True)
    head_cls = "pos" if headline.startswith("+") else ""
    meta = (f'<img class="badge" src="{escape(badge, quote=True)}" alt="" width="16" height="16">'
            f'{escape(p["team_short"])} · {escape(p["position"])} · {num(price(p["price"]))}')
    xp5 = num(f"{p['xp_5']:.1f}")
    stats = [f"{num(pct(p['selected_by_percent']))} owned"]
    if headline != f"{p['xp_5']:.1f}":  # already the big number when the list is ranked by it
        stats.insert(0, f"{xp5} pts {escape(window)}")
    if p.get("set_pieces"):
        stats.append(f'<span class="duty">{escape(p["set_pieces"])}</span>')
    flag = availability_flag(p["status"], p.get("chance_of_playing_next_round"))

    detail = []
    if p.get("news"):
        detail.append(f'<p class="news">{escape(p["news"])}</p>')
    detail.append(f'<div class="dt-h">Where the {xp5} expected points {escape(window)} come from</div>')
    detail.append(points_breakdown(p))
    per90 = [f"{num(format(p['expected_goals_raw90'], '.2f'))} xG",
             f"{num(format(p['expected_assists_raw90'], '.2f'))} xA"]
    if p["position"] == "GKP":
        per90.append(f"{num(format(p['saves_raw90'], '.1f'))} saves")
    else:
        per90.append(f"{num(format(p['defensive_contribution_raw90'], '.1f'))} defensive actions")
    per90.append(f"from {num(format(p['minutes'], ',.0f'))} min")
    detail.append('<div class="dt-h">Per 90 minutes this season</div>'
                  f'<p class="per90">{" · ".join(per90)}</p>')
    if history:
        detail.append('<div class="dt-h">Points, last six gameweeks</div>' + recent_form(history))
    detail.append(price_note(p))

    summary = (f'<img class="pc-photo" src="{escape(photo, quote=True)}" alt="{alt}" width="56" height="72" loading="lazy">'
               f'<div class="pc-main">'
               f'<div class="pc-top"><span class="pc-name">{name}</span>{flag}'
               f'<span class="pc-head {head_cls}" title="{escape(headline_label, quote=True)}">{num(headline)}</span></div>'
               f'<div class="pc-meta">{meta}<span class="pc-unit">{escape(headline_label)}</span></div>'
               f'<div class="pc-stats">{" · ".join(stats)}</div>'
               f'{strip}'
               f'</div>')
    if compact:  # the small card behind a name: the summary and any news, no detail
        news = f'<p class="news">{escape(p["news"])}</p>' if p.get("news") else ""
        return f'<div class="pc-mini"><div class="pc-sum">{summary}</div>{news}</div>'
    if expanded:  # already open, e.g. in a dialog (Streamlit drops the details "open" attribute)
        return f'<div class="pc-mini"><div class="pc-sum">{summary}</div><div class="pc-detail">{"".join(detail)}</div></div>'
    return (f'<details class="pc"><summary>{summary}</summary>'
            f'<div class="pc-detail">{"".join(detail)}</div></details>')


def pop(trigger, card, group="cards"):
    """Make trigger HTML open a small card. Only one card per group is open at a time (the details
    'name' attribute); tapping the trigger again closes it."""
    return (f'<details class="pop" name="{escape(group, quote=True)}"><summary>{trigger}</summary>'
            f'<div class="pop-card">{card}<p class="pop-close">Tap the player again to close</p></div></details>')


def price_note(p):
    since = p.get("cost_change_start", 0) / 10
    parts = [f'Price {num(price(p["price"]))}']
    if since:
        parts.append(f'{num(signed_price(since))} since the season started')
    progress = p.get("price_change_percent", 0) or 0
    if abs(progress) >= 70:  # FPL's transfer-pressure figure; 100 or more means a change is due
        direction = "rise" if progress > 0 else "fall"
        parts.append(f"price {direction} likely soon" if abs(progress) >= 100 else f"price {direction} building")
    return f'<p class="price">{" · ".join(parts)}</p>'


# --- Page furniture -----------------------------------------------------------------------
def deadline_bar(meta, loaded_at, now=None):
    """The header band: the brand on the left; on the right the next deadline, with the time left as
    the biggest number (the one thing every visit needs), and how fresh the data is."""
    fresh = f'Data {num(f"{loaded_at:%H:%M}")} UTC · {escape(meta["season"])}'
    brand = (f'<div class="brand"><b>FPL Moneyball</b><span class="tag">Value for money from live FPL data</span>'
             f'<span class="fresh">{fresh}</span></div>')
    if meta.get("next_deadline"):
        deadline = datetime.fromisoformat(meta["next_deadline"].replace("Z", "+00:00"))
        left = countdown(deadline, now)
        when = num(f"{deadline:%a %d %b, %H:%M} UTC")
        dl = (f'<div class="dl"><span class="dl-label">GW{meta["next_event"]} deadline</span>'
              f'<span class="dl-left">{num(left) if left else "Passed"}</span><span class="dl-when">{when}</span></div>')
    else:
        dl = '<div class="dl"><span class="dl-left">Season finished</span></div>'
    return f'<div class="topbar">{brand}{dl}</div>'


def ticker(rows, events):
    """Team-by-gameweek fixture grid. rows: [(short name, badge url, average difficulty, strip html)]."""
    head = "".join(f"<th>{num(f'GW{e}')}</th>" for e in events)
    body = []
    for short, badge, avg, cells in rows:
        body.append(f'<tr><th scope="row"><img class="badge" src="{escape(badge, quote=True)}" alt="" width="18" height="18">'
                    f'{escape(short)}</th>{cells}<td class="avg">{num(f"{avg:.1f}")}</td></tr>')
    return (f'<div class="tk-wrap"><table class="tk"><thead><tr><th>Team</th>{head}<th>Avg</th></tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def ticker_cells(team_runs, events, short_names, key="difficulty"):
    """One cell per gameweek of chips for a team. key: which rating colours them (difficulty,
    att_difficulty or def_difficulty)."""
    by_event = {}
    for f in team_runs:
        by_event.setdefault(f["event"], []).append(f)
    cells = []
    for event in events:
        games = by_event.get(event, [])
        if not games:
            cells.append(f'<td>{blank_chip(event)}</td>')
            continue
        chips = "".join(chip(short_names.get(f["opponent"], "?"), f["home"], f[key]) for f in games)
        cells.append(f'<td><div class="tk-cell">{chips}</div></td>')
    return "".join(cells)


# --- My team ------------------------------------------------------------------------------
def pitch_tile(p, shirt, fixture_html, captain=False, vice=False, changed=False):
    """One player on the pitch: shirt, armband, name, expected points next gameweek, next fixture."""
    band = '<span class="band">C</span>' if captain else '<span class="band v">V</span>' if vice else ""
    flag = ""
    if p["status"] != "a":
        chance = p.get("chance_of_playing_next_round")
        flag = (f'<span class="pt-flag doubt">{num(f"{chance:.0f}%")}</span>'
                if p["status"] == "d" and chance == chance and chance else '<span class="pt-flag out">Out</span>')
    # The tile shows the player's own expected points, the same number the advice quotes; the captain's
    # carries "×2" rather than a doubled number that would not match anything else on the page
    title = escape(f"{p['first_name']} {p['second_name']}: {p['xp_next']:.1f} expected points"
                   + (f", doubled as captain to {p['xp_next'] * 2:.1f}" if captain else ""), quote=True)
    cls = "pt changed" if changed else "pt"
    own = f"{p['xp_next']:.1f}"
    return (f'<div class="{cls}" title="{title}">'
            f'<div class="pt-shirt"><img src="{escape(shirt, quote=True)}" alt="" width="44" height="58">{band}{flag}</div>'
            f'<div class="pt-name">{escape(p["web_name"])}</div>'
            f'<div class="pt-pts">{num(own)}{"<small> ×2</small>" if captain else ""}</div>'
            f'<div class="pt-fix">{fixture_html}</div></div>')


def pitch(rows, bench):
    """rows: list of four lists of tile HTML (GKP, DEF, MID, FWD); bench: list of tile HTML."""
    lines = "".join(f'<div class="pitch-row">{"".join(r)}</div>' for r in rows)
    return (f'<div class="pitch"><div class="pitch-lines"></div>{lines}</div>'
            f'<div class="bench"><div class="bench-label">Bench</div><div class="pitch-row">{"".join(bench)}</div></div>')


def mini_fixtures(team_runs, event, short_names):
    """The next gameweek's fixture(s) as one small label, coloured like the chips: 'LIV (A)'."""
    games = [f for f in team_runs if f["event"] == event]
    if not games:
        return '<span class="mf blank">No match</span>'
    return "".join(f'<span class="mf d{f["difficulty"]}">{escape(short_names.get(f["opponent"], "?"))} '
                   f'({"H" if f["home"] else "A"})</span>' for f in games)


def run_chips(team_runs, events, short_names):
    """The window's fixtures as small chips, one per game, coloured like the big ones: 'LIV A'.
    The hover gives the gameweek and difficulty; a blank gameweek is a dash."""
    by_event = {}
    for f in team_runs:
        by_event.setdefault(f["event"], []).append(f)
    out = []
    for e in events:
        games = by_event.get(e, [])
        if not games:
            out.append(f'<span class="mf blank" title="No match in GW{e}">–</span>')
        for f in games:
            opp = escape(short_names.get(f["opponent"], "?"))
            venue = "H" if f["home"] else "A"
            out.append(f'<span class="mf d{f["difficulty"]}" title="GW{e}: {opp} ({venue}), difficulty '
                       f'{f["difficulty"]} of 5">{opp} {venue}</span>')
    return "".join(out)


def rank_row(rank, p, shirt, headline, headline_label, chips, card=None, note="", level=False):
    """One row of a ranked list: rank, shirt, the name (the biggest text), club and price, the fixtures
    as small chips, and one number on the right, with an optional note under it (the other score).
    card: the small player card that opens on a tap. level: too close to No. 1 to call, shown "=2"."""
    flag = availability_flag(p["status"], p.get("chance_of_playing_next_round"))
    pos = "pos" if headline.startswith("+") else ""
    row = (f'<div class="rk"><span class="rk-n num">{"=" if level else ""}{rank}</span>'
           f'<img src="{escape(shirt, quote=True)}" alt="" width="30" height="40" loading="lazy">'
           f'<div class="rk-main"><div class="rk-name"><b>{escape(p["web_name"])}</b>{flag}</div>'
           f'<div class="rk-meta"><span>{escape(p["team_short"])} · {num(price(p["price"]))}</span>{chips}</div></div>'
           f'<div class="rk-num"><b class="num {pos}">{escape(headline)}</b><span>{escape(headline_label)}</span>'
           f'{f"<span class=rk-note>{num(escape(note))}</span>" if note else ""}</div></div>')
    return pop(row, card, group="rank") if card else row


def step(n, title, body, gain, unit, todo=True):
    """One numbered step towards the recommended team: what to do, why, and the points it adds. todo:
    False when it is already done, shown as a tick. A step can be worth doing and still add 0.0 (a swap FPL's
    automatic substitutions would make anyway)."""
    right = f'<b class="num">{escape(signed(gain))}</b><span>{escape(unit)}</span>' if todo else "<b>✓</b><span>nothing to do</span>"
    return (f'<div class="step"><span class="step-n num">{n}</span><div class="step-t">{escape(title)}</div>'
            f'<div class="step-g">{right}</div><div class="step-b">{body}</div></div>')


def swap_reasons(out, inn, gain, window, out_chips, in_chips, note=""):
    """Why the buy is projected higher than the sale: the difference in each part of their expected points,
    then both players' fixtures. note: why the team gains more or less than the gap between the two."""
    parts = [(label, inn.get(key, 0) - out.get(key, 0)) for key, label in PART_LABELS]
    o, i = escape(out["web_name"]), escape(inn["web_name"])
    return (f'<p>{i} is projected {num(format(inn["xp_5"], ".1f"))} points over {escape(window)}, {o} '
            f'{num(format(out["xp_5"], ".1f"))}. {escape(note)}</p>'
            f'<div class="dt-h">Where the difference comes from</div>{bar_list([p for p in parts if abs(p[1]) >= 0.05], plus=True)}'
            f'<div class="dt-h">Fixtures</div><div class="fx"><span>{i}</span><span>{in_chips}</span>'
            f'<span>{o}</span><span>{out_chips}</span></div>')


def week_strip(weeks):
    """One square per gameweek: ✓ won, = level, – lost. weeks: [(gameweek, "won" | "level" | "lost", hover)]."""
    mark = {"won": "✓", "level": "=", "lost": "–"}
    return '<div class="wks">' + "".join(
        f'<span class="wk {r}" title="{escape(tip, quote=True)}"><i>{mark[r]}</i><span class="num">{g}</span></span>'
        for g, r, tip in weeks) + '</div>'


def pick_bars(rows):
    """Projected against scored, one row per player: the bar is what the player scored, the line is what was
    projected. Green when the player did at least as well. rows: [(name, club, projected, scored)]."""
    top = max([max(p, a) for _, _, p, a in rows] + [1])
    return '<div class="pk">' + "".join(
        f'<div class="pk-row"><span class="pk-name"><b>{escape(n)}</b> {escape(c)}</span>'
        f'<span class="pk-bar"><i class="{"hit" if a >= p else ""}" style="width:{max(a, 0) / top * 100:.1f}%"></i>'
        f'<u style="left:{p / top * 100:.1f}%"></u></span>'
        f'<span class="pk-num"><b class="num">{a:.0f}</b> <span class="num">of {p:.1f}</span></span></div>'
        for n, c, p, a in rows) + '</div>'


def swap_pair(out, inn, out_shirt, in_shirt, cards=(None, None)):
    """Sell X → buy Y, with prices. cards: optional small player cards (HTML) that open when a name is tapped."""
    def name(p, card):
        b = f'<b>{escape(p["web_name"])}</b>'
        return pop(b, card, group="pitch") if card else b
    return (f'<div class="tr-p out"><img src="{escape(out_shirt, quote=True)}" alt="" width="30" height="40">'
            f'<div><span class="tr-label">Sell</span>{name(out, cards[0])}'
            f'<span class="tr-meta">{escape(out["team_short"])} · <span class="nw">sells for {num(price(out["sell"]))}</span></span></div></div>'
            f'<div class="tr-arrow" aria-hidden="true">→</div>'
            f'<div class="tr-p"><img src="{escape(in_shirt, quote=True)}" alt="" width="30" height="40">'
            f'<div><span class="tr-label">Buy</span>{name(inn, cards[1])}'
            f'<span class="tr-meta">{escape(inn["team_short"])} · <span class="nw">{num(price(inn["price"]))}</span></span></div></div>')


def transfer_row(out, inn, gain, bank_after, verdict, out_shirt, in_shirt, window, cards=(None, None)):
    """A swap_pair with the expected gain over the window and the money left."""
    return (f'<div class="tr">{swap_pair(out, inn, out_shirt, in_shirt, cards)}'
            f'<div class="tr-gain"><b class="num">{escape(signed(gain))}</b><span>pts {escape(window)}</span></div>'
            f'<div class="tr-foot">{escape(verdict)} · {num(price(bank_after))} left in the bank</div>'
            f'</div>')


def compare_table(rows, photos, colors, stats):
    """Up to three players side by side, FIFA style. stats: [(label, key, format, higher_is_better or None,
    optional smallest gap that matters)]. On each row the best value is green with ▲ and the worst red with
    ▼ (the arrow keeps it readable without colour); a middle value, a tie, a gap smaller than the one that
    matters (1,048 against 1,080 minutes) and rows with no better or worse stay plain. The colour key under
    each photo matches the charts."""
    head = "".join(
        f'<th scope="col"><img src="{escape(photos.get(r["code"], ""), quote=True)}" alt="" width="56" height="72">'
        f'<span class="cmp-key" style="background:{c}"></span>'
        f'<b>{escape(r["web_name"])}</b><span>{escape(r["team_short"])} · {escape(r["position"])} · '
        f'{num(price(r["price"]))}</span></th>' for r, c in zip(rows, colors))
    body = []
    for label, key, fmt, higher, *rest in stats:
        gap = rest[0] if rest else 0
        values = [r.get(key) for r in rows]
        real = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v]
        best = worst = None
        if higher is not None and len(real) > 1 and max(real) - min(real) >= gap - 1e-9:  # 6.5 - 6.2 < 0.3 in floats
            hi, lo = max(real), min(real)
            best, worst = (fmt(hi), fmt(lo)) if higher else (fmt(lo), fmt(hi))
            if best == worst:  # equal as shown: no winner
                best = worst = None
        cells = []
        for v in values:
            ranked = v in real
            text = num(fmt(v)) if ranked else escape(str(v if v is not None and v == v else "–"))
            if ranked and best is not None and fmt(v) == best:
                cells.append(f'<td class="up">{text}<i class="cue" title="Best">▲</i></td>')
            elif ranked and worst is not None and fmt(v) == worst:
                cells.append(f'<td class="down">{text}<i class="cue" title="Worst">▼</i></td>')
            else:
                cells.append(f'<td>{text}</td>')
        body.append(f'<tr><th scope="row">{escape(label)}</th>{"".join(cells)}</tr>')
    return (f'<div class="cmp-wrap"><table class="cmp"><thead><tr><th></th>{head}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')
