"""FPL Moneyball: find undervalued Fantasy Premier League players from live FPL data."""
from datetime import datetime, timezone
from html import escape

import numpy as np
import pandas as pd
import plotly.express as px
import requests
import streamlit as st

API = "https://fantasy.premierleague.com/api"
HEADERS = {"User-Agent": "fpl-moneyball (github.com/rahibchy/fpl-moneyball)"}
POSITIONS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}

# Design tokens (Dovetail style: monochrome with one cornflower-blue accent)
ACCENT = "#6798ff"
INK, COAL, CARBON, STEEL, GRAPHITE = "#0a0a0a", "#141414", "#1e1e1e", "#313131", "#454545"
FOG, ASH, SNOW = "#7c7c7c", "#a7a7a7", "#ffffff"
SYMBOLS = {"GKP": "triangle-up", "DEF": "square", "MID": "circle", "FWD": "diamond"}

st.set_page_config(page_title="FPL Moneyball", page_icon="⚽", layout="wide")

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono&display=swap');
.stApp, .stMarkdown p, .stCaption, label {{ font-family: 'Inter', ui-sans-serif, system-ui, sans-serif; }}
.stApp {{
  background-color: {INK};
  background-image: linear-gradient({CARBON} 1px, transparent 1px), linear-gradient(90deg, {CARBON} 1px, transparent 1px);
  background-size: 48px 48px;
}}
.block-container {{ max-width: 1200px; padding-top: 48px; }}
section[data-testid="stSidebar"] {{ background: {COAL}; border-right: 1px solid {CARBON}; }}
.eyebrow {{ font-family: 'JetBrains Mono', ui-monospace, monospace; font-size: 12px; letter-spacing: 0.85px;
           text-transform: uppercase; color: {ASH}; margin: 0 0 16px 0; }}
.eyebrow .dot {{ display: inline-block; width: 6px; height: 6px; border-radius: 50%; background: {ACCENT};
                margin-right: 8px; vertical-align: middle; }}
.hero-title {{ font-size: 56px; line-height: 1.14; letter-spacing: -2.02px; font-weight: 600; color: {SNOW};
              margin: 0 0 16px 0; }}
.hero-sub {{ font-size: 16px; line-height: 1.5; letter-spacing: -0.19px; color: {ASH}; max-width: 720px; margin: 0; }}
.section {{ margin-top: 64px; }}
.section-title {{ font-size: 24px; line-height: 1.33; letter-spacing: -0.5px; font-weight: 600; color: {SNOW};
                 margin: 0 0 24px 0; }}
.cards {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 16px; }}
.card {{ background: {CARBON}; border-radius: 8px; padding: 24px; }}
.card .rank {{ font-family: 'JetBrains Mono', monospace; font-size: 12px; letter-spacing: 0.85px; color: {ACCENT}; }}
.card .name {{ font-size: 20px; letter-spacing: -0.42px; font-weight: 600; color: {SNOW}; margin: 8px 0 0 0; }}
.card .meta {{ font-size: 14px; color: {ASH}; margin: 4px 0 16px 0; }}
.card .value {{ font-size: 40px; line-height: 1.2; letter-spacing: -0.84px; font-weight: 600; color: {SNOW}; }}
.card .label {{ font-size: 14px; color: {ASH}; }}
.card .next {{ font-family: 'JetBrains Mono', monospace; font-size: 12px; color: {FOG}; margin-top: 16px;
               border-top: 1px solid {STEEL}; padding-top: 12px; }}
