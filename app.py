"""FPL Moneyball: which Fantasy Premier League players give the most expected points for the money,
from live FPL data. Layout and colours follow docs/design-principles.md."""
import hashlib
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests
import streamlit as st

from fpl import backtest, charts, data, model, planner, scout, squad, ui

st.set_page_config(page_title="FPL Moneyball", page_icon="⚽", layout="wide", initial_sidebar_state="collapsed")

# Design tokens: fpl/theme.py (docs/design-principles.md, section 2). One colour, one meaning.
from fpl.theme import (ACCENT, BAD_FILL, BAD_MARK, BAD_TEXT, BAD_TINT, BORDER, BRAND, BRAND_DEEP, DIFFICULTY_CELL,
                       DOUBT_FILL, DOUBT_TEXT, FOCUS, GOOD_FILL, GOOD_MARK, GOOD_TEXT, GOOD_TINT, ON_BRAND,
                       ON_BRAND_MUTED, ON_FILL, OUTLINE, PAGE, RAISED, SHADOW, SURFACE, TEXT1, TEXT2, TEXT3)
POSITION_NAMES = {"GKP": "goalkeeper", "DEF": "defender", "MID": "midfielder", "FWD": "forward"}

st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600&family=Barlow+Condensed:wght@500;600;700&display=swap');
.stApp {{ background: {PAGE}; }}
.stApp, .stApp p, .stApp label, .stApp li, .stApp button {{ font-family: 'Barlow', 'Inter', system-ui, sans-serif; }}
.block-container {{ max-width: 1180px; padding-top: 0; padding-bottom: 48px; }}
header[data-testid="stHeader"] {{ background: transparent; height: 0; }}
.num {{ font-variant-numeric: tabular-nums; white-space: nowrap; }}
*:focus-visible {{ outline: 2px solid {FOCUS} !important; outline-offset: 2px; }}
/* Header band: PL purple, full width, with FPL's cyan-to-green rule underneath (decoration, not data) */
.topbar {{ display: flex; flex-wrap: wrap; gap: 12px 24px; align-items: center; padding: 34px 0 20px; margin: -16px 0 6px;
          background: {BRAND}; box-shadow: 0 0 0 100vmax {BRAND}; clip-path: inset(0 -100vmax); position: relative;
          color: {ON_BRAND_MUTED}; font-size: 14px; }}
[data-testid="stMain"] {{ overflow-x: hidden; }}
.topbar::after {{ content: ""; position: absolute; left: calc(50% - 50vw); width: 100vw; bottom: 0; height: 4px;
                 background: linear-gradient(90deg, {ACCENT[0]}, {ACCENT[1]}); }}
.topbar .brand {{ margin-right: auto; }}
[data-testid="stMainMenuButton"], [data-testid="stStatusWidget"] {{ background: {SURFACE}; border-radius: 16px;
                                                                    box-shadow: 0 0 0 1px {BORDER}; }}
.topbar .fresh {{ display: block; font-size: 13px; }}
.topbar .brand b {{ display: block; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 30px;
                   line-height: 32px; color: {ON_BRAND}; letter-spacing: 0.2px; }}
.topbar .brand span {{ font-size: 14px; }}
.topbar .dl {{ text-align: right; }}
.topbar .dl-label {{ display: block; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.8px; }}
.topbar .dl-left {{ display: block; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 30px;
                   line-height: 32px; color: {ON_BRAND}; }}
.topbar .dl-when {{ display: block; font-size: 13px; }}
[data-testid="stHeaderActionElements"], h2.sec a, h3.ch a {{ display: none !important; }}
h2.sec {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 26px; line-height: 1.2;
         color: {TEXT1}; margin: 10px 0 2px; padding: 0; }}
h3.kick {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 600; font-size: 14px; text-transform: uppercase;
          letter-spacing: 1px; color: {TEXT3}; margin: 26px 0 0; padding: 0 0 6px; border-bottom: 1px solid {BORDER}; }}
p.sub {{ color: {TEXT2}; font-size: 15px; margin: 0 0 14px; max-width: 760px; }}
p.note {{ color: {TEXT3}; font-size: 13px; margin: 6px 0 8px; }}
/* A heading's ? sits right after the heading text, not at the far edge of the column */
[data-testid="stMarkdown"] > div:has(> label [data-testid="stTooltipIcon"]) {{ justify-content: flex-start; align-items: center; gap: 2px; }}
[data-testid="stMarkdown"] > div:has(> label [data-testid="stTooltipIcon"]) > [data-testid="stMarkdownContainer"] {{ flex: 0 1 auto; width: auto; margin-bottom: 0; }}
[data-testid="stTooltipIcon"] svg {{ color: {TEXT3}; }}
[data-testid="stElementContainer"]:has(h2.sec) + [data-testid="stElementContainer"] p.sub {{ margin-top: -12px; }}
/* Player card */
details.pc {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; margin: 0 0 10px; max-width: 560px;
              container-type: inline-size; box-shadow: 0 1px 2px {SHADOW}; }}
@container (max-width: 470px) {{ .pc-unit {{ display: none; }} }}
.pc-meta {{ white-space: nowrap; }}
details.pc[open] {{ border-color: {OUTLINE}; }}
details.pc > summary {{ list-style: none; display: flex; gap: 14px; padding: 14px 16px 14px 12px; cursor: pointer;
                       border-radius: 12px; min-height: 44px; }}
details.pc > summary::-webkit-details-marker {{ display: none; }}
details.pc > summary:hover {{ background: {RAISED}; }}
.pc-photo {{ width: 56px; height: 72px; object-fit: contain; object-position: bottom; flex: none;
            background: {RAISED}; border-radius: 8px; align-self: flex-start; }}
.pc-main {{ flex: 1; min-width: 0; }}
.pc-top {{ display: flex; align-items: baseline; gap: 8px; }}
.pc-name {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 24px; line-height: 26px; color: {TEXT1};
           white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.pc-head {{ margin-left: auto; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 28px; line-height: 28px;
           color: {TEXT1}; }}
.pc-head.pos {{ color: {GOOD_TEXT}; }}
.pc-meta {{ display: flex; align-items: center; gap: 6px; color: {TEXT2}; font-size: 14px; margin-top: 2px; }}
.pc-meta .badge {{ width: 16px; height: 16px; }}
.pc-unit {{ margin-left: auto; color: {TEXT3}; font-size: 12px; white-space: nowrap; }}
.pc-stats {{ color: {TEXT2}; font-size: 14px; margin: 6px 0 10px; }}
.pc-stats .num {{ color: {TEXT1}; font-weight: 600; }}
.duty {{ color: {TEXT1}; border: 1px solid {OUTLINE}; border-radius: 4px; padding: 0 5px; font-size: 12px; white-space: nowrap; }}
.flag {{ font-size: 13px; font-weight: 600; border-radius: 4px; padding: 1px 6px; white-space: nowrap; }}
.flag.doubt {{ background: {DOUBT_FILL}; color: {ON_FILL}; }}
.flag.out {{ color: {BAD_TEXT}; border: 1px solid {BAD_FILL}; }}
.pc-detail {{ padding: 0 16px 16px 82px; color: {TEXT2}; font-size: 14px; }}
/* Small player card behind a name (pitch tiles, transfers, ranked lists): a sheet pinned to the bottom */
details.pop {{ display: inline-block; }}
/* Each pitch row is its own stacking layer, so lift the row whose card is open above the others */
.pitch-row:has(details.pop[open]) {{ z-index: 1000; }}
details.pop > summary {{ list-style: none; cursor: pointer; }}
details.pop > summary::-webkit-details-marker {{ display: none; }}
details.pop[open] > summary .pt-name {{ box-shadow: inset 0 0 0 2px {FOCUS}; }}
.tr details.pop > summary b {{ text-decoration: underline dotted {OUTLINE}; text-underline-offset: 3px; }}
.tr details.pop[open] > summary b {{ text-decoration-color: {TEXT1}; }}
.pop-card {{ position: fixed; z-index: 999990; left: 50%; bottom: 16px; transform: translateX(-50%);
            width: min(420px, calc(100vw - 24px)); text-align: left; cursor: default;
            box-shadow: 0 16px 48px rgba(55, 0, 60, 0.32); border-radius: 12px; }}
.pc-mini {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}
.pc-mini .pc-sum {{ display: flex; gap: 14px; padding: 14px 16px 12px 12px; }}
.pc-mini .news {{ color: {TEXT1}; border-left: 3px solid {DOUBT_FILL}; margin: 0 16px 12px; padding-left: 10px; font-size: 14px; }}
.pop-close {{ margin: 0; padding: 6px; text-align: center; font-size: 12px; color: {TEXT3}; background: {RAISED};
             border-radius: 0 0 12px 12px; position: relative; top: -8px; border: 1px solid {BORDER}; border-top: none; }}
.pc-detail p {{ margin: 0 0 10px; font-size: 14px; }}
.pc-detail .news {{ color: {TEXT1}; border-left: 3px solid {DOUBT_FILL}; padding-left: 10px; }}
.dt-h {{ color: {TEXT3}; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.6px; margin: 12px 0 6px; }}
.bk-row {{ display: grid; grid-template-columns: 150px 1fr 40px; gap: 8px; align-items: center; font-size: 13px; line-height: 20px; }}
.bk-row .num {{ text-align: right; color: {TEXT1}; }}
.bk-bar {{ height: 6px; background: {RAISED}; border-radius: 3px; overflow: hidden; }}
.bk-bar i {{ display: block; height: 100%; background: {TEXT1}; }}
.bk-bar i.neg {{ background: {BAD_MARK}; }}
.fm-bars {{ display: flex; gap: 6px; align-items: flex-end; height: 64px; }}
.fm-col {{ display: flex; flex-direction: column; justify-content: flex-end; align-items: center; width: 28px; height: 100%; }}
.fm-col i {{ display: block; width: 100%; background: {OUTLINE}; border-radius: 2px 2px 0 0; min-height: 2px; }}
.fm-col .num {{ font-size: 12px; color: {TEXT1}; }}
.fm-note {{ color: {TEXT3}; font-size: 12px; margin-top: 4px; }}
/* Fixture chips: green = easy, red = hard; solid = extreme, outlined = mild, plain = average */
.strip {{ display: flex; gap: 6px; flex-wrap: wrap; }}
.chip {{ display: inline-flex; flex-direction: column; align-items: center; justify-content: center; min-width: 50px;
        height: 40px; border-radius: 6px; font-size: 12px; line-height: 15px; color: {TEXT2}; box-sizing: border-box;
        border: 1px solid {BORDER}; }}
.chip b {{ font-size: 13px; font-weight: 600; letter-spacing: 0.3px; }}
.chip.d1 {{ background: {GOOD_FILL}; color: {ON_FILL}; border-color: {GOOD_FILL}; }}
.chip.d2 {{ background: {GOOD_TINT}; border: 2px solid {GOOD_MARK}; color: {GOOD_TEXT}; }}
.chip.d4 {{ background: {BAD_TINT}; border: 2px solid {BAD_FILL}; color: {BAD_TEXT}; }}
.chip.d5 {{ background: {BAD_FILL}; color: {ON_BRAND}; border-color: {BAD_FILL}; }}
.chip.blank {{ color: {TEXT3}; border: 1px dashed {OUTLINE}; }}
/* Fixture ticker */
.tk-wrap {{ overflow-x: auto; background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; padding: 4px 10px; }}
table.tk {{ border-collapse: collapse; width: 100%; min-width: 420px; }}
table.tk th, table.tk td {{ border: none; border-bottom: 1px solid {BORDER}; padding: 6px 4px; text-align: center;
                           color: {TEXT2}; font-size: 13px; font-weight: 500; }}
table.tk tr:last-child th, table.tk tr:last-child td {{ border-bottom: none; }}
table.tk thead th {{ color: {TEXT3}; font-size: 12px; }}
table.tk thead th:first-child {{ text-align: left; }}
table.tk tbody th {{ text-align: left; color: {TEXT1}; font-family: 'Barlow Condensed', sans-serif; font-size: 16px;
                    font-weight: 600; white-space: nowrap; }}
table.tk tbody th .badge {{ vertical-align: -3px; margin-right: 6px; }}
table.tk .tk-cell {{ display: flex; gap: 4px; justify-content: center; }}
table.tk .chip {{ min-width: 46px; }}
table.tk td.avg {{ color: {TEXT1}; font-weight: 600; }}
/* Tabs */
/* Streamlit 1.67 draws each tab as a div (data-testid stTab); its underline sits inside the tab, so the list can wrap */
div[data-testid="stTabs"] [data-testid="stTab"] p {{ font-family: 'Barlow Condensed', sans-serif; font-size: 18px; font-weight: 600; }}
div[data-testid="stTabs"] [data-testid="stTab"][aria-selected="false"] p {{ color: {TEXT2}; }}
div[data-testid="stTabs"] [data-testid="stTab"][aria-selected="true"] p {{ color: {TEXT1}; }}
.footer {{ color: {TEXT3}; font-size: 13px; margin-top: 12px; max-width: 860px; }}
.footer p {{ font-size: 13px; color: {TEXT3}; margin: 0 0 8px; }}
.footer a {{ color: {TEXT1}; }}
/* My team: a PL-purple pitch (not green: green means "in your favour" here) with white name tiles */
.team-head {{ display: flex; flex-wrap: wrap; gap: 4px 24px; align-items: baseline; margin: 4px 0 14px; }}
.team-head .tn {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 28px; color: {TEXT1}; }}
.team-head span {{ color: {TEXT2}; font-size: 14px; }}
.kpis {{ display: flex; flex-wrap: wrap; gap: 12px; margin: 0 0 18px; }}
.kpi {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; padding: 10px 14px; min-width: 130px;
       box-shadow: 0 1px 2px {SHADOW}; }}
