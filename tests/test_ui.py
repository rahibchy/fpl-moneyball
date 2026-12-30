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
    assert "price rise building" in html          # transfer pressure, without a misleading percentage
    hot = ui.player_card(card_row(price_change_percent=112.0), "p.png", "b.svg", "", "+1.0", "x")
    assert "price rise likely soon" in hot and "112" not in hot


def test_fixture_strip_marks_doubles_and_blanks():
    runs = [{"event": 14, "opponent": 2, "home": True, "difficulty": 2},
            {"event": 14, "opponent": 3, "home": False, "difficulty": 5}]
    html = ui.fixture_strip(runs, [14, 15], {2: "CHE", 3: "LIV"})
    assert html.count('class="chip d') == 2
    assert "chip d2" in html and "chip d5" in html
    assert "chip blank" in html and "GW15" in html


def test_pitch_tile_doubles_captain_and_flags_doubts():
    p = card_row(xp_next=5.5, status="d", chance_of_playing_next_round=50.0)
    html = ui.pitch_tile(p, "https://x/s.png", ui.mini_fixtures([], 14, {}), captain=True)
    assert ">5.5<" in html and "×2" in html and "doubled as captain to 11.0" in html
    assert 'class="band">C<' in html and "50%" in html
    assert "O&#x27;Brien &lt;b&gt;" in html and "No match" in html
    assert "\n" not in html
    out = ui.pitch_tile(card_row(xp_next=0.0, status="i", chance_of_playing_next_round=0.0), "s.png", "")
    assert "pt-flag out" in out


def test_rank_row_puts_the_name_first_and_opens_a_card():
    p = card_row(status="d", chance_of_playing_next_round=75)
    runs = [{"event": 14, "opponent": 2, "home": True, "difficulty": 2},
            {"event": 16, "opponent": 3, "home": False, "difficulty": 5}]
    chips = ui.run_chips(runs, [14, 15, 16], {2: "LIV", 3: "MCI"})
    assert chips.count('class="mf') == 3 and 'class="mf blank"' in chips      # GW15 is a blank
    assert 'class="mf d2"' in chips and "LIV H" in chips and "MCI A" in chips
    html = ui.rank_row(2, p, "s.png", "+3.4", "pts vs price", chips, card="<div>card</div>")
    assert html.startswith('<details class="pop" name="rank">')
    assert html.index("O&#x27;Brien &lt;b&gt;") < html.index("+3.4")         # name before the number
    assert 'class="num pos"' in html and "75%" in html                        # green number, doubt flag
    assert "\n" not in html
    noted = ui.rank_row(2, p, "s.png", "24.8", "pts", chips, note="value +2.5")
    assert 'class=rk-note' in noted and noted.index("24.8") < noted.index("value +2.5")


def test_deadline_bar_makes_the_time_left_the_headline():
    meta = {"next_event": 15, "next_deadline": "2026-12-06T11:00:00Z", "season": "2026/27"}
    loaded = datetime(2026, 12, 4, 9, 30, tzinfo=timezone.utc)
    html = ui.deadline_bar(meta, loaded, now=datetime(2026, 12, 4, 10, 0, tzinfo=timezone.utc))
    assert "GW15 deadline" in html and ">2 d 1 h</span></span><span class=\"dl-when\">" in html
    assert "Sun 06 Dec, 11:00 UTC" in html and "09:30" in html
    late = ui.deadline_bar(meta, loaded, now=datetime(2026, 12, 7, tzinfo=timezone.utc))
    assert ">Passed<" in late


def test_transfer_row_shows_selling_price_and_escapes():
    out = card_row(sell=6.8)
    inn = card_row(web_name="Tavernier", team_short="BOU", price=6.9)
    html = ui.transfer_row(out, inn, 8.57, 0.4, "Use a free transfer", "a.png", "b.png", "GW14–18")
    assert "sells for" in html and "£6.8m" in html and "£6.9m" in html
    assert "+8.6" in html and "£0.4m</span> left in the bank" in html
    assert "O&#x27;Brien &lt;b&gt;" in html
    assert "\n" not in html


