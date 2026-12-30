"""Checks for the squad tools: selling prices, line-up, captaincy and transfer search."""
import pandas as pd
import pytest

from fpl import squad as sq


def make_squad():
    """15 players: 2 GKP, 5 DEF, 5 MID, 3 FWD. Points chosen so the best XI is easy to work out."""
    spec = [("GKP", 4.0, 1), ("GKP", 0.5, 2),
            ("DEF", 5.0, 1), ("DEF", 4.0, 2), ("DEF", 3.0, 3), ("DEF", 1.0, 4), ("DEF", 0.8, 5),
            ("MID", 6.0, 6), ("MID", 5.5, 7), ("MID", 5.0, 8), ("MID", 4.5, 9), ("MID", 0.5, 10),
            ("FWD", 7.0, 11), ("FWD", 2.0, 12), ("FWD", 1.5, 13)]
    rows = []
    for i, (pos, pts, team) in enumerate(spec, start=1):
        rows.append({"id": i, "position": pos, "team": team, "xp_next": pts, "xp_5": pts * 5,
                     "price": 5.0, "sell": 5.0, "slot": i, "starting": i <= 11,
                     "is_captain": i == 3, "is_vice_captain": i == 8})
    return pd.DataFrame(rows)


def test_selling_price_keeps_half_the_rise():
    assert sq.selling_price(now_cost=80, purchase_cost=75) == 77   # +0.5m rise: keep 0.2m (rounded down)
    assert sq.selling_price(now_cost=76, purchase_cost=75) == 75   # +0.1m: keep nothing
    assert sq.selling_price(now_cost=70, purchase_cost=75) == 70   # a fall is all yours


def test_purchase_costs_ignore_free_hit_and_use_latest_transfer():
    players = pd.DataFrame({"id": [1, 2, 3], "now_cost": [60, 80, 50], "cost_change_start": [5, 0, 0]})
    transfers = [{"element_in": 2, "element_in_cost": 70, "event": 3, "time": "2026-08-30"},
                 {"element_in": 2, "element_in_cost": 75, "event": 9, "time": "2026-10-30"},
                 {"element_in": 3, "element_in_cost": 45, "event": 5, "time": "2026-09-20"}]
    history = {"chips": [{"name": "freehit", "event": 5}]}
    paid = sq.purchase_costs([1, 2, 3], transfers, history, players)
    assert paid[1] == 55   # held since the start: start-of-season price
    assert paid[2] == 75   # the latest transfer in
    assert paid[3] == 50   # the Free Hit buy is ignored (squad reverted)


def test_free_hit_week_uses_the_squad_before_it():
    history = {"chips": [{"name": "freehit", "event": 13}]}
    assert sq.squad_event({"current_event": 13}, history) == 12
    assert sq.squad_event({"current_event": 13}, {"chips": []}) == 13
    assert sq.squad_event({"current_event": None}, {"chips": []}) is None


def test_best_xi_is_legal_and_optimal():
    squad = make_squad()
    xi, bench = sq.best_xi(squad)
    picked = squad.set_index("id").loc[xi, "position"].value_counts()
    assert len(xi) == 11 and len(bench) == 4
    assert picked["GKP"] == 1 and picked["DEF"] >= 3 and picked["MID"] >= 2 and picked["FWD"] >= 1
    # Best: GK 4, DEF 5+4+3, MID 6+5.5+5+4.5, FWD 7+2+1.5 = 47.5 (3-4-3 beats 4-4-2 by 0.5)
    assert sum(squad.set_index("id").loc[xi, "xp_next"]) == pytest.approx(47.5)
    assert bench[0] == 2   # the spare keeper goes first on the bench


def test_captain_is_the_top_scorer():
    squad = make_squad()
    xi, _ = sq.best_xi(squad)
    captain, vice = sq.captain_pick(squad, xi)
    assert (captain, vice) == (13, 8)   # the 7-point forward, then the 6-point midfielder
    assert sq.projected_points(squad, xi, captain) == pytest.approx(47.5 + 7.0)


def test_lineup_changes():
    squad = make_squad()
    xi, _ = sq.best_xi(squad)
    bring_in, drop = sq.lineup_changes(squad, xi)
    # As picked, slots 1-11 are both keepers, all five defenders and four midfielders (no forward)
    assert set(bring_in) == {13, 14, 15} and set(drop) == {2, 6, 7}
    assert len(bring_in) == len(drop)


