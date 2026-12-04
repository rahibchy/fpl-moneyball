"""FPL Moneyball: which Fantasy Premier League players give the most expected points for the money,
from live FPL data. Layout and colours follow docs/design-principles.md."""
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from fpl import data, model, squad, ui

st.set_page_config(page_title="FPL Moneyball", page_icon="⚽", layout="wide", initial_sidebar_state="collapsed")

# Design tokens (docs/design-principles.md, section 2). One colour, one meaning.
BG, SURFACE, RAISED, BORDER, OUTLINE = "#1e0021", "#28002b", "#37003c", "#541e5d", "#87668a"
TEXT1, TEXT2, TEXT3 = "#ffffff", "#d7ccd8", "#af99b1"
FOCUS, GOOD, BAD, BAD_TEXT, DOUBT, REFERENCE = "#b47aff", "#00ff87", "#ff2882", "#ff8fbd", "#ffab1b", "#05f0ff"
POSITION_NAMES = {"GKP": "goalkeeper", "DEF": "defender", "MID": "midfielder", "FWD": "forward"}

st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600&family=Barlow+Condensed:wght@500;600;700&display=swap');
.stApp {{ background: {BG}; }}
.stApp, .stApp p, .stApp label, .stApp li, .stApp button {{ font-family: 'Barlow', 'Inter', system-ui, sans-serif; }}
.block-container {{ max-width: 1180px; padding-top: 0; padding-bottom: 48px; }}
header[data-testid="stHeader"] {{ background: transparent; height: 0; }}
.num {{ font-variant-numeric: tabular-nums; white-space: nowrap; }}
*:focus-visible {{ outline: 2px solid {FOCUS} !important; outline-offset: 2px; }}
/* Top bar: the one brand moment is FPL's cyan-to-lilac rule */
.topbar {{ display: flex; flex-wrap: wrap; gap: 6px 20px; align-items: baseline; padding: 20px 0 14px;
          border-bottom: 1px solid {BORDER}; margin-bottom: 8px; color: {TEXT2}; font-size: 15px; position: relative; }}