.kpi b {{ display: block; font-family: 'Barlow Condensed', sans-serif; font-size: 28px; line-height: 32px; color: {TEXT1}; }}
.kpi b.pos {{ color: {GOOD_TEXT}; }}
.kpi span {{ display: block; color: {TEXT3}; font-size: 12px; line-height: 16px; }}
.chip-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin: 4px 0 10px; }}
.chip-w {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; padding: 8px 10px; display: flex;
  flex-direction: column; gap: 1px; min-width: 0; }}
.chip-w b {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 17px; color: {TEXT1}; }}
.chip-w span {{ font-size: 12px; color: {TEXT3}; }}
.chip-w em {{ font-style: normal; font-size: 13px; font-weight: 600; color: {TEXT2}; }}
.chip-w.left em {{ color: {GOOD_TEXT}; }}
.chip-w.used, .chip-w.missed, .chip-w.over {{ background: {RAISED}; }}
.chip-w.used em, .chip-w.missed em, .chip-w.over em {{ color: {TEXT3}; font-weight: 500; }}
.chip-w small {{ font-size: 12px; color: {TEXT2}; line-height: 1.35; margin-top: 2px; }}
.kpis.four {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }}
.pitch {{ position: relative; border-radius: 12px; padding: 14px 4px 6px; overflow: hidden;
         background: repeating-linear-gradient(180deg, {BRAND} 0 52px, #420849 52px 104px); }}
.pitch-lines {{ position: absolute; inset: 8px; border: 1px solid rgba(255,255,255,0.2); border-radius: 4px; pointer-events: none; }}
.pitch-lines::before {{ content: ""; position: absolute; left: 0; right: 0; top: 50%; border-top: 1px solid rgba(255,255,255,0.2); }}
.pitch-lines::after {{ content: ""; position: absolute; left: 50%; top: 50%; width: 96px; height: 96px; margin: -48px 0 0 -48px;
                      border: 1px solid rgba(255,255,255,0.2); border-radius: 50%; }}
.pitch-row {{ position: relative; z-index: 1; display: flex; justify-content: center; gap: 6px; margin: 4px 0 12px; }}
.pt {{ width: 84px; text-align: center; }}
.pt-shirt {{ position: relative; height: 58px; }}
.pt-shirt img {{ height: 58px; width: auto; }}
.band {{ position: absolute; top: 0; right: 10px; width: 18px; height: 18px; border-radius: 50%; background: {BRAND_DEEP};
        color: {ON_BRAND}; font-size: 11px; font-weight: 700; line-height: 18px; box-shadow: 0 0 0 2px {ON_BRAND}; }}
.band.v {{ background: {ON_BRAND}; color: {TEXT1}; box-shadow: 0 0 0 2px {BRAND_DEEP}; }}
.pt-flag {{ position: absolute; top: 0; left: 6px; font-size: 10px; font-weight: 700; padding: 0 4px; border-radius: 3px; line-height: 16px; }}
.pt-flag.doubt {{ background: {DOUBT_FILL}; color: {ON_FILL}; }}
.pt-flag.out {{ background: {SURFACE}; color: {BAD_TEXT}; box-shadow: inset 0 0 0 1px {BAD_FILL}; }}
.pt-name {{ background: {SURFACE}; color: {TEXT1}; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 14px;
           line-height: 20px; border-radius: 4px 4px 0 0; padding: 0 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.pt-pts {{ background: {RAISED}; color: {TEXT1}; font-weight: 600; font-size: 13px; line-height: 18px; }}
.pt-fix {{ background: {SURFACE}; border-radius: 0 0 4px 4px; padding: 1px 0 3px; line-height: 16px; }}
.pt.changed {{ border-radius: 5px; box-shadow: 0 0 0 3px {GOOD_FILL}; }}
.mf {{ display: inline-block; font-size: 11px; font-weight: 600; padding: 0 4px; border-radius: 3px; margin: 0 1px; color: {TEXT2}; white-space: nowrap;
       box-shadow: inset 0 0 0 1px {BORDER}; }}
.mf.d1 {{ background: {GOOD_FILL}; color: {ON_FILL}; box-shadow: none; }}
.mf.d2 {{ color: {GOOD_TEXT}; background: {GOOD_TINT}; box-shadow: inset 0 0 0 1px {GOOD_MARK}; }}
.mf.d4 {{ color: {BAD_TEXT}; background: {BAD_TINT}; box-shadow: inset 0 0 0 1px {BAD_FILL}; }}
.mf.d5 {{ background: {BAD_FILL}; color: {ON_BRAND}; box-shadow: none; }}
.mf.blank {{ color: {TEXT3}; box-shadow: none; }}
.pt-pts small {{ font-size: 10px; color: {TEXT3}; }}
.bench {{ margin-top: 10px; background: #e9e1eb; border-radius: 12px; padding: 8px 4px 0; }}
.bench-label {{ text-align: center; color: {TEXT2}; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.6px; }}
.advice {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; padding: 14px 16px; margin: 0 0 12px;
          box-shadow: 0 1px 2px {SHADOW}; }}
.advice .dt-h {{ margin-top: 0; }}
.advice-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 0 0 6px; }}
.advice-row .advice {{ margin: 0 0 12px; }}
.advice p {{ margin: 0 0 4px; color: {TEXT2}; font-size: 15px; }}
.advice p b {{ color: {TEXT1}; }}
.advice .gain {{ color: {GOOD_TEXT}; font-weight: 700; }}
.tr {{ display: grid; grid-template-columns: minmax(0,1fr) auto minmax(0,1fr) auto; gap: 8px 10px; align-items: center;
      background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; padding: 12px 14px; margin: 0 0 10px; }}
.tr-p {{ display: flex; gap: 8px; align-items: center; min-width: 0; }}
.tr-p > div {{ min-width: 0; }}
.tr-p > img {{ height: 40px; width: auto; flex: none; }}
.tr details.pop {{ display: block; }}
.tr-p > div > b, .tr-p > div > details.pop > summary > b {{ display: block; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 18px; line-height: 20px;
          color: {TEXT1}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.tr-label {{ display: block; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.6px; color: {TEXT3}; }}
.tr-meta {{ display: block; font-size: 12px; line-height: 16px; color: {TEXT2}; }}
.tr-meta .nw {{ white-space: nowrap; }}
.tr-arrow {{ color: {TEXT3}; font-size: 18px; }}
.tr-gain {{ text-align: right; }}
.tr-gain b {{ display: block; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 26px; line-height: 28px; color: {GOOD_TEXT}; }}
.tr-gain span {{ font-size: 11px; color: {TEXT3}; white-space: nowrap; }}
.tr-foot {{ grid-column: 1 / -1; font-size: 13px; color: {TEXT2}; border-top: 1px solid {BORDER}; padding-top: 8px; }}
/* My team, step by step: number, what to do and why, points added */
.step {{ display: grid; grid-template-columns: 28px minmax(0,1fr) auto; gap: 4px 12px; background: {SURFACE};
        border: 1px solid {BORDER}; border-radius: 12px; padding: 14px 16px 12px; margin: 0 0 10px; box-shadow: 0 1px 2px {SHADOW}; }}
.step-n {{ width: 28px; height: 28px; border-radius: 50%; background: {BRAND}; color: {ON_BRAND}; text-align: center;
          font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 17px; line-height: 28px; }}
.step-t {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 20px; line-height: 28px; color: {TEXT1}; }}
.step-b {{ grid-column: 2 / -1; }}
.step-b p {{ margin: 0 0 6px; color: {TEXT2}; font-size: 14px; }}
.step-b p b {{ color: {TEXT1}; }}
.step-g {{ white-space: nowrap; }}
.step-g b {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 26px; line-height: 28px; color: {GOOD_TEXT}; }}
.step-g span {{ margin-left: 5px; font-size: 12px; color: {TEXT3}; }}
.step .tr {{ grid-template-columns: minmax(0,1fr) auto minmax(0,1fr); border: none; box-shadow: none; padding: 0; margin: 6px 0 8px; }}
.step details.why > summary {{ cursor: pointer; color: {TEXT1}; font-size: 14px; font-weight: 600; min-height: 28px; }}
.fx {{ display: grid; grid-template-columns: auto minmax(0,1fr); gap: 4px 10px; font-size: 13px; color: {TEXT2}; align-items: center; }}
.fx .mf {{ margin: 1px; }}
.kpi-to {{ align-self: center; color: {TEXT3}; font-size: 20px; }}
/* Accuracy: a square per gameweek, and projected against scored */
.acc {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; padding: 18px 20px; margin: 0 0 8px; box-shadow: 0 1px 2px {SHADOW}; }}
.acc-n {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 56px; line-height: 56px; color: {TEXT1}; }}
.acc p {{ margin: 0 0 12px; font-size: 16px; color: {TEXT2}; }}
.wks {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.wk {{ width: 34px; text-align: center; font-size: 12px; color: {TEXT3}; }}
.wk i {{ display: block; font-style: normal; font-weight: 700; font-size: 15px; line-height: 30px; height: 30px; border-radius: 6px;
        background: {RAISED}; color: {TEXT2}; }}
.wk.won i {{ background: {GOOD_TINT}; color: {GOOD_TEXT}; }}
.pk {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; padding: 12px 16px; }}
.pk-row {{ display: grid; grid-template-columns: 150px minmax(0,1fr) 70px; gap: 12px; align-items: center; padding: 5px 0; font-size: 13px; color: {TEXT3}; }}
.pk-name {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.pk-name b {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 17px; color: {TEXT1}; }}
.pk-bar {{ position: relative; height: 16px; }}
.pk-bar i {{ display: block; height: 16px; border-radius: 0 4px 4px 0; background: {OUTLINE}; }}
.pk-bar i.hit {{ background: {GOOD_MARK}; }}
.pk-bar u {{ position: absolute; top: -3px; width: 3px; height: 22px; margin-left: -1px; background: {TEXT1}; box-shadow: 0 0 0 1px {SURFACE}; }}
.pk-num {{ text-align: right; white-space: nowrap; }}
.pk-num b {{ font-size: 15px; color: {TEXT1}; }}
/* Transfers: a ranked list. The name is the biggest text, then one number; fixtures are small chips */
.rk-list {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; overflow: hidden; box-shadow: 0 1px 2px {SHADOW}; }}
.rk-list > details.pop {{ display: block; border-bottom: 1px solid {BORDER}; }}
.rk-list > details.pop:last-child {{ border-bottom: none; }}
.rk {{ display: grid; grid-template-columns: 22px 30px minmax(0,1fr) auto; column-gap: 10px; align-items: center;
      padding: 9px 14px 9px 10px; min-height: 44px; }}
details.pop > summary .rk:hover {{ background: {RAISED}; }}
details.pop[open] > summary .rk {{ background: {RAISED}; box-shadow: inset 3px 0 0 {FOCUS}; }}
.rk-n {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 600; font-size: 16px; color: {TEXT3}; text-align: center; }}
.rk > img {{ height: 40px; width: auto; }}
.rk-main {{ min-width: 0; }}
.rk-name {{ display: flex; align-items: baseline; gap: 6px; min-width: 0; }}
.rk-name b {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 20px; line-height: 22px; color: {TEXT1};
             white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.rk-meta {{ display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; font-size: 13px; color: {TEXT2}; margin-top: 2px; }}
.rk-meta .mf {{ margin: 0; }}
.rk-num {{ text-align: right; }}
.rk-num b {{ display: block; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 24px; line-height: 26px; color: {TEXT1}; }}
.rk-num b.pos {{ color: {GOOD_TEXT}; }}
.rk-num > span {{ font-size: 11px; color: {TEXT3}; white-space: nowrap; }}
.rk-num .rk-note {{ display: block; font-size: 12px; color: {TEXT2}; margin-top: 1px; }}
/* Insights */
h3.ch {{ font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 21px; color: {TEXT1}; margin: 18px 0 0; padding: 0; }}
p.how {{ color: {TEXT2}; font-size: 14px; margin: -14px 0 8px; }}
div[data-testid="stPlotlyChart"] {{ border: 1px solid {BORDER}; border-radius: 12px; overflow: hidden; background: {SURFACE}; }}
/* Multiselect chips: raised, with purple text */
[data-testid="stMultiSelectTagsContainer"] > span > span {{ background: {RAISED} !important; box-shadow: inset 0 0 0 1px {BORDER}; }}
[data-testid="stMultiSelectTagsContainer"] span {{ color: {TEXT1} !important; }}
/* Head to head */
.cmp-wrap {{ overflow-x: auto; margin: 4px 0 12px; background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; padding: 4px 8px; }}
table.cmp {{ border-collapse: collapse; width: 100%; min-width: 360px; }}
table.cmp th, table.cmp td {{ border: none; border-bottom: 1px solid {BORDER}; padding: 7px 8px; text-align: center;
                             color: {TEXT2}; font-size: 14px; font-weight: 400; }}
table.cmp tr:last-child th, table.cmp tr:last-child td {{ border-bottom: none; }}
table.cmp thead th {{ vertical-align: bottom; border-bottom: 1px solid {OUTLINE}; }}
table.cmp thead img {{ display: block; margin: 0 auto 4px; height: 72px; width: auto; background: {RAISED}; border-radius: 8px; }}
table.cmp thead b {{ display: block; font-family: 'Barlow Condensed', sans-serif; font-weight: 700; font-size: 20px;
                    line-height: 22px; color: {TEXT1}; }}
table.cmp thead th > span {{ display: block; font-size: 12px; color: {TEXT3}; white-space: nowrap; }}
table.cmp .cmp-key {{ display: block; width: 28px; height: 4px; border-radius: 2px; margin: 0 auto 6px; }}
table.cmp tbody th {{ text-align: left; color: {TEXT3}; font-size: 13px; white-space: nowrap; }}
table.cmp td.up {{ color: {GOOD_TEXT}; font-weight: 700; background: {GOOD_TINT}; }}
table.cmp td.down {{ color: {BAD_TEXT}; background: {BAD_TINT}; }}
table.cmp td .cue {{ font-style: normal; font-size: 10px; margin-left: 5px; vertical-align: 1px; }}
@media (max-width: 640px) {{
  .chip-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .block-container {{ padding-left: 12px; padding-right: 12px; }}
  .topbar .brand b, .topbar .dl-left {{ font-size: 24px; line-height: 26px; }}
  .topbar .brand .tag {{ display: none; }}
  .topbar .dl {{ text-align: left; }}
  .topbar {{ padding-right: 44px; }}
  .advice-row {{ grid-template-columns: 1fr; gap: 0; }}
  .kpis {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }}
  .kpi {{ min-width: 0; }}
  .st-key-team_strength .textpoint {{ display: none; }}
  div[data-testid="stTabs"] [role="tablist"] {{ flex-wrap: wrap; column-gap: 12px; row-gap: 0; overflow-x: visible; }}
  div[data-testid="stTabs"] [data-testid="stTab"] p {{ font-size: 17px; }}
  .pt {{ width: 66px; }}
  .pitch-row {{ gap: 2px; }}
  .pt-name {{ font-size: 12px; }}
  .tr {{ grid-template-columns: minmax(0,1fr) auto minmax(0,1fr); }}
  .tr-gain {{ grid-column: 1 / -1; text-align: left; display: flex; align-items: baseline; gap: 8px; }}
  .pc-detail {{ padding-left: 16px; }}
  .pc-unit {{ display: none; }}
  .bk-row {{ grid-template-columns: 120px 1fr 40px; }}
  .chip {{ min-width: 44px; }}
  .rk {{ grid-template-columns: 18px 26px minmax(0,1fr) auto; column-gap: 8px; padding-right: 10px; }}
  h2.sec {{ font-size: 22px; }}
  .kpi-to {{ display: none; }}
  .step {{ padding: 12px 12px 10px; column-gap: 10px; }}
  .step-b {{ grid-column: 1 / -1; }}
  .step-b .bk-row {{ grid-template-columns: 112px 1fr 36px; }}
  .acc {{ padding: 14px; }}
  .wk {{ width: 29px; }}
  .pk {{ padding: 10px 12px; }}
  .pk-row {{ grid-template-columns: 116px minmax(0,1fr) 62px; gap: 8px; }}
  table.cmp {{ min-width: 0; }}
  table.cmp th, table.cmp td {{ padding: 7px 4px; }}
  table.cmp tbody th, table.cmp thead th > span {{ white-space: normal; }}
}}
</style>""", unsafe_allow_html=True)


# --- 1. DATA -----------------------------------------------------------------------------
@st.cache_resource
def live_core():
    return data.LiveCore()


def core():
    """The raw bootstrap-static and fixtures, once an hour (the replay needs them as they came). Shared by
    every visitor, so nothing may change them."""
    return live_core().get()


@st.cache_data(max_entries=2, show_spinner="Loading the latest FPL data...")
def load(fetched_at):
    """Score everything, once per fetch. The deadline countdown is computed outside this function, at
    render time, so it doesn't freeze for an hour."""
    static, fixtures = core()
    return model.build(static, fixtures)