def players_pool(squad):
    extra = pd.DataFrame([
        {"id": 100, "position": "MID", "team": 20, "xp_next": 8.0, "xp_5": 40.0, "price": 5.0, "minutes": 900,
         "available": 1.0, "status": "a"},
        {"id": 101, "position": "MID", "team": 20, "xp_next": 9.0, "xp_5": 45.0, "price": 12.0, "minutes": 900,
         "available": 1.0, "status": "a"},  # too expensive
        {"id": 102, "position": "GKP", "team": 21, "xp_next": 6.0, "xp_5": 30.0, "price": 4.0, "minutes": 900,
         "available": 1.0, "status": "a"},
        {"id": 103, "position": "FWD", "team": 1, "xp_next": 9.0, "xp_5": 45.0, "price": 5.0, "minutes": 900,
         "available": 1.0, "status": "a"},  # team 1 already has three players
    ])
    owned = squad.assign(minutes=900, available=1.0, status="a")
    return pd.concat([owned, extra], ignore_index=True)


def test_transfers_respect_budget_and_club_limit_and_value_the_xi():
    squad = make_squad()
    squad.loc[squad["id"].isin([3, 4]), "team"] = 1  # team 1 now has ids 1, 3, 4
    options = sq.transfer_options(squad, players_pool(squad), bank=0.0, min_minutes=0)
    ins = [o["in"] for o in options]
    assert 101 not in ins          # can't afford it
    assert 103 not in ins          # would be a fourth team-1 player
    assert ins[0] == 100           # the affordable midfielder is the biggest gain
    assert options[0]["gain"] > 0
    # The new keeper (30 pts) would start over the current one (20), so the gain is the XI's +10
    # plus a little for the old keeper as cover: well short of the raw 27.5-point difference
    keeper = next(o for o in options if o["in"] == 102)
    assert keeper["gain"] < 0.5 * (30.0 - 2.5)


def test_no_affordable_players_does_not_crash():
    squad = make_squad()
    pool = players_pool(squad)
    pool.loc[pool["id"] >= 100, "price"] = 50.0
    assert sq.transfer_options(squad, pool, bank=0.0, min_minutes=0) == []


def test_transfer_verdict():
    assert "free transfer" in sq.transfer_verdict(3.0, 1)
    assert "Worth" in sq.transfer_verdict(7.0, 0)
    assert "Not worth" in sq.transfer_verdict(5.0, 0)


def test_squad_event_for_new_teams_and_double_free_hit():
    # Created since the last deadline: no published squad yet, so don't ask for one
    assert sq.squad_event({"current_event": 13, "started_event": 14, "entered_events": []}, {"chips": []}) is None
    assert sq.squad_event({"current_event": 13, "started_event": 11, "entered_events": [11, 12, 13]},
                          {"chips": []}) == 13
    # Free Hits in back-to-back weeks: step back past both
    chips = {"chips": [{"name": "freehit", "event": 19}, {"name": "freehit", "event": 20}]}
    assert sq.squad_event({"current_event": 20}, chips) == 18


def test_mid_season_team_pays_the_price_when_it_joined():
    players = pd.DataFrame({"id": [1, 2], "now_cost": [60, 80], "cost_change_start": [10, 0]})
    rows = [{"round": 10, "value": 52}, {"round": 11, "value": 55}, {"round": 11, "value": 55},
            {"round": 12, "value": 57}]
    assert sq.price_at(rows, 11) == 55
    assert sq.price_at(rows, 13) is None
    paid = sq.purchase_costs([1, 2], [{"element_in": 2, "element_in_cost": 78, "event": 12, "time": "t"}],
                             {"chips": []}, players, joined_prices={1: 55})
    assert paid == {1: 55, 2: 78}   # joined price, not the start-of-season 50; a transfer still wins


def test_current_lineup_auto_subs_and_passes_the_armband():
    squad = make_squad()
    squad["available"] = 1.0
    squad.loc[squad["id"] == 3, "available"] = 0.0   # the captain (a starting defender) is out
    # A legal 4-4-2 as picked; bench: spare keeper, then DEF 7, MID 12, FWD 15
    order = [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14, 2, 7, 12, 15]
    squad["slot"] = squad["id"].map({pid: slot for slot, pid in enumerate(order, start=1)})
    squad.loc[squad["id"] == 7, "available"] = 0.0    # first outfield sub is out too: skip him
    xi, captain = sq.current_lineup(squad)
    assert 3 not in xi and captain == 8               # vice takes the armband
    assert 12 in xi and 7 not in xi and len(xi) == 11  # next bench player who plays and keeps it legal
    squad.loc[squad["id"] == 8, "available"] = 0.0    # vice out too: no captain points
    assert sq.current_lineup(squad)[1] is None


def test_a_captain_without_a_match_gives_up_his_place():
    squad = make_squad().assign(available=1.0)
    order = [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14, 2, 7, 12, 15]
    squad["slot"] = squad["id"].map({pid: slot for slot, pid in enumerate(order, start=1)})
    assert 3 in sq.current_lineup(squad)[0]
    playing = set(squad["team"]) - {1}                # club 1 (keeper 1 and captain 3) has a blank
    xi, captain = sq.current_lineup(squad, playing)
    assert captain == 8 and not {1, 3} & set(xi) and {2, 7} <= set(xi)