.topbar::before {{ content: ""; position: absolute; left: 0; right: 0; top: 0; height: 3px;
                  background: linear-gradient(90deg, {REFERENCE}, #953bff); }}
.topbar .brand {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 24px; color: {TEXT1};
                 letter-spacing: 0.2px; margin-right: auto; }}
.topbar b {{ color: {TEXT1}; font-weight: 600; }}
.topbar .left {{ color: {TEXT1}; }}
.topbar .fresh {{ color: {TEXT3}; font-size: 13px; }}
[data-testid="stHeaderActionElements"], h2.sec a {{ display: none !important; }}
h2.sec {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 600; font-size: 24px; line-height: 1.25;
         color: {TEXT1}; margin: 8px 0 4px; padding: 0; }}
p.sub {{ color: {TEXT2}; font-size: 15px; margin: 0 0 16px; max-width: 760px; }}
p.note {{ color: {TEXT3}; font-size: 13px; margin: 6px 0 0; }}
/* Player card */
details.pc {{ background: {RAISED}; border: 1px solid {BORDER}; border-radius: 12px; margin: 0 0 10px; max-width: 560px;
              container-type: inline-size; }}
@container (max-width: 470px) {{ .pc-unit {{ display: none; }} }}
.pc-meta {{ white-space: nowrap; }}
details.pc[open] {{ border-color: {OUTLINE}; }}
details.pc > summary {{ list-style: none; display: flex; gap: 14px; padding: 14px 16px 14px 12px; cursor: pointer;
                       border-radius: 12px; min-height: 44px; }}
details.pc > summary::-webkit-details-marker {{ display: none; }}
details.pc > summary:hover {{ background: #3e0544; }}
.pc-photo {{ width: 56px; height: 72px; object-fit: contain; object-position: bottom; flex: none;
            background: {SURFACE}; border-radius: 8px; align-self: flex-start; }}
.pc-main {{ flex: 1; min-width: 0; }}
.pc-top {{ display: flex; align-items: baseline; gap: 8px; }}
.pc-name {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 600; font-size: 22px; line-height: 26px; color: {TEXT1};
           white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.pc-head {{ margin-left: auto; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 32px; line-height: 30px;
           color: {TEXT1}; }}
.pc-head.pos {{ color: {GOOD}; }}
.pc-meta {{ display: flex; align-items: center; gap: 6px; color: {TEXT2}; font-size: 14px; margin-top: 2px; }}
.pc-meta .badge {{ width: 16px; height: 16px; }}
.pc-unit {{ margin-left: auto; color: {TEXT3}; font-size: 12px; white-space: nowrap; }}
.pc-stats {{ color: {TEXT2}; font-size: 14px; margin: 6px 0 10px; }}
.pc-stats .num {{ color: {TEXT1}; font-weight: 600; }}
.duty {{ color: {TEXT1}; border: 1px solid {OUTLINE}; border-radius: 4px; padding: 0 5px; font-size: 12px; white-space: nowrap; }}
.flag {{ font-size: 13px; font-weight: 600; border-radius: 4px; padding: 1px 6px; white-space: nowrap; }}
.flag.doubt {{ background: {DOUBT}; color: {BG}; }}
.flag.out {{ color: {BAD_TEXT}; border: 1px solid {BAD}; }}
.pc-detail {{ padding: 0 16px 16px 82px; color: {TEXT2}; font-size: 14px; }}
.pc-detail p {{ margin: 0 0 10px; font-size: 14px; }}
.pc-detail .news {{ color: {TEXT1}; border-left: 3px solid {DOUBT}; padding-left: 10px; }}
.dt-h {{ color: {TEXT3}; font-size: 12px; text-transform: uppercase; letter-spacing: 0.6px; margin: 12px 0 6px; }}
.bk-row {{ display: grid; grid-template-columns: 150px 1fr 40px; gap: 8px; align-items: center; font-size: 13px; line-height: 20px; }}
.bk-row .num {{ text-align: right; color: {TEXT1}; }}
.bk-bar {{ height: 6px; background: {SURFACE}; border-radius: 3px; overflow: hidden; }}
.bk-bar i {{ display: block; height: 100%; background: {TEXT2}; }}
.bk-bar i.neg {{ background: {BAD_TEXT}; }}
.fm-bars {{ display: flex; gap: 6px; align-items: flex-end; height: 64px; }}
.fm-col {{ display: flex; flex-direction: column; justify-content: flex-end; align-items: center; width: 28px; height: 100%; }}
.fm-col i {{ display: block; width: 100%; background: {TEXT2}; border-radius: 2px 2px 0 0; min-height: 2px; }}
.fm-col .num {{ font-size: 12px; color: {TEXT1}; }}
.fm-note {{ color: {TEXT3}; font-size: 12px; margin-top: 4px; }}
/* Fixture chips: green = easy, magenta = hard; solid = extreme, outlined = mild, plain = average */
.strip {{ display: flex; gap: 6px; flex-wrap: wrap; }}
.chip {{ display: inline-flex; flex-direction: column; align-items: center; justify-content: center; min-width: 50px;
        height: 40px; border-radius: 6px; font-size: 12px; line-height: 15px; color: {TEXT2}; box-sizing: border-box; }}
.chip b {{ font-size: 13px; font-weight: 600; letter-spacing: 0.3px; }}
.chip.d1 {{ background: {GOOD}; color: {BG}; }}
.chip.d2 {{ background: #2e2948; border: 2px solid {GOOD}; color: {GOOD}; }}
.chip.d3 {{ color: {TEXT2}; }}
.chip.d4 {{ background: #570647; border: 2px solid {BAD}; color: {BAD_TEXT}; }}
.chip.d5 {{ background: {BAD}; color: {BG}; }}
.chip.blank {{ color: {TEXT3}; border: 1px dashed {OUTLINE}; }}
/* Fixture ticker */
.tk-wrap {{ overflow-x: auto; }}
table.tk {{ border-collapse: collapse; width: 100%; min-width: 420px; }}
table.tk th, table.tk td {{ border: none; border-bottom: 1px solid {BORDER}; padding: 6px 4px; text-align: center;
                           color: {TEXT2}; font-size: 13px; font-weight: 500; }}
table.tk thead th {{ color: {TEXT3}; font-size: 12px; }}
table.tk thead th:first-child {{ text-align: left; }}
table.tk tbody th {{ text-align: left; color: {TEXT1}; font-family: 'Barlow Condensed', sans-serif; font-size: 16px;
                    font-weight: 600; white-space: nowrap; }}
table.tk tbody th .badge {{ vertical-align: -3px; margin-right: 6px; }}
table.tk .tk-cell {{ display: flex; gap: 4px; justify-content: center; }}
table.tk .chip {{ min-width: 46px; }}
table.tk td.avg {{ color: {TEXT1}; }}
/* Streamlit widgets with a white primary colour (white = interactive / selected) */
div[data-testid="stTabs"] button[role="tab"] p {{ font-family: 'Barlow Condensed', sans-serif; font-size: 18px; font-weight: 600; }}
div[data-testid="stTabs"] button[role="tab"][aria-selected="false"] p {{ color: {TEXT2}; }}
.footer {{ color: {TEXT3}; font-size: 13px; margin-top: 48px; padding-top: 18px; border-top: 1px solid {BORDER}; max-width: 860px; }}
.footer p {{ font-size: 13px; color: {TEXT3}; margin: 0 0 8px; }}
.footer a {{ color: {TEXT1}; }}
/* My team: a pitch in FPL's purple (not green: green means "in your favour" here) */
.team-head {{ display: flex; flex-wrap: wrap; gap: 4px 24px; align-items: baseline; margin: 4px 0 14px; }}
.team-head .tn {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 28px; color: {TEXT1}; }}
.team-head span {{ color: {TEXT2}; font-size: 14px; }}
.kpis {{ display: flex; flex-wrap: wrap; gap: 12px; margin: 0 0 18px; }}
.kpi {{ background: {RAISED}; border: 1px solid {BORDER}; border-radius: 10px; padding: 10px 14px; min-width: 130px; }}
.kpi b {{ display: block; font-family: 'Barlow Condensed', sans-serif; font-size: 28px; line-height: 32px; color: {TEXT1}; }}
.kpi b.pos {{ color: {GOOD}; }}
.kpi span {{ color: {TEXT3}; font-size: 12px; }}
.pitch {{ position: relative; border-radius: 12px; padding: 14px 4px 6px; border: 1px solid {BORDER}; overflow: hidden;
         background: repeating-linear-gradient(180deg, #2b0030 0 52px, #31003a 52px 104px); }}
.pitch-lines {{ position: absolute; inset: 8px; border: 1px solid rgba(255,255,255,0.13); border-radius: 4px; pointer-events: none; }}
.pitch-lines::before {{ content: ""; position: absolute; left: 0; right: 0; top: 50%; border-top: 1px solid rgba(255,255,255,0.13); }}
.pitch-lines::after {{ content: ""; position: absolute; left: 50%; top: 50%; width: 96px; height: 96px; margin: -48px 0 0 -48px;
                      border: 1px solid rgba(255,255,255,0.13); border-radius: 50%; }}
.pitch-row {{ position: relative; z-index: 1; display: flex; justify-content: center; gap: 6px; margin: 4px 0 12px; }}
.pt {{ width: 84px; text-align: center; }}
.pt-shirt {{ position: relative; height: 58px; }}
.pt-shirt img {{ height: 58px; width: auto; }}
.band {{ position: absolute; top: 0; right: 10px; width: 18px; height: 18px; border-radius: 50%; background: {TEXT1}; color: {BG};
        font-size: 11px; font-weight: 700; line-height: 18px; }}
.band.v {{ background: {BG}; color: {TEXT1}; box-shadow: inset 0 0 0 1px {TEXT1}; }}
.pt-flag {{ position: absolute; top: 0; left: 6px; font-size: 10px; font-weight: 700; padding: 0 4px; border-radius: 3px; line-height: 16px; }}
.pt-flag.doubt {{ background: {DOUBT}; color: {BG}; }}
.pt-flag.out {{ background: {BG}; color: {BAD_TEXT}; box-shadow: inset 0 0 0 1px {BAD}; }}
.pt-name {{ background: {RAISED}; color: {TEXT1}; font-family: 'Barlow Condensed', sans-serif; font-weight: 600; font-size: 14px;
           line-height: 20px; border-radius: 4px 4px 0 0; padding: 0 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.pt-pts {{ background: {BG}; color: {TEXT1}; font-weight: 600; font-size: 13px; line-height: 18px; }}
.pt-fix {{ background: {BG}; border-radius: 0 0 4px 4px; padding: 0 0 3px; line-height: 16px; }}
.pt.changed .pt-name {{ box-shadow: inset 0 0 0 2px {GOOD}; }}
.mf {{ display: inline-block; font-size: 11px; font-weight: 600; padding: 0 4px; border-radius: 3px; margin: 0 1px; color: {TEXT2}; white-space: nowrap; }}
.mf.d1 {{ background: {GOOD}; color: {BG}; }}
.mf.d2 {{ color: {GOOD}; box-shadow: inset 0 0 0 1px {GOOD}; }}
.mf.d4 {{ color: {BAD_TEXT}; box-shadow: inset 0 0 0 1px {BAD}; }}
.mf.d5 {{ background: {BAD}; color: {BG}; }}
.mf.blank {{ color: {TEXT3}; }}
.bench {{ margin-top: 10px; background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; padding: 8px 4px 0; }}
.bench-label {{ text-align: center; color: {TEXT3}; font-size: 12px; text-transform: uppercase; letter-spacing: 0.6px; }}
.advice {{ background: {RAISED}; border: 1px solid {BORDER}; border-radius: 12px; padding: 14px 16px; margin: 0 0 12px; }}
.advice .dt-h {{ margin-top: 0; }}
.advice p {{ margin: 0 0 4px; color: {TEXT2}; font-size: 15px; }}
.advice p b {{ color: {TEXT1}; }}
.advice .gain {{ color: {GOOD}; font-weight: 600; }}
.tr {{ display: grid; grid-template-columns: minmax(0,1fr) auto minmax(0,1fr) auto; gap: 8px 10px; align-items: center;
      background: {RAISED}; border: 1px solid {BORDER}; border-radius: 12px; padding: 12px 14px; margin: 0 0 10px; }}
.tr-p {{ display: flex; gap: 8px; align-items: center; min-width: 0; }}
.tr-p > div {{ min-width: 0; }}
.tr-p img {{ height: 40px; width: auto; flex: none; }}
.tr-p b {{ display: block; font-family: 'Barlow Condensed', sans-serif; font-weight: 600; font-size: 18px; line-height: 20px;
          color: {TEXT1}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.tr-label {{ display: block; font-size: 11px; text-transform: uppercase; letter-spacing: 0.6px; color: {TEXT3}; }}
.tr-meta {{ display: block; font-size: 12px; line-height: 16px; color: {TEXT2}; }}
.tr-meta .nw {{ white-space: nowrap; }}
.tr-arrow {{ color: {TEXT3}; font-size: 18px; }}
.tr-gain {{ text-align: right; }}
.tr-gain b {{ display: block; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 26px; line-height: 28px; color: {GOOD}; }}
.tr-gain span {{ font-size: 11px; color: {TEXT3}; white-space: nowrap; }}
.tr-foot {{ grid-column: 1 / -1; font-size: 13px; color: {TEXT2}; border-top: 1px solid {BORDER}; padding-top: 8px; }}
@media (max-width: 640px) {{
  .block-container {{ padding-left: 12px; padding-right: 12px; }}
  .pt {{ width: 66px; }}
  .pitch-row {{ gap: 2px; }}
  .pt-name {{ font-size: 12px; }}
  .tr {{ grid-template-columns: minmax(0,1fr) auto minmax(0,1fr); }}
  .tr-gain {{ grid-column: 1 / -1; text-align: left; display: flex; align-items: baseline; gap: 8px; }}
  .pc-detail {{ padding-left: 16px; }}
  .pc-unit {{ display: none; }}
  .bk-row {{ grid-template-columns: 120px 1fr 40px; }}
  .chip {{ min-width: 44px; }}
  h2.sec {{ font-size: 20px; }}
}}
</style>""", unsafe_allow_html=True)


# --- 1. DATA -----------------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner="Loading the latest FPL data...")
def load():
    """Fetch and score everything once an hour. The deadline countdown is computed outside this
    function, at render time, so it doesn't freeze for an hour."""
    static, fixtures = data.fetch_core()
    meta, teams, runs, players = model.build(static, fixtures)
    return meta, teams, runs, players, datetime.now(timezone.utc)


@st.cache_data(ttl=86400, show_spinner=False)
def photos(codes):
    return data.resolve_photos(list(codes))


@st.cache_data(ttl=3600, show_spinner=False)
def histories(ids):
    return data.fetch_histories(list(ids))


@st.cache_data(ttl=600, show_spinner="Loading your team...")
def fetch_team(team_id):
    return data.fetch_team(team_id)


try:
    meta, teams, runs, players, loaded_at = load()
except requests.RequestException as error:
    st.error(f"Couldn't reach the FPL API just now ({error.__class__.__name__}). Try again in a minute.")
    st.stop()

st.markdown(ui.deadline_bar(meta, loaded_at), unsafe_allow_html=True)

if meta["next_event"] is None or runs.empty:
    st.info("The season has finished. Projections return when next season's fixtures are published.")
    st.stop()
if not model.season_started(teams):
    st.info("Projections start after the first gameweek has been played: until then there's no data "
            "to project from.")
    st.stop()

FIRST = meta["next_event"]
EVENTS = [e for e in range(FIRST, FIRST + model.HORIZON) if e <= 38]
WINDOW = f"GW{EVENTS[0]}–{EVENTS[-1]}" if len(EVENTS) > 1 else f"GW{FIRST}"
N_GWS = {1: "the last gameweek", 2: "the next two gameweeks", 3: "the next three gameweeks",
         4: "the next four gameweeks"}.get(len(EVENTS), "the next five gameweeks")
short_names = dict(zip(teams["id"], teams["short_name"]))
team_codes = dict(zip(teams["id"], teams["code"]))
runs_by_team = {t: g.to_dict("records") for t, g in runs.groupby("team")}
all_players = players                       # your squad can still hold players who have left
players = players[players["status"] != "u"]  # left the club or on loan: never a transfer option


def cards(rows, headline, headline_label):
    """Render a list of player cards (photos and recent history fetched only for these players)."""
    rows = rows.to_dict("records")
    photo = photos(tuple(r["code"] for r in rows))
    hist = histories(tuple(r["id"] for r in rows))
    html = []
    for r in rows:
        strip = ui.fixture_strip(runs_by_team.get(r["team"], []), EVENTS, short_names)
        html.append(ui.player_card(r, photo.get(r["code"], data.PHOTO_PLACEHOLDER), data.badge_url(r["team_code"]),
                                   strip, headline(r), headline_label, hist.get(r["id"]), WINDOW))
    st.markdown("".join(html), unsafe_allow_html=True)


# A link with ?team= opens on My team. Fixed for the session: a changing default would reset the tabs.
st.session_state.setdefault("start_tab", "My team" if st.query_params.get("team") else "Transfers")
transfers, my_team, captain, fixtures_tab, everyone = st.tabs(
    ["Transfers", "My team", "Captain", "Fixtures", "All players"], default=st.session_state["start_tab"])

# --- 2. TRANSFERS ------------------------------------------------------------------------
with transfers:
    c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
    with c1:
        pos = st.segmented_control("Position", list(model.POSITIONS.values()), default="MID", key="pos",
                                   help="FPL transfers swap like for like, so compare one position at a time.")
    pos = pos or "MID"
    in_pos = players[players["position"] == pos]
    lo, hi = float(in_pos["price"].min()), float(in_pos["price"].max())
    with c2:
        # One remembered budget per position. Streamlit forgets a widget's state when the widget isn't
        # drawn, so the remembered value lives under a separate key and is copied into the slider.
        state = st.session_state
        saved = f"_budget_{pos}"
        budget = min(max(state.get(saved, hi), lo), hi)
        state["budget_slider"] = budget

        def remember_budget(key=saved):
            state[key] = state["budget_slider"]

        min_minutes = state.get("min_minutes", model.MIN_MINUTES_FOR_VALUE)
        with st.popover(f"Up to {ui.price(budget)} · {min_minutes}+ min · filters", width="stretch"):
            budget = st.slider("Most you can spend (£m)", lo, hi, step=0.1, key="budget_slider",
                               on_change=remember_budget,
                               help="Your bank plus the selling price of the player going out.")
            min_minutes = st.number_input("Minutes played at least", model.MIN_MINUTES_FOR_VALUE, 3420,
                                          min_minutes, step=90, key="min_minutes",
                                          help="Few minutes make per-90 numbers unreliable.")
            max_owned = st.slider("Owned by at most (%)", 1, 100, 100, key="max_owned",
                                  help="Lower it to find differentials for your mini-league.")
            fit_only = st.toggle("Only players fit for GW%d" % FIRST, value=True, key="fit_only")

    shown = in_pos[(in_pos["price"] <= budget + 1e-9) & (in_pos["minutes"] >= min_minutes)
                   & (in_pos["selected_by_percent"] <= max_owned) & in_pos["value"].notna()]
    if fit_only:
        shown = shown[shown["available"] >= 1]
    shown = shown.sort_values("value", ascending=False)

    if shown.empty:
        st.warning("No players match. Raise the budget, lower the minutes, or allow more ownership.")
    else:
        best = shown.iloc[0]
        st.markdown(f'<h2 class="sec">Best value {POSITION_NAMES[pos]}s for {ui.price(budget)} or less</h2>'
                    f'<p class="sub">Ranked by expected points over {N_GWS} ({WINDOW}) above what '
                    f'a {POSITION_NAMES[pos]} at that price usually gets. Top pick: {ui.escape(best["web_name"])}, '
                    f'{ui.signed(best["value"])} points above the line. Tap a card to see why.</p>',
                    unsafe_allow_html=True)
        left, right = st.columns([11, 9], gap="large")
        with left:
            cards(shown.head(5), lambda r: ui.signed(r["value"]), f"pts vs price, {WINDOW}")
        with right:
            top = shown.head(15).iloc[::-1]
            colour = np.where(top["value"] > 0, GOOD, OUTLINE)
            fig = go.Figure(go.Scatter(
                x=top["value"], y=[f"{n}  {ui.price(p)}" for n, p in zip(top["web_name"], top["price"])],
                mode="markers", marker=dict(size=12, color=colour, line=dict(width=0)),
                customdata=np.stack([top["xp_5"], top["value_fit"], top["team_short"]], axis=-1),
                hovertemplate="%{y} · %{customdata[2]}<br>%{customdata[0]:.1f} expected pts, "
                              "price predicts %{customdata[1]:.1f}<br>value %{x:+.1f}<extra></extra>"))
            fig.add_vline(x=0, line=dict(color=REFERENCE, width=2))
            fig.add_annotation(x=0, y=1.0, yref="paper", yanchor="bottom", text="what the price predicts",
                               showarrow=False, font=dict(color=REFERENCE, size=12), xanchor="left", xshift=4)
            fig.update_layout(
                height=len(top) * 28 + 70, margin=dict(l=8, r=16, t=28, b=36),
                paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, showlegend=False,
                font=dict(family="Barlow, Inter, sans-serif", color=TEXT2, size=13),
                xaxis=dict(title=dict(text=f"Expected points above the price line, {WINDOW}", font=dict(size=12, color=TEXT3)),
                           gridcolor=BORDER, zeroline=False, tickfont=dict(color=TEXT3), fixedrange=True),
                yaxis=dict(gridcolor=BORDER, tickfont=dict(color=TEXT1, size=13), fixedrange=True, automargin=True),
                hoverlabel=dict(bgcolor=RAISED, bordercolor=OUTLINE, font=dict(color=TEXT1, family="Barlow")),
            )
            st.markdown('<h2 class="sec" style="font-size:18px">How far ahead are they?</h2>', unsafe_allow_html=True)
            st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
            st.markdown(f'<p class="note">Top {len(top)} of {len(shown)} {POSITION_NAMES[pos]}s that match your filters. '
                        'These are model estimates, not guarantees, so treat players close together as a tie.</p>',
                        unsafe_allow_html=True)

# --- 3. MY TEAM --------------------------------------------------------------------------
def shirt(p):
    return data.shirt_url(p["team_code"], goalkeeper=p["position"] == "GKP")


def show_team(t):
    entry, picks = t["entry"], t["picks"]
    if not picks:
        st.info(f"FPL makes a new team's squad public after its first deadline, so check back after the "
                f"GW{FIRST} deadline.")
        return
    sq = squad.squad_table(picks["picks"], all_players, t["transfers"], t["history"], t["joined_prices"])
    bank = picks["entry_history"]["bank"] / 10
    by_id = sq.set_index("id")
    xi, bench = squad.best_xi(sq)
    cap, vice = squad.captain_pick(sq, xi)
    current_xi, current_cap = squad.current_lineup(sq)  # with FPL's auto-subs and vice-captain rule
    picked_cap = next(iter(sq.loc[sq["is_captain"], "id"]), None)
    best_pts = squad.projected_points(sq, xi, cap)
    current_pts = squad.projected_points(sq, current_xi, current_cap)
    bring_in, drop = squad.lineup_changes(sq, xi)
    diff = best_pts - current_pts

    rank = entry.get("summary_overall_rank")
    rank_text = ui.num(f"{rank:,}") if rank else "not ranked yet"
    st.markdown(
        f'<div class="team-head"><span class="tn">{ui.escape(entry.get("name", "Your team"))}</span>'
        f'<span>Overall rank {rank_text} · squad as picked for GW{t["event"]}</span></div>'
        '<div class="kpis">'
        f'<div class="kpi"><b class="num">{best_pts:.1f}</b><span>Expected pts GW{FIRST}, with the picks below</span></div>'
        f'<div class="kpi"><b class="num {"pos" if diff >= 0.05 else ""}">{ui.signed(diff)}</b>'
        f'<span>vs your GW{t["event"]} line-up and captain</span></div>'
        f'<div class="kpi"><b class="num">{ui.price(bank)}</b><span>In the bank</span></div>'
        f'<div class="kpi"><b class="num">{ui.price(sq["sell"].sum() + bank)}</b><span>Selling value plus bank</span></div>'
        '</div>', unsafe_allow_html=True)

    left, right = st.columns([10, 9], gap="large")
    with left:
        def tile(i):
            p = by_id.loc[i].to_dict()
            fixture = ui.mini_fixtures(runs_by_team.get(p["team"], []), FIRST, short_names)
            return ui.pitch_tile(p, shirt(p), fixture, captain=i == cap, vice=i == vice, changed=i in bring_in)

        rows = [[tile(i) for i in xi if by_id.at[i, "position"] == pos] for pos in ("GKP", "DEF", "MID", "FWD")]
        st.markdown(ui.pitch(rows, [tile(i) for i in bench]), unsafe_allow_html=True)
        st.markdown(f'<p class="note">The best XI and captain for GW{FIRST}. Numbers are expected points (doubled for '
                    'the captain); a green outline means start this player. Moves you have made for '
                    f'GW{FIRST} stay private until the deadline, so this is your GW{t["event"]} squad.'
                    + (f' Selling prices for players you have held since joining in GW{t["joined_event"]} use '
                       'that gameweek\'s price, so they can be £0.1m out.' if t["joined_event"] > 1 else '')
                    + '</p>', unsafe_allow_html=True)

    with right:
        def name(i):
            return ui.escape(by_id.at[i, "web_name"])

        def pts(i):
            return by_id.at[i, "xp_next"] if i is not None else 0.0

        if current_cap == cap:
            cap_text = f"<p><b>{name(cap)}</b> is already your captain: {pts(cap):.1f} expected points.</p>"
        else:
            if picked_cap is not None and picked_cap != current_cap:
                passes = f"to <b>{name(current_cap)}</b> ({pts(current_cap):.1f})" if current_cap else "to nobody"
                was = f"Your captain <b>{name(picked_cap)}</b> won't play, so the armband passes {passes}: "
            else:
                was = f"You had <b>{name(current_cap)}</b> ({pts(current_cap):.1f}): " if current_cap else ""
            cap_text = (f"<p>Captain <b>{name(cap)}</b>, {pts(cap):.1f} expected points; vice {name(vice)}.</p>"
                        f'<p>{was}<span class="gain">{ui.signed(pts(cap) - pts(current_cap))}</span> '
                        "points from the armband alone.</p>")
        if bring_in:
            line_text = (f"<p>Start <b>{', '.join(name(i) for i in bring_in)}</b>; bench "
                         f"<b>{', '.join(name(i) for i in drop)}</b>.</p>")
        else:
            line_text = "<p>Your starting XI is already the best one.</p>"
        st.markdown(f'<div class="advice"><div class="dt-h">Captain, GW{FIRST}</div>{cap_text}</div>'
                    f'<div class="advice"><div class="dt-h">Line-up, GW{FIRST}</div>{line_text}</div>',
                    unsafe_allow_html=True)

        st.markdown(f'<h2 class="sec" style="font-size:20px">Best transfers, {WINDOW}</h2>'
                    '<p class="sub" style="margin-bottom:8px">Alternatives, not a plan: each is the swap that adds the '
                    'most to your best XI and captain over the window. Selling prices come from your transfer '
                    'history (you keep half of any rise).</p>', unsafe_allow_html=True)
        free = st.segmented_control("Free transfers you have", [0, 1, 2, 3, 4, 5], default=1, key="free_transfers",
                                    help="FPL doesn't make this public, so set it here.")
        free = 1 if free is None else free
        options = squad.transfer_options(sq, players, bank)
        everyone_by_id = all_players.set_index("id")
        rows_html = []
        for o in options:
            out = by_id.loc[o["out"]].to_dict()
            inn = everyone_by_id.loc[o["in"]].to_dict()
            rows_html.append(ui.transfer_row(out, inn, o["gain"], o["bank_after"],
                                             squad.transfer_verdict(o["gain"], free), shirt(out), shirt(inn), WINDOW))
        st.markdown("".join(rows_html) or '<p class="sub">No transfer adds expected points to your best XI right '
                    "now: save the free transfer.</p>", unsafe_allow_html=True)


with my_team:
    st.markdown(f'<h2 class="sec">Your team, checked for GW{FIRST}</h2>'
                '<p class="sub">Enter your FPL team ID: the number in the address of your Points page, '
                'fantasy.premierleague.com/entry/<b>1234567</b>/event/…</p>', unsafe_allow_html=True)
    c1, _ = st.columns([2, 3])
    with c1:
        team_id = st.text_input("FPL team ID", value=st.query_params.get("team", ""), max_chars=10,
                                placeholder="e.g. 1234567", key="team_id").strip()
    if team_id and not (team_id.isascii() and team_id.isdigit()):
        st.warning("A team ID is a number, such as 1234567.")
    elif team_id:
        st.query_params["team"] = team_id  # so the page can be bookmarked with your team
        try:
            show_team(fetch_team(team_id))
        except data.TeamNotFound:
            st.warning(f"There's no FPL team with ID {team_id}. Check the number in your Points page address.")
        except requests.RequestException as error:
            st.error(f"Couldn't load that team from FPL just now ({error.__class__.__name__}). Try again in a minute.")
        except Exception:  # one unusual team must not take down the tabs below
            logging.getLogger(__name__).exception("My team failed for team %s", team_id)
            st.error("Something in this team's data didn't fit what the page expects, so it can't be shown. "
                     "The other tabs still work.")
    elif "team" in st.query_params:
        del st.query_params["team"]

# --- 4. CAPTAIN --------------------------------------------------------------------------
with captain:
    picks = players[(players["available"] >= 0.75) & (players["minutes"] >= model.MIN_MINUTES_FOR_VALUE)]
    picks = picks.sort_values("xp_next", ascending=False).head(6)
    doubles = runs[runs["event"] == FIRST].groupby("team").size()
    st.markdown(f'<h2 class="sec">Captain picks for GW{FIRST}</h2>'
                f'<p class="sub">Most expected points in GW{FIRST} alone, among players at least 75% likely to play. '
                'Your captain scores double, so a high-owned pick protects your rank and a low-owned one can gain on '
                'your rivals.</p>', unsafe_allow_html=True)
    if (doubles > 1).any():
        names = ", ".join(short_names[t] for t in doubles[doubles > 1].index)
        st.markdown(f'<p class="sub">Double gameweek for {ui.escape(names)}.</p>', unsafe_allow_html=True)
    left, _ = st.columns([11, 9])
    with left:
        cards(picks, lambda r: f"{r['xp_next']:.1f}", f"expected pts, GW{FIRST}")

# --- 5. FIXTURES -------------------------------------------------------------------------
with fixtures_tab:
    st.markdown(f'<h2 class="sec">Fixture run, {WINDOW}</h2>'
                '<p class="sub">Easiest run first. Difficulty is the opponent\'s strength from expected goals created '
                'and allowed, adjusted for home and away: 1 easiest, 5 hardest. It comes from this model, not from '
                'FPL\'s own rating.</p>', unsafe_allow_html=True)
    rows = []
    for t in teams.itertuples():
        tr = runs_by_team.get(t.id, [])
        avg = np.mean([f["difficulty"] for f in tr]) if tr else 0
        rows.append((t.short_name, data.badge_url(t.code), avg, len(tr),
                     ui.ticker_cells(tr, EVENTS, short_names)))
    rows.sort(key=lambda r: (r[2] - 0.5 * (r[3] - len(EVENTS)), r[0]))  # extra games make a run better
    st.markdown(ui.ticker([(s, b, a, c) for s, b, a, _, c in rows], EVENTS), unsafe_allow_html=True)

# --- 6. ALL PLAYERS ----------------------------------------------------------------------
with everyone:
    st.markdown('<h2 class="sec">Check any player</h2>'
                '<p class="sub">Every player with minutes this season. Search with the magnifier at the top right of '
                'the table; click a column to sort.</p>', unsafe_allow_html=True)
    table = players[players["minutes"] > 0].copy()
    table["badge"] = table["team_code"].map(data.badge_url)
    table["status_text"] = [("Fit" if s == "a" else f"{c:.0f}%" if s == "d" and c == c and c else "Out")
                            for s, c in zip(table["status"], table["chance_of_playing_next_round"])]
    table["next"] = [" ".join(f"{short_names[f['opponent']]}({'H' if f['home'] else 'A'}){f['difficulty']}"
                              for f in runs_by_team.get(t, [])) for t in table["team"]]
    table = table.sort_values("xp_5", ascending=False)
    st.dataframe(
        table[["badge", "web_name", "position", "price", "value", "xp_next", "xp_5", "xgi_90_raw",
               "selected_by_percent", "status_text", "minutes", "next"]],
        hide_index=True, height=560,
        column_config={
            "badge": st.column_config.ImageColumn("", width=36),
            "web_name": st.column_config.TextColumn("Player", pinned=True),
            "position": "Pos",
            "price": st.column_config.NumberColumn("Price", format="£%.1fm"),
            "value": st.column_config.NumberColumn("Value", format="%+.1f",
                                                   help=f"Expected points {WINDOW} above the price line for the position"),
            "xp_next": st.column_config.NumberColumn(f"Pts GW{FIRST}", format="%.1f"),
            "xp_5": st.column_config.NumberColumn(f"Pts {WINDOW}", format="%.1f"),
            "xgi_90_raw": st.column_config.NumberColumn("xGI/90", format="%.2f"),
            "selected_by_percent": st.column_config.NumberColumn("Owned", format="%.1f%%"),
            "status_text": "Status",
            "minutes": st.column_config.NumberColumn("Minutes", format="%d"),
            "next": st.column_config.TextColumn(f"Fixtures {WINDOW} (difficulty)", width="large"),
        },
    )

# --- 7. FOOTER ---------------------------------------------------------------------------
st.markdown(f"""<div class="footer">
<p><b>How it works.</b> Each team's attack is its players' expected goals (xG) per match and its defence the xG its
goalkeepers have faced. For every fixture in {WINDOW}, the model combines the two teams' strengths with home advantage, then
scores each player with FPL's own rules: playing time, goals, assists, clean sheets, goals conceded, defensive
contributions, saves and bonus. Per-90 rates are pulled towards the position average for players with few minutes.
<b>Value</b> is a player's expected points above a straight line fitted to price, separately for each position.</p>
<p>Data from the public Fantasy Premier League API, refreshed hourly. Expected minutes use season totals, so players back from
injury and new signings can be under-rated; check the card's last six gameweeks.</p>
<p>Unofficial fan project, not affiliated with or endorsed by the Premier League or Fantasy Premier League. Player
photos, club badges and data belong to their owners. Built by Rahib Mabsur Chowdhury ·
<a href="https://github.com/rahibchy/fpl-moneyball">Source on GitHub</a></p>
</div>""", unsafe_allow_html=True)