def replay_key():
    """What the replay depends on: which gameweeks have finished, and whether FPL has confirmed each one's
    scores (bonus and corrections can land after a gameweek finishes). Past gameweeks don't change otherwise,
    so the replay is redone when this changes, not every hour."""
    return tuple((e["id"], bool(e.get("data_checked"))) for e in core()[0]["events"] if e.get("finished"))


# A week as a safety net; in practice a new finished or confirmed gameweek gives a new key first
@st.cache_data(ttl=7 * 24 * 3600, max_entries=2, show_spinner="Replaying the model on every gameweek since GW1...")
def track_record(key):
    """The model re-run before every finished gameweek, against what happened (fpl/backtest.py).
    key: replay_key(), so it is redone only when a gameweek finishes or its scores are confirmed. Returns (replay rows, per-gameweek scorecard,
    calibration, typical error, the per-gameweek stats it was scored on)."""
    static, fixtures = core()
    lives = data.fetch_live(backtest.finished_events(static))
    rep = backtest.replay(static, fixtures, lives)
    if not rep.empty:
        measured().update(backtest.tie_gaps(rep))  # carries its own source, e.g. "GW2–13"
    if rep.empty:
        return rep, pd.DataFrame(), pd.DataFrame(), float("nan"), backtest.live_frame(lives)
    return (rep, backtest.scorecard(rep, static), backtest.calibration(rep), backtest.typical_error(rep),
            backtest.live_frame(lives))


@st.cache_data(ttl=3600, show_spinner="Projecting the rest of the season...")
def season_projection(stamp):
    """Every player's expected points for each gameweek left (xp_gws), from today's numbers."""
    static, fixtures = core()
    meta, _, _, players_all = model.build(static, fixtures, horizon=39)
    return players_all[["id", "web_name", "position", "team", "minutes", "status", "xp_gws"]], meta["next_event"]


@st.cache_data(ttl=3600, show_spinner=False)
def haul_chances(stamp, ids, event):
    """{player id: chance of 10+ points in the gameweek}, simulated from the model's own pieces
    (model.simulate_points). stamp (the data time) refreshes it with the data."""
    _, _, runs_now, players_now = load(live_core().at)
    games = runs_now[runs_now["event"] == event]
    by_team = {t: g.to_dict("records") for t, g in games.groupby("team")}
    rows = players_now.set_index("id")
    return {i: model.haul_chance(rows.loc[i].to_dict(), by_team.get(rows.loc[i, "team"], []), seed=i) for i in ids}


@st.cache_data(ttl=600, show_spinner="Loading your season...")
def team_season(team_id, events):
    return data.fetch_team_picks(team_id, list(events))


@st.cache_data(ttl=86400, show_spinner=False)
def photos(codes):
    return data.resolve_photos(list(codes))


@st.cache_data(ttl=3600, show_spinner=False)
def histories(ids):
    return data.fetch_histories(list(ids))


@st.cache_data(ttl=600, show_spinner="Loading your team...")
def fetch_team(team_id):
    return data.fetch_team(team_id)


@st.cache_resource
def measured():
    """Numbers the replay measures (how close is too close to call), shared by every visitor on this
    server. Empty until the replay has run; fpl/backtest.py holds the values measured when it was written."""
    return {}


# --- Chart helpers (My team, Insights and Accuracy) ----------------------------------------------------
PLOT_CONFIG = {"displayModeBar": False, "responsive": True}


def chart_heading(title, how, help=None):
    """A chart's title (the finding or question), one line on how to read it, and the method behind a ?."""
    if help:  # the ? sits beside the title, so the caption is its own element (pulled up under the title)
        st.markdown(f'<h3 class="ch">{title}</h3>', unsafe_allow_html=True, help=help)
        st.markdown(f'<p class="how">{how}</p>', unsafe_allow_html=True)
    else:
        st.markdown(f'<h3 class="ch">{title}</h3><p class="how" style="margin-top:0">{how}</p>', unsafe_allow_html=True)


def plot(fig, empty, key=None):
    """A chart, or a line saying why there isn't one yet (early season, nothing to show). key: gives the
    chart a CSS class, st-key-<key>, for styles that apply to one chart only."""
    if fig is None:
        st.info(empty)
    else:
        st.plotly_chart(fig, width="stretch", theme=None, config=PLOT_CONFIG, key=key)


def table_view(df, columns, config):
    with st.expander("Show the numbers"):
        st.dataframe(df[columns], hide_index=True, column_config=config, width="stretch")


def show_accuracy():
    """Does the model get it right? Its projections for every past gameweek, made with only what was known
    before that deadline, against what happened."""
    st.markdown('<h2 class="sec">Does the model get it right?</h2><p class="sub">Before each past gameweek, the model is '
                're-run with only what was known at that deadline, then checked against what happened. GW1 is missing '
                'because no matches had been played.</p>', unsafe_allow_html=True)
    try:
        rep, card, cal, err, _ = track_record(replay_key())
    except requests.RequestException:
        st.info("Couldn't load past gameweeks from FPL just now, so the track record isn't shown. Try again in a "
                "minute.")
        return
    if card.empty:
        st.info("The track record starts once two gameweeks have been played.")
        return
    first, last = int(card["gw"].min()), int(card["gw"].max())
    weeks = []
    for w in card.itertuples():
        ours, rival = round(w.model_corr, 2), round(w.baseline_corr, 2)
        weeks.append((w.gw, "won" if ours > rival else "level" if ours == rival else "lost",
                      f"GW{w.gw}: this model {ours:.2f}, points per game {rival:.2f}"))
    wins, level = (sum(r == x for _, r, _ in weeks) for x in ("won", "level"))
    st.markdown(
        f'<div class="acc"><div class="acc-n num">{wins} of {len(card)}</div>'
        '<p>gameweeks where the model put players in a better order than their points per game so far'
        f'{f" ({level} level)" if level else ""}</p>{ui.week_strip(weeks)}</div>', unsafe_allow_html=True)
    with st.expander("How the order is scored, week by week"):
        st.markdown(f"Each week gets a rank correlation: 1 means the players finished in exactly the projected order, 0 "
                    f"means no better than chance. The model averages **{card['model_corr'].mean():.2f}**, points per "
                    f"game **{card['baseline_corr'].mean():.2f}**. Football is noisy, so even a good model scores well "
                    "below 1.", help="Spearman rank correlation between projected and actual points, over every player "
                                     "who had played before that gameweek. Points per game gets the same fitness rule "
                                     "and counts doubles too.")
        plot(charts.track_accuracy(card), "Not enough gameweeks yet.")

    c1, c2 = st.columns(2, gap="large")
    with c1:
        chart_heading("When it projects more, do players score more?",
                      f"Average points per gameweek, GW{first}–{last}, for players grouped by their projection.",
                      help="Past injury news isn't public, so a player who missed the previous gameweek counts as 50% "
                           "likely to play. Players who were in fact injured pull the higher groups down.")
        plot(charts.track_bands(cal), "Not enough gameweeks yet.")
        high = rep[rep["played_before"] & (rep["xp_next"] >= 5)]["actual"]
        if len(high) >= 30:
            st.markdown(f'<p class="note">One week is still a gamble. Of players projected 5 or more, '
                        f'{(high <= 2).mean():.0%} scored 2 or fewer and {(high >= 10).mean():.0%} scored 10 or more. '
                        f'Across each week\'s 60 highest projections, the average miss is {err:.1f} points.</p>',
                        unsafe_allow_html=True)
        table_view(cal, ["label", "projected", "actual", "players"],
                   {"label": "Projected", "projected": st.column_config.NumberColumn("Average projected", format="%.2f"),
                    "actual": st.column_config.NumberColumn("Average scored", format="%.2f"),
                    "players": st.column_config.NumberColumn("Player-gameweeks", format="%d")})
    with c2:
        chart_heading("Open any gameweek", "Its ten highest projections. The bar is what the player scored, green if it "
                                           "matched the projection; the dark line is the projection.")
        gw = st.selectbox("Gameweek", [int(g) for g in card["gw"][::-1]], format_func=lambda g: f"GW{g}", key="acc_gw",
                          label_visibility="collapsed")
        ten = rep[rep["gw"] == gw].nlargest(10, "xp_next")
        clubs = dict(zip(teams["id"], teams["short_name"]))
        st.markdown(ui.pick_bars([(p.web_name, clubs.get(p.team, ""), p.xp_next, p.actual) for p in ten.itertuples()])
                    + f'<p class="note">Together: {ten["xp_next"].sum():.0f} projected, {ten["actual"].sum():.0f} '
                      'scored.</p>', unsafe_allow_html=True)

    mine, crowd = 2 * card["captain_pts"].sum(), 2 * card["crowd_pts"].sum()
    chart_heading(f"Captains: {mine:.0f} points, against {crowd:.0f} for following the crowd",
                  "Each week, the model's top projection minus the player most managers captained. Purple: the model's "
                  "scored more; grey: the crowd's did; 0: level, usually the same player.",
                  help="Captain points count double here. The model's captain is its highest projection that gameweek, "
                       "from all players. The crowd's is FPL's most-captained player.")
    plot(charts.captain_weeks(card), "Not enough gameweeks yet.")
    table_view(card, ["gw", "captain", "captain_xp", "captain_pts", "crowd", "crowd_pts", "model_corr", "baseline_corr"],
               {"gw": st.column_config.NumberColumn("GW", format="%d"), "captain": "Model's captain",
                "captain_xp": st.column_config.NumberColumn("Projected", format="%.1f"),
                "captain_pts": st.column_config.NumberColumn("Scored", format="%d"),
                "crowd": "Most captained", "crowd_pts": st.column_config.NumberColumn("Scored", format="%d"),
                "model_corr": st.column_config.NumberColumn("Model rank corr.", format="%.2f"),
                "baseline_corr": st.column_config.NumberColumn("Points-per-game rank corr.", format="%.2f")})


try:
    with st.spinner("Loading the latest FPL data..."):
        core()
    fetched_at = live_core().at
    meta, teams, runs, players = load(fetched_at)
    loaded_at = datetime.fromtimestamp(fetched_at, timezone.utc)
except requests.RequestException as error:
    st.error(f"Couldn't reach the FPL API just now ({error.__class__.__name__}). Try again in a minute.")
    st.stop()

st.markdown(ui.deadline_bar(meta, loaded_at), unsafe_allow_html=True)
if live_core().failed:
    st.warning(f"FPL isn't answering right now, so this is its data from {loaded_at:%H:%M} UTC on {loaded_at:%d %B}.")

if meta["next_event"] is None or runs.empty:
    st.info("No more deadlines this season. Projections return when next season's fixtures are published.")
    show_accuracy()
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


def cards(rows, headline, headline_label, expanded=False):
    """Render a list of player cards (photos and recent history fetched only for these players)."""
    rows = rows.to_dict("records")
    photo = photos(tuple(r["code"] for r in rows))
    hist = histories(tuple(r["id"] for r in rows))
    html = []
    for r in rows:
        strip = ui.fixture_strip(runs_by_team.get(r["team"], []), EVENTS, short_names)
        html.append(ui.player_card(r, photo.get(r["code"], data.PHOTO_PLACEHOLDER), data.badge_url(r["team_code"]),
                                   strip, headline(r), headline_label, hist.get(r["id"]), WINDOW, expanded=expanded))
    st.markdown("".join(html), unsafe_allow_html=True)


