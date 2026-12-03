"""Checks for the HTML builders: escaping, number formats, and Markdown-safe output."""
from datetime import datetime, timedelta, timezone

from fpl import ui


def card_row(**overrides):
    row = {"web_name": "O'Brien <b>", "first_name": "Ødegaard", "second_name": "O'Brien", "team_short": "ARS",
           "position": "MID", "price": 6.7, "xp_5": 24.0, "selected_by_percent": 15.6, "set_pieces": "Pens",
           "status": "a", "chance_of_playing_next_round": None, "news": "", "minutes": 1060,
           "expected_goals_raw90": 0.21, "expected_assists_raw90": 0.3, "defensive_contribution_raw90": 6.1,
           "saves_raw90": 0, "cost_change_start": 2, "price_change_percent": 85.0,
           "xp5_goals": 6.0, "xp5_assists": 4.0, "xp5_appearance": 10.0, "xp5_bonus": 3.0, "xp5_conceded": 0.0}
    row.update(overrides)
    return row


def test_number_formats():
    assert ui.signed(5.34) == "+5.3"
    assert ui.signed(-0.44) == "−0.4"   # a true minus sign
    assert ui.signed(0.01) == "0.0"
    assert ui.price(7.5) == "£7.5m"
    assert ui.signed_price(0.3) == "+£0.3m"
    assert ui.pct(18.44) == "18.4%"
    assert ui.pct(37.24) == "37.2%"


def test_numbers_never_wrap():
    assert 'class="num' in ui.num("£7.5m")


def test_countdown():
    now = datetime(2026, 12, 4, 0, 0, tzinfo=timezone.utc)
    assert ui.countdown(now + timedelta(days=1, hours=7, minutes=5), now) == "1 d 7 h"
    assert ui.countdown(now + timedelta(hours=3, minutes=20), now) == "3 h 20 min"
    assert ui.countdown(now + timedelta(seconds=30), now) == "1 min"
    assert ui.countdown(now - timedelta(minutes=1), now) is None


def test_availability_flags():
    assert ui.availability_flag("a", None) == ""
    assert "75%" in ui.availability_flag("d", 75.0) and "doubt" in ui.availability_flag("d", 75.0)
    assert "Out" in ui.availability_flag("i", 0.0)
    assert "Suspended" in ui.availability_flag("s", 0.0)


def test_card_escapes_names_and_is_markdown_safe():
    html = ui.player_card(card_row(), "https://x/p.png", "https://x/b.svg", "<div></div>", "+5.3", "pts vs price",
                          window="GW14–18")
    assert "O&#x27;Brien &lt;b&gt;" in html      # visible name escaped
    assert 'alt="Ødegaard O&#x27;Brien"' in html  # attribute escaped with quotes
    assert "\n" not in html                       # no blank lines or indents for Markdown to misread
    assert 'class="pc-head pos"' in html          # positive headline is green
    assert "+£0.2m</span> since the season started" in html
    assert "85%" in html                          # price predictor progress


def test_fixture_strip_marks_doubles_and_blanks():
    runs = [{"event": 14, "opponent": 2, "home": True, "difficulty": 2},
            {"event": 14, "opponent": 3, "home": False, "difficulty": 5}]
    html = ui.fixture_strip(runs, [14, 15], {2: "CHE", 3: "LIV"})
    assert html.count('class="chip d') == 2
    assert "chip d2" in html and "chip d5" in html
    assert "chip blank" in html and "GW15" in html