def test_with_four_from_one_club_the_next_sale_is_one_of_them():
    squad = make_squad()
    squad.loc[squad["id"].isin([3, 4, 8, 13]), "team"] = 40
    pool = players_pool(squad)
    options = sq.transfer_options(squad, pool, bank=5.0, min_minutes=0)
    assert options and {o["out"] for o in options} <= {3, 4, 8, 13}
    by_id = pool.set_index("id")
    assert sq.best_swap(squad, by_id.loc[100].to_dict() | {"id": 100}, bank=5.0)[0] == 8
    keeper = by_id.loc[102].to_dict() | {"id": 102}   # none of the four is a keeper
    assert sq.best_swap(squad, keeper, bank=5.0) == (None, None)
    assert sq.swap_blocker(squad, keeper, bank=5.0) == "over"


def test_the_next_transfer_starts_from_the_team_after_the_first():
    squad = make_squad()
    pool = players_pool(squad)
    path = sq.transfer_path(squad, pool, bank=0.0, steps=5, min_minutes=0)
    first = sq.transfer_options(squad, pool, 0.0, min_minutes=0)[0]
    assert (path[0]["out"], path[0]["in"]) == (first["out"], first["in"])
    before, bank = squad, 0.0
    for step in path:
        after = step["squad"]
        assert set(after["id"]) == set(before["id"]) - {step["out"]} | {step["in"]}
        assert after["position"].value_counts().to_dict() == squad["position"].value_counts().to_dict()
        sold = before.set_index("id").at[step["out"], "sell"]
        paid = after.set_index("id").at[step["in"], "sell"]
        assert step["bank_after"] == pytest.approx(bank + sold - paid) and step["bank_after"] >= 0
        assert after["team"].value_counts().max() <= 3
        assert step["gain"] == pytest.approx(sq.squad_strength(sq._rows(after, "xp_5"))
                                             - sq.squad_strength(sq._rows(before, "xp_5")))
        before, bank = after, step["bank_after"]
    bought = [step["in"] for step in path]
    assert len(set(bought)) == len(bought) and not set(bought) & {step["out"] for step in path}
    assert len(sq.transfer_path(squad, pool, bank=0.0, steps=1, min_minutes=0)) == 1


def test_transfer_search_keeps_second_best_target_when_best_is_taken():
    squad = make_squad()
    pool = players_pool(squad)
    pool = pool[pool["id"] != 103]
    # A second affordable midfielder: if 100 is the best buy for every midfielder sold, another
    # midfielder should still be offered 101-style rather than dropped
    extra = pd.DataFrame([{"id": 104, "position": "MID", "team": 22, "xp_next": 7.0, "xp_5": 35.0, "price": 5.0,
                           "minutes": 900, "available": 1.0, "status": "a"}])
    options = sq.transfer_options(squad, pd.concat([pool, extra], ignore_index=True), bank=0.0, min_minutes=0)
    ins = [o["in"] for o in options]
    outs = [o["out"] for o in options]
    assert 100 in ins and 104 in ins
    assert len(set(ins)) == len(ins) and len(set(outs)) == len(outs)


def test_best_swap_matches_my_team_and_respects_budget_and_clubs():
    squad = make_squad()
    squad.loc[squad["id"].isin([3, 4]), "team"] = 1  # team 1 now has ids 1, 3, 4
    pool = players_pool(squad)
    options = {o["in"]: o for o in sq.transfer_options(squad, pool, bank=0.0, min_minutes=0)}
    by_id = pool.set_index("id")
    out, gain = sq.best_swap(squad, by_id.loc[100].to_dict() | {"id": 100}, bank=0.0)
    assert (out, gain) == (options[100]["out"], pytest.approx(options[100]["gain"]))  # same number as My team
    assert sq.best_swap(squad, by_id.loc[101].to_dict() | {"id": 101}, bank=0.0) == (None, None)  # too dear
    assert sq.best_swap(squad, by_id.loc[103].to_dict() | {"id": 103}, bank=0.0) == (None, None)  # 4th from team 1


def test_swap_blocker_tells_budget_from_the_club_limit():
    mine = pd.DataFrame({"id": [1, 2, 3, 4], "position": ["MID", "DEF", "DEF", "DEF"], "team": [9, 5, 5, 5],
                       "sell": [5.0, 4.0, 4.0, 4.0]})
    cheap_club5 = {"position": "MID", "team": 5, "price": 5.0}
    pricey = {"position": "MID", "team": 7, "price": 9.0}
    assert sq.swap_blocker(mine, cheap_club5, bank=0.5) == "club"
    assert sq.swap_blocker(mine, pricey, bank=0.5) == "budget"