def mini_cards(rows):
    """The small card for each player in rows (dicts), by id: shown when a name on the pitch is tapped."""
    photo = photos(tuple(r["code"] for r in rows))
    return {r["id"]: ui.player_card(r, photo.get(r["code"], data.PHOTO_PLACEHOLDER), data.badge_url(r["team_code"]),
                                    ui.fixture_strip(runs_by_team.get(r["team"], []), EVENTS, short_names),
                                    f"{r['xp_next']:.1f}", f"expected pts, GW{FIRST}", window=WINDOW, compact=True)
            for r in rows}


def card_closed():
    """Closing a player card gives the table a new key, which clears the clicked name, so clicking the
    same name again opens the card again. Ticked rows are carried over (see the table)."""
    st.session_state["ap_card_gen"] = st.session_state.get("ap_card_gen", 0) + 1


@st.dialog("Player card", width="small", on_dismiss=card_closed)
def player_dialog(player_id):
    """The full player card, opened from a name in All players, Compare or My team."""
    cards(all_players[all_players["id"] == player_id], lambda r: f"{r['xp_next']:.1f}", f"expected pts, GW{FIRST}",
          expanded=True)


# --- Your team, loaded once before the tabs (My team shows it; Transfers and Insights use it) ----------
def team_id_now():
    """The team ID in the box, or in the address on the first visit."""
    raw = st.session_state.get("team_id")
    return str(st.query_params.get("team", "") if raw is None else raw).strip()


TEAM_ID = team_id_now()
TEAM, TEAM_ERROR = None, None
if TEAM_ID and not (TEAM_ID.isascii() and TEAM_ID.isdigit()):
    TEAM_ERROR = "format"
elif TEAM_ID:
    try:
        TEAM = fetch_team(TEAM_ID)
    except data.TeamNotFound:
        TEAM_ERROR = "missing"
    except requests.RequestException as error:
        TEAM_ERROR = error.__class__.__name__
    except Exception:  # unusual data: report it on My team, keep every other tab working
        logging.getLogger(__name__).exception("Loading team %s failed", TEAM_ID)
        TEAM_ERROR = "unreadable"
MY_SQ, MY_BANK = None, 0.0  # your squad with selling prices, and your bank, when a team is loaded
if TEAM and TEAM["picks"]:
    try:
        MY_SQ = squad.squad_table(TEAM["picks"]["picks"], all_players, TEAM["transfers"], TEAM["history"],
                                  TEAM["joined_prices"])
        MY_BANK = TEAM["picks"]["entry_history"]["bank"] / 10
    except Exception:  # My team reports it; Transfers just works without the team
        logging.getLogger(__name__).exception("Squad table failed for team %s", TEAM_ID)
        MY_SQ = None


def clubs_to_sell_from(sq):
    """The clubs you own more than three players from, as text ("" if none)."""
    return " or ".join(short_names[c] for c in sorted(squad.clubs_over_limit(sq)))


def tie_rule():
    return {**backtest.TIE_DEFAULTS, **measured()}


# A link with ?team= opens on My team. Fixed for the session: a changing default would reset the tabs.
st.session_state.setdefault("start_tab", "My team" if st.query_params.get("team") else "Transfers")
transfers, my_team, insights, captain, fixtures_tab, everyone, compare, accuracy = st.tabs(
    ["Transfers", "My team", "Insights", "Captain", "Fixtures", "All players", "Compare", "Accuracy"],
    default=st.session_state["start_tab"],
    key="tab", bind="query-params")  # ?tab=Insights links straight to a tab

# --- 2. TRANSFERS ------------------------------------------------------------------------
def shirt(p):
    return data.shirt_url(p["team_code"], goalkeeper=p["position"] == "GKP")


TRANSFER_SORTS = {"xp_5": "Expected pts", "value": "Value"}
TOO_EARLY = "Rankings start after three gameweeks, once players can have 270 minutes to judge them on."
DIFFERENTIAL = 10  # % ownership below which a captain counts as a differential (the common FPL usage)
DIFFICULTY_SIDES = {"difficulty": "Everyone", "att_difficulty": "Attackers", "def_difficulty": "Defenders"}

with transfers:
    # One row of controls: position, budget, what to rank by, and the rarely changed filters behind a button
    state = st.session_state
    c1, c2, c3, c4 = st.columns([4, 4, 3, 2], vertical_alignment="bottom")
    with c1:
        pos = st.segmented_control("Position", list(model.POSITIONS.values()), default="MID", key="pos", required=True,
                                   help="FPL transfers swap like for like, so compare one position at a time.")
    pos = pos or "MID"
    in_pos = players[players["position"] == pos]
    lo, hi = float(in_pos["price"].min()), float(in_pos["price"].max())
    # One remembered budget per position. Streamlit forgets a widget's state when the widget isn't drawn
    # with the same bounds, so the remembered value lives under a separate key and is copied into the slider.
    owned = MY_SQ[MY_SQ["position"] == pos] if MY_SQ is not None else None
    weakest = owned.sort_values("xp_5").iloc[0] if owned is not None and len(owned) else None
    # With your team loaded, the budget starts at your bank plus what your lowest-projected player in the
    # position sells for; it is remembered per position and per team
    start_budget = round(MY_BANK + weakest["sell"], 1) if weakest is not None else hi
    saved = f"_budget_{pos}_{TEAM_ID if weakest is not None else ''}"
    state["budget_slider"] = min(max(state.get(saved, start_budget), lo), hi)

    def remember_budget(key=saved):
        state[key] = state["budget_slider"]

    with c2:
        budget = st.slider("Most you can spend", lo, hi, step=0.1, format="£%.1fm", key="budget_slider",
                           on_change=remember_budget,
                           help=(f"Starts at your bank ({ui.price(MY_BANK)}) plus what {weakest['web_name']}, your "
                                 f"lowest-projected {POSITION_NAMES[pos]}, sells for ({ui.price(weakest['sell'])})."
                                 if weakest is not None else
                                 "Your bank plus the selling price of the player going out. Enter your team ID "
                                 "in My team and this starts from your real budget."))
    with c3:
        t_sort = st.segmented_control("Rank by", list(TRANSFER_SORTS), format_func=TRANSFER_SORTS.get, default="xp_5",
                                      key="t_sort", required=True,
                                      help=f"Expected pts: the most points over {WINDOW} you can afford. Money you don't "
                                           "spend scores nothing, so this is the one for a single transfer. Value: "
                                           "points above what the price usually buys, for spreading a budget across "
                                           "a squad.")
    t_sort = t_sort or "xp_5"
    with c4:
        changed = ((state.get("min_minutes", model.MIN_MINUTES_FOR_VALUE) != model.MIN_MINUTES_FOR_VALUE)
                   + (state.get("max_owned", 100) != 100) + (not state.get("fit_only", True)))
        with st.popover("Filters" + (f" · {changed}" if changed else ""), icon=":material/tune:", width="stretch"):
            min_minutes = st.number_input("Minutes played at least", model.MIN_MINUTES_FOR_VALUE, 3420,
                                          model.MIN_MINUTES_FOR_VALUE, step=90, key="min_minutes",
                                          help="Few minutes make per-90 numbers unreliable.")
            max_owned = st.slider("Owned by at most (%)", 1, 100, 100, key="max_owned",
                                  help="Lower it to find differentials for your mini-league.")
            fit_only = st.toggle("Only players fit for GW%d" % FIRST, value=True, key="fit_only")

    shown = in_pos[(in_pos["price"] <= budget + 1e-9) & (in_pos["minutes"] >= min_minutes)
                   & (in_pos["selected_by_percent"] <= max_owned) & in_pos["value"].notna()]
    if fit_only:
        shown = shown[shown["available"] >= 1]
    if MY_SQ is not None:
        shown = shown[~shown["id"].isin(MY_SQ["id"])]  # you can't buy a player you own
    shown = shown.sort_values(t_sort, ascending=False)

    if shown.empty:
        st.warning(TOO_EARLY if players["minutes"].max() < model.MIN_MINUTES_FOR_VALUE else
                   "No players match. Raise the budget, lower the minutes, or allow more ownership.")
    else:
        by_value = t_sort == "value"
        title = f"Best value {POSITION_NAMES[pos]}s" if by_value else f"Best {POSITION_NAMES[pos]}s"
        st.markdown(f'<h2 class="sec">{title} for {ui.price(budget)} or less</h2>', unsafe_allow_html=True,
                    help=(f"**Expected points** are over {N_GWS} ({WINDOW}), from this model. "
                          f"**Value** is a player's expected points minus what a "
                          f"{POSITION_NAMES[pos]} at that price usually gets: the straight line through every "
                          f"{POSITION_NAMES[pos]}'s price and expected points. Above zero beats the price.\n\n"
                          "These are model estimates, not guarantees: a row marked = is too close to No. 1 to call, "
                          "going by how the model's past projections turned out (see Accuracy). "
                          "How the model works is at the bottom of the page."))
        st.markdown(f'<p class="sub">{len(shown)} {POSITION_NAMES[pos]}s match, ranked by '
                    f'{"expected points above the price line" if by_value else "expected points"}, {WINDOW}'
                    f'{", leaving out those you own" if MY_SQ is not None else ""}. '
                    'Tap a player for their card.</p>', unsafe_allow_html=True)
    if not shown.empty and transfers.open is not False:  # cards only while this tab is open
        def headline(r):
            return ui.signed(r["value"]) if by_value else f"{r['xp_5']:.1f}"
        label = "pts vs price" if by_value else f"pts {WINDOW}"
        names = dict(zip(all_players["id"], all_players["web_name"]))
        over_clubs = clubs_to_sell_from(MY_SQ) if MY_SQ is not None else ""

        def blocked(r):
            why = squad.swap_blocker(MY_SQ, r, MY_BANK)
            return {"budget": "over your budget", "over": f"sell one from {over_clubs} first"}.get(
                why, f"you have 3 from {r['team_short']}")

        def swap_note(r):
            """With your team loaded: who this player replaces and what the swap adds (as on My team)."""
            out, gain = squad.best_swap(MY_SQ, r, MY_BANK)
            if out is None:
                return blocked(r)
            return f"{ui.signed(gain)} for {names.get(out, '?')}"

        # Players too close to No. 1 to call, by the model's own replayed record
        ties = tie_rule()
        top_score = float(shown.iloc[0][t_sort])
        left, right = st.columns([10, 11], gap="large")
        with left:
            st.markdown('<h3 class="kick" style="margin-top:4px">Top pick</h3>', unsafe_allow_html=True)
            if MY_SQ is not None:
                out, gain = squad.best_swap(MY_SQ, shown.iloc[0], MY_BANK)
                st.markdown('<p class="note" style="margin:0 0 8px">'
                            + (f'Replacing <b>{ui.escape(names.get(out, "?"))}</b> adds <b>{ui.signed(gain)}</b> '
                               f'expected points to your squad over {WINDOW} (best XI and captain, as on My team).'
                               if out is not None else
                               "Over your budget: no sale in this position pays for him."
                               if (why := squad.swap_blocker(MY_SQ, shown.iloc[0], MY_BANK)) == "budget" else
                               f"You own more than 3 players from {over_clubs}, so FPL makes you sell one of them first."
                               if why == "over" else
                               f"You already have 3 players from {ui.escape(shown.iloc[0]['team_short'])}, the most "
                               "FPL allows, and none of them plays in this position.")
                            + '</p>', unsafe_allow_html=True)
            cards(shown.head(1), headline, f"{label}, {WINDOW}" if by_value else label, expanded=True)
        with right:
            rest = shown.iloc[1:10].to_dict("records")
            if rest:
                st.markdown('<h3 class="kick" style="margin-top:4px">Next best</h3>', unsafe_allow_html=True)
                small = mini_cards(rest)
                # The tie gap was measured on five-gameweek totals of expected points: it says nothing about
                # the value ranking, or about shorter windows at the end of the season
                judge = not by_value and len(EVENTS) == model.HORIZON
                level = [judge and top_score - float(r[t_sort]) < ties["window"] for r in rest]
                if any(level):
                    st.markdown(f'<p class="note" style="margin:0 0 6px"><b>=</b> level with No. 1: within '
                                f'{ties["window"]:g} pts over {WINDOW}. In the model\'s replay of this '
                                f'season ({ties["source"]}), pairs that close finished in the projected order only '
                                f'{ties["window_acc"]:.0%} of the time.</p>', unsafe_allow_html=True)
                rows = [ui.rank_row(n, r, shirt(r), headline(r), label,
                                    ui.run_chips(runs_by_team.get(r["team"], []), EVENTS, short_names), small[r["id"]],
                                    note=(swap_note(r) if MY_SQ is not None else
                                          f'{r["xp_5"]:.1f} pts' if by_value else f'value {ui.signed(r["value"])}'),
                                    level=lv)
                        for n, (r, lv) in enumerate(zip(rest, level), start=2)]
                st.markdown(f'<div class="rk-list">{"".join(rows)}</div>', unsafe_allow_html=True)
                more = len(shown) - 1 - len(rest)
                st.markdown('<p class="note">Fixtures: green easy, red hard; hover a chip for its difficulty.'
                            + (f' {more} more in All players.' if more > 0 else '') + '</p>', unsafe_allow_html=True)

# --- 3. MY TEAM --------------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner="Working out your best transfers...", max_entries=64)
def team_moves(team_id, stamp, event, steps, _sq, _bank):
    """The best single transfers, and the best path of `steps` transfers one after the other."""
    return squad.transfer_options(_sq, players, _bank), squad.transfer_path(_sq, players, _bank, steps)