.note {{ font-size: 14px; color: {FOG}; margin-top: 8px; }}
.footer {{ font-size: 14px; color: {FOG}; margin-top: 64px; padding-top: 24px; border-top: 1px solid {CARBON}; }}
.footer a {{ color: {SNOW}; text-decoration: none; }}
@media (max-width: 900px) {{ .cards {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .hero-title {{ font-size: 40px; letter-spacing: -0.84px; }} }}
</style>
""", unsafe_allow_html=True)


# --- 1. DATA -----------------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner="Loading the latest FPL data...")
def load_data():
    """Players, teams, fixtures and the current gameweek from the public FPL API.
    Cached for one hour, so the app follows the season as gameweeks are played."""
    static = requests.get(f"{API}/bootstrap-static/", headers=HEADERS, timeout=30)
    static.raise_for_status()
    static = static.json()
    fixtures = requests.get(f"{API}/fixtures/", headers=HEADERS, timeout=30)
    fixtures.raise_for_status()
    fixtures = pd.DataFrame(fixtures.json())

    # Season and gameweek
    events = static["events"]
    current = next((e for e in events if e.get("is_current")), None)
    upcoming = next((e for e in events if e.get("is_next")), None)
    start_year = int(events[0]["deadline_time"][:4])
    season = f"{start_year}/{(start_year + 1) % 100:02d}"
    if current is None:
        gameweek = "Pre-season"
    else:
        gameweek = f"Gameweek {current['id']}" + ("" if current["finished"] else " in progress")

    # Teams
    teams = pd.DataFrame(static["teams"])
    team_name = dict(zip(teams.id, teams.name))
    team_short = dict(zip(teams.id, teams.short_name))

    # Next five unfinished fixtures per team, with FPL's difficulty rating (1 easiest, 5 hardest)
    schedule = {team_id: [] for team_id in teams.id}
    upcoming_fixtures = fixtures[~fixtures["finished"]].sort_values(["event", "kickoff_time"], na_position="last")
    for _, f in upcoming_fixtures.iterrows():
        schedule[f["team_h"]].append(f"{team_short.get(f['team_a'], '?')} (H, {f['team_h_difficulty']})")
        schedule[f["team_a"]].append(f"{team_short.get(f['team_h'], '?')} (A, {f['team_a_difficulty']})")
    next_five = {team_id: " · ".join(games[:5]) for team_id, games in schedule.items()}

    # Players
    p = pd.DataFrame(static["elements"])
    p["team_name"] = p["team"].map(team_name)
    p["next_5_fixtures"] = p["team"].map(next_five)
    p["position"] = p["element_type"].map(POSITIONS)
    p["price"] = p["now_cost"] / 10
    for col in ["minutes", "expected_goal_involvements"]:
        p[col] = pd.to_numeric(p[col], errors="coerce").fillna(0)
    p["xgi_per_90"] = np.where(p["minutes"] > 0, p["expected_goal_involvements"] / p["minutes"] * 90, 0.0)

    players = p[["web_name", "team_name", "position", "price", "minutes", "total_points",
                 "expected_goal_involvements", "xgi_per_90", "next_5_fixtures", "chance_of_playing_next_round"]]
    meta = {
        "season": season,
        "gameweek": gameweek,
        "next_deadline": upcoming["deadline_time"] if upcoming else None,
        "loaded_at": datetime.now(timezone.utc),
    }
    return players, meta


def add_value_score(df):
    """Value score = how far a player's xGI sits above the OLS trendline of xGI on price,
    fitted on the players currently shown. Positive = more output than the price predicts."""
    df = df.copy()
    if len(df) >= 3 and df["price"].nunique() > 1:
        slope, intercept = np.polyfit(df["price"], df["expected_goal_involvements"], 1)
        df["value_score"] = df["expected_goal_involvements"] - (slope * df["price"] + intercept)
    else:
        df["value_score"] = 0.0
    return df.sort_values("value_score", ascending=False)


# --- 2. HEADER ---------------------------------------------------------------------------
try:
    df, meta = load_data()
except requests.RequestException as error:
    st.error(f"Could not reach the FPL API right now ({error.__class__.__name__}). Please try again in a minute.")
    st.stop()

status = f"Season {meta['season']} · {meta['gameweek']} · updated {meta['loaded_at']:%d %b, %H:%M} UTC"
if meta["next_deadline"]:
    deadline = datetime.fromisoformat(meta["next_deadline"].replace("Z", "+00:00"))
    status += f" · next deadline {deadline:%a %d %b, %H:%M} UTC"

st.markdown(f"""
<p class="eyebrow"><span class="dot"></span>{escape(status)}</p>
<div class="hero-title">FPL Moneyball</div>
<p class="hero-sub">Finds Fantasy Premier League players who produce more expected goal involvement (xGI)
than their price suggests, with each player's next five fixtures and how hard they are.</p>
""", unsafe_allow_html=True)

# --- 3. FILTERS --------------------------------------------------------------------------
st.sidebar.markdown('<p class="eyebrow">Filters</p>', unsafe_allow_html=True)
selected_pos = st.sidebar.multiselect("Position", list(POSITIONS.values()), default=["MID", "FWD"])
min_p, max_p = float(df["price"].min()), float(df["price"].max())
price_range = st.sidebar.slider("Price (£m)", min_p, max_p, (max(min_p, 5.0), min(max_p, 12.0)), step=0.5)
min_mins = st.sidebar.number_input("Minimum minutes played", 0, 3500, 400, step=90,
                                   help="Filters out players with too few minutes for per-90 numbers to mean much.")
st.sidebar.caption("Value score = xGI above the trendline for the players shown. Data refreshes hourly.")

shown = df[df["position"].isin(selected_pos)
           & df["price"].between(*price_range)
           & (df["minutes"] >= min_mins)]

if shown.empty:
    st.warning("No players match these filters. Try lowering the minimum minutes or widening the price range.")
    st.stop()

shown = add_value_score(shown)
top = shown.head(5)

# --- 4. TOP VALUE PICKS ------------------------------------------------------------------
cards = []
for rank, (_, r) in enumerate(top.iterrows(), start=1):
    next_game = r["next_5_fixtures"].split(" · ")[0] if r["next_5_fixtures"] else "n/a"
    cards.append(f"""
<div class="card">
  <div class="rank">#{rank} · {escape(r['position'])}</div>
  <div class="name">{escape(r['web_name'])}</div>
  <div class="meta">{escape(r['team_name'])} · £{r['price']:.1f}m</div>
  <div class="value">+{r['value_score']:.2f}</div>
  <div class="label">xGI above price trend</div>
  <div class="next">NEXT · {escape(next_game)}</div>
</div>""")
st.markdown(f"""
<div class="section">
  <p class="eyebrow">Top value picks</p>
  <div class="section-title">Most output for the money right now</div>
  <div class="cards">{''.join(cards)}</div>
</div>""", unsafe_allow_html=True)

# --- 5. MARKET MAP -----------------------------------------------------------------------
st.markdown("""
<div class="section">
  <p class="eyebrow">Market map</p>
  <div class="section-title">Price vs expected goal involvement</div>
</div>""", unsafe_allow_html=True)

plot = shown.assign(group=np.where(shown.index.isin(top.index), "Top 5 value", "Other players"))
fig = px.scatter(
    plot, x="price", y="expected_goal_involvements", color="group", symbol="position", size="xgi_per_90",
    hover_name="web_name",
    hover_data={"team_name": True, "price": ":.1f", "expected_goal_involvements": ":.2f", "xgi_per_90": ":.2f",
                "value_score": ":+.2f", "next_5_fixtures": True, "group": False, "position": True},
    color_discrete_map={"Top 5 value": ACCENT, "Other players": FOG},
    symbol_map=SYMBOLS, category_orders={"group": ["Top 5 value", "Other players"]},
    trendline="ols", trendline_scope="overall", trendline_color_override=GRAPHITE,
    labels={"price": "Price (£m)", "expected_goal_involvements": "Total xGI", "team_name": "Team",
            "xgi_per_90": "xGI per 90", "value_score": "Value score", "next_5_fixtures": "Next 5",
            "position": "Position", "group": ""},
)
fig.update_traces(marker=dict(line=dict(width=0), opacity=0.9), selector=dict(mode="markers"))
# Stagger labels so neighbouring picks never overlap: alternate above/below and left/right
OFFSETS = [(0, -32), (-36, -54), (36, -32), (-36, 34), (36, 34)]
for (_, r), (ax, ay) in zip(top.sort_values("price").iterrows(), OFFSETS):
    fig.add_annotation(x=r["price"], y=r["expected_goal_involvements"], text=r["web_name"],
                       showarrow=True, arrowhead=0, arrowcolor=ACCENT, ax=ax, ay=ay,
                       font=dict(size=12, color=SNOW, family="Inter"))
fig.update_layout(
    height=600, paper_bgcolor=COAL, plot_bgcolor=COAL, margin=dict(l=56, r=24, t=24, b=48),
    font=dict(family="Inter, sans-serif", color=ASH, size=13),
    legend=dict(title_text="", orientation="h", itemsizing="constant", yanchor="bottom", y=1.02, x=0, font=dict(color=ASH)),
    xaxis=dict(gridcolor=CARBON, zerolinecolor=STEEL, linecolor=STEEL),
    yaxis=dict(gridcolor=CARBON, zerolinecolor=STEEL, linecolor=STEEL),
    hoverlabel=dict(bgcolor=CARBON, bordercolor=STEEL, font=dict(color=SNOW, family="Inter")),
)
st.plotly_chart(fig, width="stretch", theme=None)
st.markdown('<p class="note">Marker shape = position · size = xGI per 90 minutes · grey line = expected xGI for '
            'each price (OLS fit on the players shown). Blue players sit furthest above the line.</p>',
            unsafe_allow_html=True)

# --- 6. TABLE ----------------------------------------------------------------------------
st.markdown("""
<div class="section">
  <p class="eyebrow">All players</p>
  <div class="section-title">Every player shown, best value first</div>
</div>""", unsafe_allow_html=True)
st.dataframe(
    shown, hide_index=True,
    column_config={
        "web_name": "Player", "team_name": "Team", "position": "Pos",
        "price": st.column_config.NumberColumn("Price (£m)", format="%.1f"),
        "minutes": "Minutes", "total_points": "Points",
        "expected_goal_involvements": st.column_config.NumberColumn("xGI", format="%.2f"),
        "xgi_per_90": st.column_config.NumberColumn("xGI/90", format="%.2f"),
        "value_score": st.column_config.NumberColumn("Value score", format="%+.2f"),
        "next_5_fixtures": st.column_config.TextColumn("Next 5 fixtures (H/A, difficulty)", width="large"),
        "chance_of_playing_next_round": st.column_config.NumberColumn("Fit next round (%)"),
    },
)
st.markdown('<div class="footer">Data from the official Fantasy Premier League API, refreshed hourly. '
            'Built by Rahib Mabsur Chowdhury · <a href="https://github.com/rahibchy/fpl-moneyball">Source on GitHub</a>'
            '</div>', unsafe_allow_html=True)
