"""Shared test data: a small hand-made league (four teams, ten finished gameweeks, no network)."""
import pytest


def element(pid, team, pos, cost, minutes, starts, xg="0.0", xa="0.0", xgc="0.0", dc=0, saves=0, bonus=0,
            status="a", chance=None):
    return {"id": pid, "code": 1000 + pid, "web_name": f"P{pid}", "team": team, "element_type": pos,
            "now_cost": cost, "minutes": minutes, "starts": starts, "expected_goals": xg,
            "expected_assists": xa, "expected_goal_involvements": "0", "expected_goals_conceded": xgc,
            "defensive_contribution": dc, "saves": saves, "bonus": bonus, "status": status,
            "chance_of_playing_next_round": chance, "form": "0", "ep_next": "0", "selected_by_percent": "1.0",
            "total_points": 0, "points_per_game": "0", "cost_change_event": 0, "cost_change_start": 0,
            "transfers_in_event": 0, "transfers_out_event": 0, "price_change_percent": "0",
            "penalties_order": None, "direct_freekicks_order": None, "corners_and_indirect_freekicks_order": None}


@pytest.fixture
def league():
    teams = [{"id": i, "code": 10 + i, "name": f"Team {i}", "short_name": f"T{i}"} for i in (1, 2, 3, 4)]
    elements = []
    pid = 1
    for team in (1, 2, 3, 4):
        strong = team == 1
        elements.append(element(pid, team, 1, 50, 900, 10, xgc="8.0" if strong else "15.0", saves=25)); pid += 1
        for k in range(3):
            elements.append(element(pid, team, 2, 45 + k * 5, 900, 10, xg="0.5", xa="0.5", dc=90)); pid += 1
        for k in range(3):
            elements.append(element(pid, team, 3, 50 + k * 10, 900, 10, xg="2.0" if strong else "1.0",
                                    xa="1.5", dc=60, bonus=3 + k)); pid += 1
        elements.append(element(pid, team, 4, 70, 900, 10, xg="6.0" if strong else "4.0", xa="1.0", bonus=8)); pid += 1
    events = [{"id": e, "deadline_time": f"2026-08-{10 + e:02d}T10:00:00Z", "is_current": e == 10,
               "is_next": e == 11, "finished": e <= 10} for e in range(1, 16)]
    fixtures = []
    fid = 1
    for e in range(1, 11):  # ten finished gameweeks, everyone plays
        fixtures += [{"id": fid, "event": e, "team_h": 1, "team_a": 2, "finished": True, "kickoff_time": None},
                     {"id": fid + 1, "event": e, "team_h": 3, "team_a": 4, "finished": True, "kickoff_time": None}]
        fid += 2
    fixtures += [
        {"id": 100, "event": 11, "team_h": 1, "team_a": 2, "finished": False, "kickoff_time": "2026-08-21T14:00:00Z"},
        {"id": 101, "event": 11, "team_h": 3, "team_a": 4, "finished": False, "kickoff_time": "2026-08-21T14:00:00Z"},
        {"id": 102, "event": 12, "team_h": 2, "team_a": 1, "finished": False, "kickoff_time": "2026-08-28T14:00:00Z"},
        {"id": 103, "event": 12, "team_h": 2, "team_a": 3, "finished": False, "kickoff_time": "2026-08-29T14:00:00Z"},
    ]  # GW12: team 2 has a double, team 4 a blank
    static = {"teams": teams, "elements": elements, "events": events, "total_players": 100}
    return static, fixtures