def show_team(t):
    entry, picks = t["entry"], t["picks"]
    if not picks:
        st.info(f"FPL makes a new team's squad public after its first deadline, so check back after the "
                f"GW{FIRST} deadline.")
        return ()
    sq = squad.squad_table(picks["picks"], all_players, t["transfers"], t["history"], t["joined_prices"])
    bank = picks["entry_history"]["bank"] / 10
    by_id = sq.set_index("id")
    xi, bench = squad.best_xi(sq)
    cap, vice = squad.captain_pick(sq, xi)
    current_xi, current_cap = squad.current_lineup(  # with FPL's auto-subs and vice-captain rule
        sq, set(runs.loc[runs["event"] == FIRST, "team"]))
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
        f'<div class="kpi"><b class="num">{current_pts:.1f}</b><span>Expected pts GW{FIRST}, as it stands</span></div>'
        '<div class="kpi-to" aria-hidden="true">→</div>'
        f'<div class="kpi"><b class="num {"pos" if diff >= 0.05 else ""}">{best_pts:.1f}</b>'
        '<span>After steps 1 and 2, which are free</span></div>'
        f'<div class="kpi"><b class="num">{ui.price(bank)}</b><span>In the bank</span></div>'
        f'<div class="kpi"><b class="num">{ui.price(sq["sell"].sum() + bank)}</b><span>Selling value plus bank</span></div>'
        '</div>', unsafe_allow_html=True)

    def name(i):
        return ui.escape(by_id.at[i, "web_name"])

    def pts(i):
        return by_id.at[i, "xp_next"] if i is not None else 0.0

    def named(ids):
        return ", ".join(f"<b>{name(i)}</b> ({pts(i):.1f})" for i in ids)

    everyone_by_id = all_players.set_index("id")
    armband = pts(cap) - pts(current_cap)
    left, right = st.columns([10, 9], gap="large")
    with left:
        # Steps 1 and 2: the line-up, then the armband. Together they add up to the difference above.
        line_text = (f"<p>Start {named(bring_in)}.</p><p>Bench {named(drop)}.</p>" if bring_in else
                     "<p>Your starting XI is already the best one.</p>")
        if bring_in and set(xi) == set(current_xi):
            line_text += "<p>FPL's automatic substitutions would do this for you, so it adds no points.</p>"
        if picked_cap is not None and picked_cap != current_cap:
            passes = f"to <b>{name(current_cap)}</b> ({pts(current_cap):.1f})" if current_cap else "to nobody"
            cap_text = (f"<p>Your captain <b>{name(picked_cap)}</b> won't play, so the armband passes {passes}"
                        f"{': the same choice' if current_cap == cap else ''}.</p>")
        elif current_cap == cap:
            cap_text = f"<p><b>{name(cap)}</b> is already your captain.</p>"
        else:
            cap_text = f"<p>You had <b>{name(current_cap)}</b> ({pts(current_cap):.1f}).</p>" if current_cap else ""
        cap_text += (f"<p>Vice-captain: <b>{name(vice)}</b>. Your best three for the armband:</p>"
                     + ui.bar_list([(by_id.at[i, "web_name"], pts(i)) for i in sorted(xi, key=pts, reverse=True)[:3]]))
        st.markdown(ui.step(1, "Set the line-up" if bring_in else "Keep the line-up", line_text, diff - armband,
                            f"pts GW{FIRST} · free", todo=bool(bring_in))
                    + ui.step(2, f"Captain {by_id.at[cap, 'web_name']}", cap_text, armband, f"pts GW{FIRST} · free",
                              todo=picked_cap != cap),
                    unsafe_allow_html=True)

        st.markdown(f'<h2 class="sec" style="font-size:22px">Then transfers, {WINDOW}</h2>', unsafe_allow_html=True,
                    help="Each step is the single swap that adds the most to your best XI and captain over "
                         f"{WINDOW}, starting from the team the step before leaves you with. With no free transfer a "
                         "swap costs a 4-point hit, so it needs to gain well over 4 points to be worth it.")
        if over_clubs := clubs_to_sell_from(sq):
            st.markdown(f'<p class="sub" style="margin-bottom:8px">You own more than 3 players from {over_clubs}, so '
                        'FPL makes your next transfer sell one of them.</p>', unsafe_allow_html=True)
        free = st.segmented_control("Free transfers you have", [0, 1, 2, 3, 4, 5], default=1, key="free_transfers",
                                    help="FPL doesn't make this public, so set it here.")
        free = 1 if free is None else free
        options, path = team_moves(TEAM_ID, loaded_at, t["event"], max(2, free), sq, bank)
        bought = [everyone_by_id.loc[i].to_dict() | {"id": i} for i in {o["in"] for o in options + path}]
        small = mini_cards([by_id.loc[i].to_dict() | {"id": i} for i in by_id.index] + bought)

        def pair(o, before):
            """Both players of a swap, the sale with its selling price in the squad it leaves."""
            out = everyone_by_id.loc[o["out"]].to_dict() | {"sell": before.set_index("id").at[o["out"], "sell"]}
            return out, everyone_by_id.loc[o["in"]].to_dict()

        html, before = [], sq
        for k, o in enumerate(path):
            out, inn = pair(o, before)
            gap, note = inn["xp_5"] - out["xp_5"], ""
            if o["out"] not in squad.best_xi(before, "xp_5")[0] and gap - o["gain"] >= 0.5:
                note = f"Your team gains {o['gain']:.1f} of that, because {out['web_name']} isn't in your best XI."
            elif o["gain"] - gap >= 0.5:
                note = f"Your team gains more than that, because {inn['web_name']} would also be your best captain."
            why = ui.swap_reasons(out, inn, o["gain"], WINDOW,
                                  ui.run_chips(runs_by_team.get(out["team"], []), EVENTS, short_names),
                                  ui.run_chips(runs_by_team.get(inn["team"], []), EVENTS, short_names), note)
            verdict = squad.transfer_verdict(o["gain"], free - k)
            if k and verdict.startswith("Not worth"):
                verdict += " now: keep it for your next free transfer"
            before = o["squad"]
            html.append(ui.step(
                3 + k, "Best transfer" if k == 0 else "The best one after that",
                f'<div class="tr">{ui.swap_pair(out, inn, shirt(out), shirt(inn), (small[o["out"]], small[o["in"]]))}</div>'
                f'<p>{ui.escape(verdict)}. Leaves {ui.num(ui.price(o["bank_after"]))} in the bank.</p>'
                f'<details class="why"><summary>Why {ui.escape(inn["web_name"])}?</summary>{why}</details>',
                o["gain"], f"pts {WINDOW}"))
        if not html and players["minutes"].max() < model.MIN_MINUTES_FOR_VALUE:
            st.info(TOO_EARLY)
        else:
            st.markdown("".join(html) or '<p class="sub">No transfer adds expected points to your best XI right '
                        "now: save the free transfer.</p>", unsafe_allow_html=True)
        if options[1:]:
            with st.expander("Other single transfers"):
                st.markdown('<p class="sub" style="margin-bottom:8px">Each is instead of step 3, not on top of it.</p>'
                            + "".join(ui.transfer_row(*pair(o, sq), o["gain"], o["bank_after"],
                                                      squad.transfer_verdict(o["gain"], free),
                                                      shirt(everyone_by_id.loc[o["out"]]), shirt(everyone_by_id.loc[o["in"]]),
                                                      WINDOW, cards=(small[o["out"]], small[o["in"]]))
                                      for o in options[1:]), unsafe_allow_html=True)

    with right:
        # The team after each step: (squad, XI, bench, captain, vice, players to outline)
        on_bench = [i for i in sq["id"] if i not in current_xi]
        stages = {"Today": (sq, current_xi, on_bench, current_cap, None, set()),
                  "Steps 1–2": (sq, xi, bench, cap, vice, set(bring_in))}
        new = set()
        for k, o in enumerate(path):
            new = new | {o["in"]}
            after_xi, after_bench = squad.best_xi(o["squad"])
            stages[f"Step {3 + k}"] = (o["squad"], after_xi, after_bench, *squad.captain_pick(o["squad"], after_xi), new)
        stage = st.segmented_control("The team after", list(stages), default="Steps 1–2", key="team_stage",
                                     required=True) or "Steps 1–2"
        shown_sq, shown_xi, shown_bench, c, v, changed = stages.get(stage, stages["Steps 1–2"])
        shown = shown_sq.set_index("id")
        hits = max(0, len(changed) - free) if stage.startswith("Step ") else 0  # transfers beyond the free ones

        def tile(i):
            p = shown.loc[i].to_dict()
            fixture = ui.mini_fixtures(runs_by_team.get(p["team"], []), FIRST, short_names)
            return ui.pop(ui.pitch_tile(p, shirt(p), fixture, captain=i == c, vice=i == v, changed=i in changed),
                          small[i], group="pitch")

        rows = [[tile(i) for i in shown_xi if shown.at[i, "position"] == pos] for pos in ("GKP", "DEF", "MID", "FWD")]
        st.markdown(ui.pitch(rows, [tile(i) for i in shown_bench]), unsafe_allow_html=True)
        st.markdown(f'<p class="note">This team: {ui.num(f"{squad.projected_points(shown_sq, shown_xi, c):.1f}")} expected '
                    f'points in GW{FIRST}{f", minus {hits * squad.HIT} for {hits} extra transfer{'s' if hits > 1 else ''}" if hits else ""}. Each tile shows the player\'s own; ×2 marks the captain, whose points count '
                    'double. A green outline marks who comes in. Tap a player for their card. Moves you have made for '
                    f'GW{FIRST} stay private until the deadline, so this starts from your GW{t["event"]} squad.'
                    ' Selling prices come from your transfer history: you keep half of any rise.'
                    + (f' For players you have held since joining in GW{t["joined_event"]} they use '
                       'that gameweek\'s price, so they can be £0.1m out.' if t["joined_event"] > 1 else '')
                    + '</p>', unsafe_allow_html=True)
    if my_team.open is not False:
        show_season(t)
    return tuple(int(i) for i in sq["id"])


def show_season(t):
    """The team's season: overall rank, and per gameweek what the model's line-up and captain from the
    same squad would have scored against what the team scored."""
    try:
        rep, _, _, _, live = track_record(replay_key())
    except requests.RequestException:
        st.caption("Couldn't load past gameweeks from FPL just now, so your season isn't shown. Try again in a minute.")
        return
    done = set(backtest.finished_events(core()[0]))
    played = [h["event"] for h in t["history"].get("current", []) if h["event"] in done]
    if not played:
        return
    try:
        picks = team_season(int(t["entry"]["id"]), tuple(played))
    except requests.RequestException:
        st.caption("Couldn't load this team's past gameweeks from FPL just now.")
        return
    positions = dict(zip(all_players["id"], all_players["position"]))
    hist = backtest.team_history(picks, t["history"], rep, live, positions)
    if hist.empty:
        return
    judged = hist.dropna(subset=["model"])
    st.markdown(f'<h2 class="sec" style="font-size:22px;margin-top:18px">Your season, GW{played[0]}–{played[-1]}</h2>',
                unsafe_allow_html=True,
                help="Before every gameweek, the model is re-run with only what was known at that deadline "
                     "(see Accuracy). From the squad you actually had that week, it picks "
                     "its own XI and captain; both line-ups are then scored on what happened, with FPL's "
                     "auto-subs and the chip you played. Transfers and hits are not replayed. GW1 has no "
                     "projection: no matches had been played.")
    if len(judged):
        gap = judged["model"].sum() - judged["points"].sum()
        verdict = (f"your own line-ups and captains scored <b>{-gap:.0f} more</b>" if gap < 0 else
                   f"the model's would have scored <b>{gap:.0f} more</b>" if gap > 0 else "it's level")
        st.markdown(f'<p class="sub">From the squads you had in GW{int(judged["gw"].min())}–{int(judged["gw"].max())}, '
                    f'{verdict}: {judged["points"].sum():.0f} against the model\'s {judged["model"].sum():.0f}.</p>',
                    unsafe_allow_html=True)
    c1, c2 = st.columns(2, gap="large")
    with c1:
        chart_heading("Overall rank", "After each gameweek. Up is better.")
        plot(charts.season_rank(hist), "No rank yet.")
    with c2:
        chart_heading("Your line-ups against the model's",
                      "Same squad each week. Purple: the model's picks would have scored more; grey: yours did.")
        plot(charts.season_lineups(hist), "The comparison starts in GW2.")
    table_view(hist.assign(diff=hist["model"] - hist["points"]), ["gw", "points", "model", "diff", "overall_rank", "chip"],
               {"gw": st.column_config.NumberColumn("GW", format="%d"),
                "points": st.column_config.NumberColumn("You", format="%d"),
                "model": st.column_config.NumberColumn("Model's line-up", format="%d"),
                "diff": st.column_config.NumberColumn("Difference", format="%+d"),
                "overall_rank": st.column_config.NumberColumn("Overall rank", format="%d"), "chip": "Chip"})


MY_SQUAD = ()  # filled in when a team loads; Insights rings these players
with my_team:
    st.markdown(f'<h2 class="sec">Your team, checked for GW{FIRST}</h2>'
                '<p class="sub">Enter your FPL team ID: the number in the address of your Points page, '
                'fantasy.premierleague.com/entry/<b>1234567</b>/event/…</p>', unsafe_allow_html=True)
    c1, _ = st.columns([2, 3])
    with c1:
        team_id = st.text_input("FPL team ID", value=st.query_params.get("team", ""), max_chars=10,
                                placeholder="e.g. 1234567", key="team_id").strip()
    if TEAM_ERROR == "format":
        st.warning("A team ID is a number, such as 1234567.")
        if "team" in st.query_params:
            del st.query_params["team"]
    elif TEAM_ERROR == "missing":
        st.warning(f"There's no FPL team with ID {TEAM_ID}. Check the number in your Points page address.")
        if "team" in st.query_params:
            del st.query_params["team"]  # so a reload or a shared link doesn't open on the same error
    elif TEAM_ERROR == "unreadable":
        st.error("Something in this team's data didn't fit the page. The other tabs still work.")
    elif TEAM_ERROR:
        st.error(f"Couldn't load that team from FPL just now ({TEAM_ERROR}). Try again in a minute.")
    elif TEAM:
        st.query_params["team"] = TEAM_ID  # so the page can be bookmarked with your team
        try:
            MY_SQUAD = show_team(TEAM)
        except Exception:  # one unusual team must not take down the tabs below
            logging.getLogger(__name__).exception("My team failed for team %s", TEAM_ID)
            st.error("Something in this team's data didn't fit what the page expects, so it can't be shown. "
                     "The other tabs still work.")
    elif "team" in st.query_params:
        del st.query_params["team"]