def test_compare_table_marks_best_green_and_worst_red():
    rows = [card_row(id=1, code=1, value=8.0, minutes=900), card_row(id=2, code=2, web_name="Kane", value=3.0, minutes=950)]
    stats = [("Value", "value", ui.signed, True), ("Price", "price", ui.price, False), ("Owned", "selected_by_percent", ui.pct, None)]
    html = ui.compare_table(rows, {1: "a.png"}, ("#111", "#222"), stats)
    assert html.index('class="up"') < html.index("+8.0") < html.index('class="down"') < html.index("+3.0")
    assert html.count('class="up"') == 1 and html.count('class="down"') == 1   # equal prices, "Owned": plain
    assert "▲" in html and "▼" in html                                          # not colour alone
    assert "O&#x27;Brien &lt;b&gt;" in html and "\n" not in html


def test_compare_table_three_players_ties_and_gaps():
    rows = [card_row(id=i, code=i, value=v, minutes=m)
            for i, v, m in [(1, 8.0, 900), (2, 5.0, 900), (3, 3.0, float("nan"))]]
    html = ui.compare_table(rows, {}, ("#1", "#2", "#3"), [("Value", "value", ui.signed, True)])
    assert html.count('class="up"') == 1 and html.count('class="down"') == 1   # the middle one stays plain
    assert "<td>" in html
    html = ui.compare_table(rows, {}, ("#1", "#2", "#3"), [("Minutes", "minutes", str, True)])
    assert 'class="up"' not in html and 'class="down"' not in html            # tie between the two real values
    cheap = ui.compare_table(rows[:2], {}, ("#1", "#2"), [("Price", "price", ui.price, False)])
    assert 'class="up"' not in cheap                                           # same price: no winner
    close = [card_row(id=1, code=1, xp_next=5.04), card_row(id=2, code=2, xp_next=5.01)]
    html = ui.compare_table(close, {}, ("#1", "#2"), [("Pts", "xp_next", lambda v: f"{v:.1f}", True)])
    assert 'class="up"' not in html and 'class="down"' not in html            # both show 5.0: a tie
    mins = [card_row(id=1, code=1, minutes=1048), card_row(id=2, code=2, minutes=1080)]
    html = ui.compare_table(mins, {}, ("#1", "#2"), [("Minutes", "minutes", str, True, 180)])
    assert 'class="up"' not in html and 'class="down"' not in html            # 32 minutes apart: no verdict
    html = ui.compare_table(mins, {}, ("#1", "#2"), [("Minutes", "minutes", str, True, 30)])
    assert 'class="up"' in html                                               # a gap that matters
    prices = [card_row(id=1, code=1, price=6.5), card_row(id=2, code=2, price=6.2)]
    html = ui.compare_table(prices, {}, ("#1", "#2"), [("Price", "price", str, False, 0.3)])
    assert 'class="up"' in html                                               # £0.3m apart counts, despite floats


def test_steps_and_reasons_escape_names_and_show_signed_differences():
    out, inn = card_row(xp_5=20.0, xp5_goals=4.0), card_row(web_name="<Silva>", xp_5=24.0, xp5_goals=6.0, xp5_assists=3.5)
    why = ui.swap_reasons(out, inn, 3.0, "GW19–23", "", "")
    assert "&lt;Silva&gt; is projected" in why and "<Silva>" not in why
    assert "+2.0" in why and "−0.5" in why and "Bonus" not in why      # equal parts are left out
    assert "+3.0" in ui.step(1, "Set the line-up", "", 3.0, "pts")
    assert "nothing to do" in ui.step(2, "Captain", "", 0.0, "pts", todo=False)
    assert "nothing to do" not in ui.step(1, "Set the line-up", "", 0.0, "pts")   # an auto-sub: act, but no gain


def test_pick_bars_mark_players_who_matched_their_projection():
    html = ui.pick_bars([("A", "ARS", 5.0, 10.0), ("B", "LIV", 4.0, -1.0)])
    assert html.count('class="hit"') == 1 and "width:0.0%" in html
    assert "\n" not in html