# --- 4. INSIGHTS -------------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner=False, max_entries=16)
def position_figures(pos, stamp):
    """Value and ownership maps for one position. stamp (the data time) refreshes the cache hourly."""
    in_pos = players[players["position"] == pos]
    return charts.value_map(in_pos, WINDOW), charts.ownership_map(in_pos, WINDOW)


@st.cache_data(ttl=3600, show_spinner=False, max_entries=4)
def league_figures(stamp):
    return (charts.finishing(players), charts.market(players),
            charts.team_strength(teams, data.badge_url))


with insights:
    st.markdown(f'<h2 class="sec">Insights, {WINDOW}</h2>'
                '<p class="sub">Hover or tap a point for details. Every chart has its numbers underneath.</p>',
                unsafe_allow_html=True)
    st.markdown('<h3 class="kick" style="margin-top:8px">Players, by position</h3>', unsafe_allow_html=True)
    ipos = st.segmented_control("Position", list(model.POSITIONS.values()), default="MID", key="ins_pos",
                                required=True, label_visibility="collapsed") or "MID"
    # Streamlit reruns every tab on any click; the charts are only drawn while this tab is open
    if insights.open is not False:
        mine = MY_SQUAD
        value_fig, own_fig = position_figures(ipos, loaded_at)
        in_pos = players[players["position"] == ipos]
        if mine:
            value_fig = value_fig and charts.ring_squad(value_fig, in_pos, mine, WINDOW)
            own_fig = own_fig and charts.ring_squad(own_fig, in_pos, mine, WINDOW, x="selected_by_percent")
        name_cfg = {"web_name": st.column_config.TextColumn("Player", pinned=True), "team_short": "Club",
                    "price": st.column_config.NumberColumn("Price", format="£%.1fm"),
                    "xp_5": st.column_config.NumberColumn(f"Pts {WINDOW}", format="%.1f")}
        plural = f"{POSITION_NAMES[ipos]}s"

        # Each title says what the chart found; the question it answers is the fallback while it is empty
        v = in_pos[in_pos["value"].notna()].sort_values("value", ascending=False)
        o = in_pos[in_pos["minutes"] >= 270].sort_values("xp_5", ascending=False)
        rare = o[(o["selected_by_percent"] < DIFFERENTIAL) & (o["xp_5"] >= o["xp_5"].quantile(0.8))]
        c1, c2 = st.columns(2, gap="large")
        with c1:
            chart_heading(f"{ui.escape(v['web_name'].iloc[0])} is the best value {POSITION_NAMES[ipos]}: "
                          f"{v['value'].iloc[0]:.1f} points more than the price buys" if len(v) else "Who's worth the money?",
                          f"The further above the teal line, the better the value. Green: the five best {plural}."
                          + (" Ringed: your squad." if mine else ""),
                          help=f"Each dot is a {POSITION_NAMES[ipos]}: price across, expected points over {WINDOW} up. "
                               "The teal line is what the price usually buys, fitted through every player in the "
                               "position. A dot's height above the line is its **value** score.")
            plot(value_fig, f"Value scores need {model.MIN_MINUTES_FOR_VALUE} minutes, so this chart fills in after "
                            "the first few gameweeks.")
            table_view(v, ["web_name", "team_short", "price", "xp_5", "value"],
                       {**name_cfg, "value": st.column_config.NumberColumn("Above the line", format="%+.1f")})
        with c2:
            chart_heading(f"Only {rare['selected_by_percent'].iloc[0]:.1f}% own {ui.escape(rare['web_name'].iloc[0])}, "
                          f"projected {rare['xp_5'].iloc[0]:.1f} points" if len(rare) else "Differentials and traps",
                          "Green: top scorers few managers own. Red: widely owned, outside the top fifth."
                          + (" Ringed: your squad." if mine else ""),
                          help="Expected points against how many managers own the player (log scale), for players "
                               "with 270+ minutes. A differential can gain you ground in a mini-league; a trap costs "
                               "you if you own it. The lines mark 10% ownership and the top fifth for expected "
                               "points. Purple: the template, owned and scoring.")
            plot(own_fig, "Not enough minutes played yet to judge anyone here.")
            table_view(o, ["web_name", "team_short", "price", "xp_5", "selected_by_percent"],
                       {**name_cfg, "selected_by_percent": st.column_config.NumberColumn("Owned", format="%.1f%%")})

        st.markdown('<h3 class="kick">The league</h3>', unsafe_allow_html=True)
        finish_fig, market_fig, team_fig = league_figures(loaded_at)
        if mine:
            finish_fig, market_fig = (fig and charts.mark_squad(fig, mine) for fig in (finish_fig, market_fig))
        marked = " <b>●</b> marks your players." if mine else ""
        f = players[(players["minutes"] >= 450)].assign(
            diff=lambda d: d["goals_scored"] - d["expected_goals"].astype(float)).sort_values("diff")
        m = players.assign(net=players["transfers_in_event"] - players["transfers_out_event"]).sort_values("net")
        c3, c4 = st.columns(2, gap="large")
        with c3:
            chart_heading(f"{ui.escape(f['web_name'].iloc[-1])} has scored {f['diff'].iloc[-1]:.1f} more goals than the "
                          "chances suggest" if len(f) and f["diff"].iloc[-1] >= 0.05 else "Who's beating their chances?",
                          "Goals minus expected goals (xG) this season, all positions, 450+ minutes." + marked,
                          help="Finishing tends to even out over a season: players scoring far more than their xG "
                               "often cool off, and those scoring far less often pick up. Elite finishers can keep "
                               "a small edge. Neither side is good or bad by itself, so the bars are not green or red.")
            plot(finish_fig, "No one has played 450 minutes yet.")
            table_view(f, ["web_name", "team_short", "goals_scored", "expected_goals", "diff"],
                       {**name_cfg, "goals_scored": "Goals", "expected_goals": st.column_config.NumberColumn("xG", format="%.1f"),
                        "diff": st.column_config.NumberColumn("Goals − xG", format="%+.1f")})
        with c4:
            chart_heading(f"{ui.escape(m['web_name'].iloc[-1])} is the most bought before GW{FIRST}"
                          if len(m) and m["net"].iloc[-1] > 0 else f"The market before GW{FIRST}",
                          "Net transfers this gameweek: who managers buy and sell." + marked,
                          help="Big moves often come before a price change. Popular isn't the same as good, so "
                               "check the value map too.")
            plot(market_fig, "No transfers recorded for this gameweek yet.")
            table_view(m, ["web_name", "team_short", "price", "transfers_in_event", "transfers_out_event", "net"],
                       {**name_cfg, "transfers_in_event": st.column_config.NumberColumn("In", format="%d"),
                        "transfers_out_event": st.column_config.NumberColumn("Out", format="%d"),
                        "net": st.column_config.NumberColumn("Net", format="%+d")})

        best_attack = teams.loc[teams["xg_for"].idxmax(), "name"]
        best_defence = teams.loc[teams["xg_against"].idxmin(), "name"]
        chart_heading(f"{ui.escape(best_attack)} create the most and concede the least" if best_attack == best_defence else
                      f"{ui.escape(best_attack)} create the most, {ui.escape(best_defence)} concede the least",
                      "Right: more chances created. Up: fewer conceded. The teal cross is the "
                      "league average.",
                      help="Expected goals per match this season, for and against: the numbers behind fixture "
                           "difficulty. Top right is strong at both ends.")
        plot(team_fig, "No matches played yet.", key="team_strength")
        table_view(teams.sort_values("xg_for", ascending=False), ["name", "xg_for", "xg_against"],
                   {"name": "Club", "xg_for": st.column_config.NumberColumn("xG per match", format="%.2f"),
                    "xg_against": st.column_config.NumberColumn("xG conceded per match", format="%.2f")})

# --- 5. CAPTAIN --------------------------------------------------------------------------
with captain:
    pool = players[(players["available"] >= 0.75) & (players["minutes"] >= model.MIN_MINUTES_FOR_VALUE)]
    pool = pool.sort_values("xp_next", ascending=False).reset_index(drop=True)
    top = pool.head(1)
    # The rest split by ownership: a widely owned captain protects your rank (most rivals have him too); a
    # rarely owned one is how you gain on them, and the risk if he blanks is yours alone
    rest = pool.iloc[1:]
    owned = pd.to_numeric(rest["selected_by_percent"], errors="coerce").fillna(0)
    safe, diffs = rest[owned >= DIFFERENTIAL].head(4), rest[owned < DIFFERENTIAL].head(4)
    shown_ids = tuple(int(i) for i in pd.concat([top, safe, diffs])["id"])
    hauls = haul_chances(loaded_at, shown_ids, FIRST) if shown_ids else {}
    doubles = runs[runs["event"] == FIRST].groupby("team").size()
    st.markdown(f'<h2 class="sec">Captain picks for GW{FIRST}</h2>', unsafe_allow_html=True,
                help=f"Most expected points in GW{FIRST} alone, among players at least 75% likely to play. The "
                     "chance of 10+ points (20+ with the armband) comes from 20,000 simulated matches built from the "
                     "same pieces as the projection: minutes, goals and assists as random draws around the expected "
                     "numbers, clean sheets, saves, defensive contributions and bonus. Checked against the replay "
                     "of GW2–13 of 2026/27 when this was built: of each week's 40 highest projections it expected 9% to reach 10 points, and 8% "
                     "did. The highest chances ran high, so read them as a ranking of ceilings more than exact odds.")
    st.markdown(f'<p class="sub">Most expected points in GW{FIRST}, fit players only, with each one\'s chance of a '
                'haul. Widely owned picks protect your rank; rarely owned ones can gain on it. Tap a name for '
                'the player card.</p>', unsafe_allow_html=True)
    if (doubles > 1).any():
        names = ", ".join(short_names[t] for t in doubles[doubles > 1].index)
        st.markdown(f'<p class="sub">Double gameweek for {ui.escape(names)}.</p>', unsafe_allow_html=True)
    if top.empty:
        st.info("No fit player has enough minutes yet to suggest a captain.")
    else:
        ties = tie_rule()
        best = float(top.iloc[0]["xp_next"])

        def haul_note(r):
            return f'{hauls.get(int(r["id"]), 0):.0%} chance of 10+ · {float(r["selected_by_percent"]):.0f}% owned'

        left, right = st.columns([10, 11], gap="large")
        with left:
            st.markdown('<h3 class="kick" style="margin-top:4px">Top pick</h3>', unsafe_allow_html=True)
            p = top.iloc[0]
            st.markdown(f'<p class="note" style="margin:0 0 8px"><b>{hauls.get(int(p["id"]), 0):.0%}</b> chance of '
                        f'10+ points (20+ as captain). Owned by <b>{float(p["selected_by_percent"]):.0f}%</b> of '
                        'managers.</p>', unsafe_allow_html=True)
            cards(top, lambda r: f"{r['xp_next']:.1f}", f"expected pts, GW{FIRST}", expanded=True)
        with right:
            groups = [(f"Widely owned ({DIFFERENTIAL}%+)", safe, "Safe for your rank: most rivals have them."),
                      (f"Differentials (under {DIFFERENTIAL}%)", diffs, "A haul here gains on nearly everyone.")]
            small = mini_cards([r for _, g, _ in groups for r in g.to_dict("records")])
            if any(best - float(x) < ties["week"] for _, g, _ in groups for x in g["xp_next"]):
                st.markdown(f'<p class="note" style="margin:4px 0 6px"><b>=</b> level with the top pick: within '
                            f'{ties["week"]:g} pts in one gameweek. In the model\'s replay of this season '
                            f'({ties["source"]}), pairs that close finished in the projected order only {ties["week_acc"]:.0%} of the time.</p>',
                            unsafe_allow_html=True)
            for title, group, how in groups:
                st.markdown(f'<h3 class="kick" style="margin-top:4px">{title}</h3><p class="note" style="margin:0 0 6px">'
                            f'{how}</p>', unsafe_allow_html=True)
                if group.empty:
                    st.markdown('<p class="note">None fit with enough minutes.</p>', unsafe_allow_html=True)
                    continue
                rows = [ui.rank_row(int(i) + 1, r, shirt(r), f"{r['xp_next']:.1f}", f"pts GW{FIRST}",
                                    ui.run_chips(runs_by_team.get(r["team"], []), [FIRST], short_names), small[r["id"]],
                                    note=haul_note(r), level=best - float(r["xp_next"]) < ties["week"])
                        for i, r in zip(group.index, group.to_dict("records"))]
                st.markdown(f'<div class="rk-list" style="margin-bottom:14px">{"".join(rows)}</div>',
                            unsafe_allow_html=True)

# --- 6. FIXTURES -------------------------------------------------------------------------
STATE_TEXT = {"used": "Used GW{played}", "left": "Available, use by GW{stop}", "open": "Open until GW{stop}", "missed": "Not played", "over": "Window over",
              "later": "Opens GW{start}"}


def show_planner():
    """The rest of the season: blanks and doubles, the chips left, and the weeks where Triple Captain and
    Bench Boost would earn the most (fpl/planner.py)."""
    static, fixtures = core()
    season, first = season_projection(loaded_at)
    events = planner.remaining_events(first)
    if not events:
        return
    st.markdown(f'<h2 class="sec" style="margin-top:28px">Season planner, GW{events[0]}–{events[-1]}</h2>',
                unsafe_allow_html=True,
                help="Every gameweek left, projected with today's form, fitness and the fixtures as scheduled now. "
                     "Weeks far ahead are rough: injuries and transfers change them. Doubles are usually announced "
                     "a few weeks ahead, and a double gameweek nearly always beats a single one for Bench Boost and "
                     "Triple Captain, so treat the best weeks here as a plan to revisit.")
    counts = planner.match_counts(fixtures, teams["id"], events)
    special = planner.blanks_and_doubles(counts)
    waiting = planner.unscheduled(fixtures)
    if special:
        def clubs(ids):
            return ", ".join(short_names[t] for t in ids)
        lines = [f"<b>GW{e}</b>: " + "; ".join(x for x in (f"blank for {clubs(b)}" if b else "",
                                                           f"double for {clubs(d)}" if d else "") if x)
                 for e, b, d in special]
        st.markdown('<p class="sub">' + "<br>".join(lines) + '</p>', unsafe_allow_html=True)
    else:
        st.markdown(f'<p class="sub">No blank or double gameweeks announced: every club plays once in each of '
                    f'GW{events[0]}–{events[-1]}.'
                    + (f' {waiting} match{"es" if waiting != 1 else ""} still to be given a gameweek, which will '
                       'make doubles.' if waiting else '') + '</p>', unsafe_allow_html=True)

    used = TEAM["history"].get("chips", []) if TEAM else None
    windows = planner.chip_windows(static.get("chips", []))
    status = planner.chip_status(windows, used, first)
    captains = planner.best_captain_by_week(season, events)
    bench = (planner.bench_by_week(MY_SQ[["id", "position", "web_name"]], season, events)
             if MY_SQ is not None else None)

    def best_for(chip, start, stop):
        per_week, column = (captains, "xp") if chip == "3xc" else (bench, "bench")
        if per_week is None:
            return None
        return planner.best_week(per_week, column, max(start, events[0]), stop)

    cells = []
    for s in status:
        state = STATE_TEXT["open" if s["state"] == "left" and TEAM is None else s["state"]].format(**s)
        advice = ""
        if s["state"] in ("left", "later") and s["chip"] in ("3xc", "bboost"):
            b = best_for(s["chip"], s["start"], s["stop"])
            if b is not None and s["chip"] == "3xc":
                advice = f'best GW{int(b["gw"])}: {ui.escape(b["name"])}, {b["xp"]:.1f} pts ({3 * b["xp"]:.0f} tripled)'
            elif b is not None:
                advice = f'best GW{int(b["gw"])}: bench {b["bench"]:.1f} pts'
        elif s["state"] in ("left", "later") and s["chip"] == "freehit":
            blanks = [str(e) for e, b, _ in special if b and s["start"] <= e <= s["stop"]]
            advice = "blank in GW" + ", ".join(blanks) if blanks else "best kept for a blank gameweek"
        cells.append(f'<div class="chip-w {s["state"]}"><b>{s["label"]}</b><span class="num">GW{s["start"]}–{s["stop"]}'
                     f'</span><em>{state}</em>{f"<small>{advice}</small>" if advice else ""}</div>')
    st.markdown('<div class="chip-grid">' + "".join(cells) + '</div>'
                + ('' if TEAM else '<p class="note">Enter your team ID in My team to see which chips you have left '
                   'and your own Bench Boost weeks.</p>'), unsafe_allow_html=True)

    starts = sorted({s["start"] for s in status})
    c1, c2 = st.columns(2, gap="large")
    with c1:
        best = {int(b["gw"]) for s in status if s["chip"] == "3xc" and s["state"] in ("left", "later")
                for b in [planner.best_week(captains, "xp", max(s["start"], events[0]), s["stop"])] if b is not None}
        chart_heading("Triple Captain: the best captain each week",
                      "Highest single-player projection per gameweek. Purple: the best week in each window you can "
                      "still play it.")
        plot(charts.chip_weeks(captains, "xp", best,
                               [f"<b>GW{g}</b><br>{ui.escape(n)}: {x:.1f} expected<br>As triple captain: {3 * x:.1f}"
                                for g, n, x in zip(captains["gw"], captains["name"], captains["xp"])],
                               "Best player's expected pts", starts),
             TOO_EARLY if players["minutes"].max() < model.MIN_MINUTES_FOR_VALUE else "No gameweeks left.")
    with c2:
        if bench is not None:
            best = {int(b["gw"]) for s in status if s["chip"] == "bboost" and s["state"] in ("left", "later")
                    for b in [planner.best_week(bench, "bench", max(s["start"], events[0]), s["stop"])] if b is not None}
            chart_heading("Bench Boost: your bench each week",
                          "Your current squad's four players outside the best XI. Purple: the best week in each window "
                          "you can still play it.")
            plot(charts.chip_weeks(bench, "bench", best,
                                   [f"<b>GW{g}</b><br>Bench: {ui.escape(n)}<br>{v:.1f} expected" for g, n, v in
                                    zip(bench["gw"], bench["names"], bench["bench"])],
                                   "Bench expected pts", starts), "No gameweeks left.")
        else:
            chart_heading("Bench Boost", "Needs your squad.")
            st.markdown('<p class="note">Bench Boost depends on who sits on your bench. Enter your team ID in My '
                        'team and this shows your bench\'s expected points for every gameweek left.</p>',
                        unsafe_allow_html=True)


with fixtures_tab:
    st.markdown(f'<h2 class="sec">Fixture run, {WINDOW}</h2>', unsafe_allow_html=True,
                help="Difficulty is the opponent's strength from expected goals created and allowed, adjusted for "
                     "home and away: 1 easiest, 5 hardest. It comes from this model, not from FPL's own rating. A "
                     "double gameweek counts in a team's favour.")
    st.markdown('<p class="sub">Easiest run first. Green easy, red hard; solid chips are the extremes.</p>',
                unsafe_allow_html=True)
    side = st.segmented_control(
        "Difficulty for", list(DIFFICULTY_SIDES), format_func=DIFFICULTY_SIDES.get, default="difficulty",
        key="fx_side", required=True,
        help="Everyone: the opponent's attack and defence together. Attackers: only how many chances the "
             "opponent's defence gives away, which drives goals and assists. Defenders: only how dangerous the "
             "opponent's attack is, which drives clean sheets and saves. A team can be easy for one and hard for "
             "the other.") or "difficulty"
    rows = []
    for t in teams.itertuples():
        tr = runs_by_team.get(t.id, [])
        avg = np.mean([f[side] for f in tr]) if tr else 0
        rows.append((t.short_name, data.badge_url(t.code), avg, len(tr),
                     ui.ticker_cells(tr, EVENTS, short_names, key=side)))
    rows.sort(key=lambda r: (r[2] - 0.5 * (r[3] - len(EVENTS)), r[0]))  # extra games make a run better
    st.markdown(ui.ticker([(s, b, a, c) for s, b, a, _, c in rows], EVENTS), unsafe_allow_html=True)
    if FIRST is not None:
        show_planner()

# --- 7. ALL PLAYERS ----------------------------------------------------------------------
def fixture_cells(team):
    """(label, difficulty) per gameweek of the window, written like the chips: 'LIV H·4' (opponent, home
    or away, difficulty); doubles joined, a blank is '–'."""
    out = []
    for e in EVENTS:
        games = [f for f in runs_by_team.get(team, []) if f["event"] == e]
        label = " + ".join(f"{short_names[f['opponent']]} {'H' if f['home'] else 'A'}·{f['difficulty']}" for f in games)
        out.append((label or "–", int(np.mean([f["difficulty"] for f in games]) + 0.5) if games else None))
    return out


def difficulty_css(level):
    """Table cells can't have borders, so difficulty is a fill (fpl/theme.py); the digit is in the text."""
    if level is None or level != level:
        return f"color: {TEXT3}"
    cell = DIFFICULTY_CELL.get(int(level))
    return f"background-color: {cell[0]}; color: {cell[1]}; font-weight: 600" if cell else f"color: {TEXT2}"


def value_css(v):
    """Green when clearly above the price line. Below it stays plain, not red: a straight line always puts
    the best premium players below it, and they are often the right buy."""
    if v != v:
        return ""
    return f"color: {GOOD_TEXT}; font-weight: 600" if v >= 0.5 else f"color: {TEXT3}" if v <= -0.5 else ""


def status_css(v):
    return f"color: {BAD_TEXT}" if v == "Out" else f"color: {DOUBT_TEXT}" if str(v).endswith("%") else ""


def fixture_labels(team):
    """'LIV (H)' per gameweek of the window, for hovers; doubles joined, blanks marked."""
    out = []
    for e in EVENTS:
        games = [f for f in runs_by_team.get(team, []) if f["event"] == e]
        out.append(" + ".join(f"{short_names[f['opponent']]} ({'H' if f['home'] else 'A'})" for f in games) or "no match")
    return out


SORT_LABELS = {"xp_5": f"Expected pts {WINDOW}", "value": "Value for money", "xp_next": f"Expected pts GW{FIRST}",
               "price_hi": "Price, highest first", "price_lo": "Price, lowest first", "owned": "Most owned",
               "form": "Form", "points": "Season points", "xgi": "xGI per 90"}


def fkey(name):
    """Filter widget keys carry a generation number: clearing the filters starts a new generation, so
    every filter is drawn fresh at its default, in the browser as well as here."""
    return f"{name}_{st.session_state.get('ap_gen', 0)}"


def clear_filters():
    st.session_state["ap_gen"] = st.session_state.get("ap_gen", 0) + 1


def open_compare(ids):
    """Load players into the Compare tab and switch to it (runs before the next rerun draws the page)."""
    st.session_state["h2h"] = list(ids)[:3]
    st.session_state["tab"] = "Compare"


pool = players
with everyone:
    st.markdown('<h2 class="sec">Scout every player</h2>', unsafe_allow_html=True,
                help=f"The bars show expected points in each gameweek of {WINDOW}, all on one scale, so a tall bar is "
                     "a big week. Value is green when clearly above the price line (premiums sit below it, which "
                     "is not a bad sign). Each gameweek's fixture is "
                     "coloured by difficulty, 1 (green) to 5 (red).")
    st.markdown('<p class="sub">Search, filter, sort any column. Click a name for the player card; tick up to three '
                'rows to compare them.</p>', unsafe_allow_html=True)
    # Whole-pound bounds, so an hourly price change doesn't reset the slider
    lo, hi = float(np.floor(pool["price"].min())), float(np.ceil(pool["price"].max()))
    s1, s2, s3 = st.columns([5, 3, 3], vertical_alignment="bottom")
    with s1:
        ap_search = st.text_input("Search", key=fkey("ap_search"), placeholder="Name or club: saka, odegaard, leeds",
                                  help="Accents and capitals don't matter. Every word must match.")
    with s2:
        ap_avail = st.segmented_control(f"Available for GW{FIRST}", scout.AVAILABILITY, default="Any",
                                        key=fkey("ap_avail")) or "Any"
    with s3:
        ap_sort = st.selectbox("Sort by", list(SORT_LABELS), format_func=SORT_LABELS.get, key="ap_sort")
    f1, f2, f3 = st.columns([3, 4, 4], vertical_alignment="bottom")
    with f1:
        ap_pos = st.segmented_control("Position", list(model.POSITIONS.values()), selection_mode="multi",
                                      key=fkey("ap_pos"), help="Pick none for all positions.")
    with f2:
        ap_club = st.multiselect("Club", sorted(teams["short_name"]), key=fkey("ap_club"), placeholder="All clubs")
    with f3:
        ap_price = st.slider("Price", lo, hi, (lo, hi), step=0.1, format="£%.1fm", key=fkey("ap_price"))
    with st.expander("More filters: minutes, ownership, form, set pieces"):
        m1, m2, m3 = st.columns(3, gap="large")
        max_min = int(np.ceil(pool["minutes"].max() / 90) * 90) if len(pool) else 90
        with m1:
            ap_min = st.slider("Minutes played, at least", 0, max_min, 0, step=90, key=fkey("ap_min"),
                               help="90 minutes is one full match. Filters out squad players and one-offs.")
            ap_owned = st.slider("Owned by, at most", 0, 100, 100, step=1, format="%d%%", key=fkey("ap_owned"),
                                 help="Lower it to find differentials your rivals don't have.")
        with m2:
            ap_xp = st.slider(f"Expected pts {WINDOW}, at least", 0.0,
                              float(np.ceil(pool["xp_5"].max())) if len(pool) else 1.0, 0.0, step=0.5, key=fkey("ap_xp"))
            ap_form = st.slider("Form, at least", 0.0, float(np.ceil(pool["form"].max())) if len(pool) else 1.0, 0.0,
                                step=0.5, key=fkey("ap_form"), help="FPL's average points per match over the last 30 days.")
        with m3:
            ap_sp = st.pills("Takes set pieces (first choice)", list(scout.SET_PIECES), selection_mode="multi",
                             key=fkey("ap_sp"), help="Any of the ones you pick.")
            ap_value = st.toggle("Above the price line only", key=fkey("ap_value"),
                                 help="Players expected to score more than their price predicts.")

    filters = dict(query=ap_search, positions=ap_pos or [], clubs=ap_club, price=ap_price, availability=ap_avail,
                   min_minutes=ap_min, max_owned=float(ap_owned), min_xp=ap_xp, min_form=ap_form,
                   positive_value=ap_value, set_pieces=ap_sp or [])
    table = scout.apply_filters(pool, sort=ap_sort, **filters).reset_index(drop=True)
    active = scout.describe(price_bounds=(lo, hi), **filters)

    t1, t2, t3 = st.columns([6, 2, 3], vertical_alignment="center")
    with t1:
        summary = f'{len(table)} of {len(pool)} players'
        if active:
            summary += " · " + " · ".join(ui.escape(a) for a in active)
        st.markdown(f'<p class="note" style="margin:0">{summary}</p>', unsafe_allow_html=True)
    with t2:
        if active:
            st.button("Clear filters", on_click=clear_filters, type="tertiary", icon=":material/close:")
    compare_slot = t3.empty()

    if table.empty:
        st.info("No players match. Loosen a filter, or clear them all.")
    elif everyone.open is not False:  # the big table is only sent while this tab is open
        table = table.assign(
            shirt=[data.shirt_url(c, goalkeeper=p == "GKP") for c, p in zip(table["team_code"], table["position"])],
            status_text=[("Fit" if s == "a" else f"{c:.0f}%" if s == "d" and c == c and c else "Out")
                         for s, c in zip(table["status"], table["chance_of_playing_next_round"])],
        )
        # One column per gameweek, coloured like the fixture chips: green easy, red hard
        gw_cols = [f"GW{e}" for e in EVENTS]
        cells = {t: fixture_cells(t) for t in table["team"].unique()}
        diffs = pd.DataFrame({c: [cells[t][i][1] for t in table["team"]] for i, c in enumerate(gw_cols)},
                             index=table.index)
        table = table.assign(**{c: [cells[t][i][0] for t in table["team"]] for i, c in enumerate(gw_cols)})
        shown = table[["web_name", "shirt", "team_short", "position", "price", "value", "xp_gws", "xp_5", "xp_next",
                       *gw_cols, "total_points", "form", "xgi_90_raw", "selected_by_percent", "status_text",
                       "minutes", "set_pieces"]]
        styled = (shown.style
                  .map(lambda _: f"color: {TEXT1}; font-weight: 600", subset=["web_name"])  # names are clickable
                  .map(value_css, subset=["value"])
                  .map(status_css, subset=["status_text"])
                  .apply(lambda _: diffs.map(difficulty_css), axis=None, subset=gw_cols))
        gw_max = float(max((max(v) for v in pool["xp_gws"] if len(v)), default=1.0))
        # A new key whenever the filters change, so a ticked row never points at a different player
        stamp = hashlib.md5(repr((sorted(filters.items()), ap_sort, loaded_at)).encode()).hexdigest()[:10]
        kept = st.session_state.get("_ap_ticked", (None, []))
        event = st.dataframe(
            styled, hide_index=True, height=min(600, 40 * (len(table) + 1) + 3), row_height=40,
            key=f"ap_table_{stamp}_{st.session_state.get('ap_card_gen', 0)}", on_select="rerun",
            selection_mode=["multi-row", "single-cell"],
            selection_default={"selection": {"rows": kept[1] if kept[0] == stamp else []}},
            column_config={
                "shirt": st.column_config.ImageColumn("", width=40),
                "web_name": st.column_config.TextColumn("Player", pinned=True, help="Click a name for the player card"),
                "team_short": "Club",
                "position": "Pos",
                "price": st.column_config.NumberColumn("Price", format="£%.1fm"),
                "value": st.column_config.NumberColumn(
                    "Value", format="%+.1f",
                    help=f"Expected points {WINDOW} above or below what the price predicts. Green: clearly above. "
                         "Premium players usually sit below the line and can still be the best buy."),
                "xp_gws": st.column_config.BarChartColumn(f"Pts by GW, {WINDOW}", y_min=0, y_max=gw_max, width="medium",
                                                          color=charts.TEXT3,
                                                          help="Expected points in each gameweek, same scale for everyone"),
                "xp_5": st.column_config.ProgressColumn(f"Pts {WINDOW}", format="%.1f", min_value=0,
                                                        max_value=float(pool["xp_5"].max()), color=TEXT1),
                "xp_next": st.column_config.NumberColumn(f"Pts GW{FIRST}", format="%.1f"),
                **{c: st.column_config.TextColumn(c,
                                                  help="Opponent, H home or A away, and difficulty from 1 (easy, green) to 5 (hard, red)")
                   for c in gw_cols},
                "total_points": st.column_config.NumberColumn("Season pts", format="%d"),
                "form": st.column_config.NumberColumn("Form", format="%.1f", help="FPL's average points per match, last 30 days"),
                "xgi_90_raw": st.column_config.NumberColumn("xGI/90", format="%.2f"),
                "selected_by_percent": st.column_config.NumberColumn("Owned", format="%.1f%%"),
                "status_text": st.column_config.TextColumn("Status", help="Amber: doubtful, with FPL's chance of "
                                                                          "playing. Red: out."),
                "minutes": st.column_config.NumberColumn("Minutes", format="%d"),
                "set_pieces": "Set pieces",
            },
        )
        # Clicking a name opens the player card. The cell stays selected after the card is closed,
        # so only open it when the click is new.
        clicked = [c for c in event.selection.cells if c[1] == "web_name" and 0 <= c[0] < len(table)]
        card_key = (stamp, clicked[0][0]) if clicked else None
        if card_key != st.session_state.get("_card_open"):
            st.session_state["_card_open"] = card_key
            if card_key:
                player_dialog(int(table.at[clicked[0][0], "id"]))
        ticked = [i for i in event.selection.rows if 0 <= i < len(table)]
        st.session_state["_ap_ticked"] = (stamp, ticked)  # same filters: keep the ticks when the key changes
        ids = table.loc[ticked, "id"].tolist()
        if ids:
            label = ("Open in Compare" if len(ids) == 1 else f"Compare these {len(ids)}" if len(ids) <= 3
                     else "Compare the first 3")
            compare_slot.button(label, on_click=open_compare, args=(ids,), type="primary",
                                icon=":material/compare_arrows:", width="stretch")
        else:
            compare_slot.markdown('<p class="note" style="margin:0;text-align:right">Tick rows to compare</p>',
                                  unsafe_allow_html=True)

# --- 8. COMPARE --------------------------------------------------------------------------
QUICK_PICKS = [("captain", f"Captain picks, GW{FIRST}"), ("GKP", "Value keepers"), ("DEF", "Value defenders"),
               ("MID", "Value midfielders"), ("FWD", "Value forwards")]


def load_picks(ids):
    st.session_state["h2h"] = list(ids)


with compare:
    st.markdown('<h2 class="sec">Compare players</h2>', unsafe_allow_html=True,
                help="The numbers, where each player's expected points come from, their fixtures and what they "
                     "have actually scored. You can also tick rows in All players and press Compare.")
    st.markdown('<p class="sub">Up to three players side by side. Start from a quick pick or type names.</p>',
                unsafe_allow_html=True)
    by_id = pool.set_index("id")
    order = pool.sort_values("xp_5", ascending=False)["id"].tolist()
    if "h2h" not in st.session_state:  # start with the top two midfielders so the tab isn't empty
        st.session_state["h2h"] = pool[pool["position"] == "MID"].nlargest(2, "xp_5")["id"].tolist()
    # Players can drop out of the pool at an hourly refresh (left the club); never hand the widget a stale id
    st.session_state["h2h"] = [i for i in st.session_state["h2h"] if i in by_id.index][:3]
    with st.container(horizontal=True, gap="small"):
        for kind, label in QUICK_PICKS:
            st.button(label, on_click=load_picks, args=(scout.quick_pick(players, kind),), key=f"qp_{kind}",
                      help="The top three captain options this gameweek" if kind == "captain" else
                      f"The three {label.split()[-1]} who beat their price by the most (fit, 270+ minutes)")
    picked = st.multiselect(
        "Players", order, key="h2h", max_selections=3, placeholder="Type a name",
        format_func=lambda i: f"{by_id.at[i, 'web_name']} · {by_id.at[i, 'team_short']} · "
                              f"{by_id.at[i, 'position']} · {ui.price(by_id.at[i, 'price'])}")
    if not picked:
        st.info("Pick a player or two to compare, or start from a quick pick above.")
    elif compare.open is not False:
        rows = [by_id.loc[i].to_dict() | {"id": i} for i in picked]
        # Two players can share a short name (Wilson, Gomez...): add the club, then a number, so the
        # table columns and chart legends stay unique
        names = [r["web_name"] for r in rows]
        for n, r in enumerate(rows):
            if names.count(r["web_name"]) > 1:
                r["web_name"] = f'{r["web_name"]} ({r["team_short"]})'
        names = [r["web_name"] for r in rows]
        for n, r in enumerate(rows):
            if names.count(r["web_name"]) > 1:
                r["web_name"] = f'{r["web_name"]} {n + 1}'
        for r in rows:
            s, c = r["status"], r["chance_of_playing_next_round"]
            r["status_text"] = "Fit" if s == "a" else f"{c:.0f}% chance" if s == "d" and c == c and c else "Out"
        photo = photos(tuple(r["code"] for r in rows))
        stats = [
            # (label, column, format, higher is better, smallest gap that counts as a real difference)
            ("Value", "value", ui.signed, True, 1.0),
            (f"Expected pts {WINDOW}", "xp_5", lambda v: f"{v:.1f}", True, 1.0),
            (f"Expected pts GW{FIRST}", "xp_next", lambda v: f"{v:.1f}", True, 0.3),
            ("Price", "price", ui.price, False, 0.3),
            ("Season points", "total_points", lambda v: f"{v:.0f}", True, 5),
            ("Form", "form", lambda v: f"{v:.1f}", True, 0.5),
            ("xG per 90", "expected_goals_raw90", lambda v: f"{v:.2f}", True, 0.05),
            ("xA per 90", "expected_assists_raw90", lambda v: f"{v:.2f}", True, 0.05),
            ("Defensive actions per 90", "defensive_contribution_raw90", lambda v: f"{v:.1f}", True, 1.0),
            ("Minutes", "minutes", lambda v: f"{v:,.0f}", True, 180),
            ("Owned", "selected_by_percent", ui.pct, None),
            ("Set pieces", "set_pieces", str, None),
            (f"Status, GW{FIRST}", "status_text", str, None),
        ]
        with st.container(horizontal=True, gap="small", vertical_alignment="center"):
            st.markdown('<p class="note" style="margin:0">Player cards:</p>', unsafe_allow_html=True)
            for r in rows:
                if st.button(r["web_name"], key=f"card_{r['id']}", icon=":material/badge:", type="tertiary",
                             help="Open the full player card"):
                    player_dialog(r["id"])
        st.markdown(ui.compare_table(rows, photo, charts.COMPARE, stats), unsafe_allow_html=True)
        st.markdown('<p class="note">Green ▲ is the best on each row and red ▼ the worst, when the gap is big enough '
                    'to matter. For price, cheaper is better. Ownership, set pieces and status are not ranked.</p>',
                    unsafe_allow_html=True)
        news = [f'<b>{ui.escape(r["web_name"])}</b>: {ui.escape(r["news"])}' for r in rows if r.get("news")]
        if news:
            st.markdown(f'<p class="note">{"<br>".join(news)}</p>', unsafe_allow_html=True)

        h1, h2 = st.columns(2, gap="large")
        with h1:
            chart_heading(f"Expected points, {WINDOW}", "Per gameweek, from the fixtures each player faces.")
            st.plotly_chart(charts.compare_upcoming(rows, EVENTS, {r["id"]: fixture_labels(r["team"]) for r in rows}),
                            width="stretch", theme=None, config=PLOT_CONFIG)
            table_view(pd.DataFrame({"Gameweek": [f"GW{e}" for e in EVENTS]}
                                    | {r["web_name"]: list(r["xp_gws"]) for r in rows}),
                       ["Gameweek"] + [r["web_name"] for r in rows],
                       {r["web_name"]: st.column_config.NumberColumn(format="%.1f") for r in rows})
        with h2:
            chart_heading(f"Where the points come from, {WINDOW}",
                          "Expected points by source. Goals conceded cost defenders and keepers points, so that bar sits left of zero.")
            plot(charts.compare_breakdown(rows, ui.PART_LABELS), "No fixtures left to score.")
            table_view(pd.DataFrame({"Source": [label for _, label in ui.PART_LABELS]}
                                    | {r["web_name"]: [r.get(c) for c, _ in ui.PART_LABELS] for r in rows}),
                       ["Source"] + [r["web_name"] for r in rows],
                       {r["web_name"]: st.column_config.NumberColumn(format="%+.1f") for r in rows})
        h3, h4 = st.columns(2, gap="large")
        with h3:
            chart_heading("Points, last 10 gameweeks", "What they actually scored. Spiky by nature: one haul is a lot.")
            plot(charts.compare_history(rows, histories(tuple(picked))), "No matches played yet.")
        with h4:
            chart_heading(f"Fixtures, {WINDOW}", "Opponent and difficulty from this model: 1 easiest, 5 hardest.")
            fx = []
            for r in rows:
                tr = runs_by_team.get(r["team"], [])
                avg = np.mean([f["difficulty"] for f in tr]) if tr else 0
                fx.append((r["web_name"], data.badge_url(r["team_code"]), avg, ui.ticker_cells(tr, EVENTS, short_names)))
            st.markdown(ui.ticker(fx, EVENTS), unsafe_allow_html=True)

# --- 9. ACCURACY -------------------------------------------------------------------------
with accuracy:
    if accuracy.open is not False:  # the replay only runs when someone looks
        show_accuracy()

# --- 10. FOOTER ---------------------------------------------------------------------------
st.divider()
with st.expander("How it works"):
    st.markdown(f"""Each team's attack is its players' expected goals (xG) per match and its defence the xG its
goalkeepers have faced. For every fixture in {WINDOW}, the model combines the two teams' strengths with home advantage,
then scores each player with FPL's own rules: playing time, goals, assists, clean sheets, goals conceded, defensive
contributions, saves and bonus. Per-90 rates are pulled towards the position average for players with few minutes.
Bonus is predicted from a player's chances and defensive work, not from the bonus they have already won, which carries the
same finishing luck as goals.

**Value** is a player's expected points above a straight line fitted to price, separately for each position.

Data from the public Fantasy Premier League API, refreshed hourly. Expected minutes use season totals, so players back
from injury and new signings can be under-rated; check the card's last six gameweeks.""")
st.markdown("""<div class="footer"><p>Unofficial fan project, not affiliated with or endorsed by the Premier League or
Fantasy Premier League. Player photos, club badges and data belong to their owners. Built by Rahib Mabsur Chowdhury ·
<a href="https://github.com/rahibchy/fpl-moneyball">Source on GitHub</a></p></div>""", unsafe_allow_html=True)
