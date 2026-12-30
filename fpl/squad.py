"""Your FPL squad: who to start, who to captain, and which transfers gain the most.

Uses only public FPL data for a team ID: the latest picks, the bank, the chips played and the
transfer history (which gives purchase prices, so selling prices can be worked out). Moves made
for the coming gameweek stay private until its deadline, so the squad is the last one FPL shows.
"""
from itertools import product

import pandas as pd

HIT = 4                       # points a transfer costs beyond your free ones
MAX_PER_CLUB = 3
FORMATION_LIMITS = {"DEF": (3, 5), "MID": (2, 5), "FWD": (1, 3)}  # outfield players in the XI
POSITION_ORDER = {"GKP": 0, "DEF": 1, "MID": 2, "FWD": 3}


# --- Loading ------------------------------------------------------------------------------
def squad_event(entry, history):
    """The gameweek whose picks describe the squad you'll carry into the next deadline. After a
    Free Hit the squad reverts, so step back past Free Hit weeks. None when FPL hasn't published a
    squad for this team yet (pre-season, or a team created since the last deadline)."""
    event = entry.get("current_event")
    chips = {c["event"]: c["name"] for c in history.get("chips", [])}
    while event and chips.get(event) == "freehit":
        event -= 1
    if not event or event < (entry.get("started_event") or 1):
        return None
    entered = entry.get("entered_events")
    if entered is not None and event not in entered:
        return None
    return event


def selling_price(now_cost, purchase_cost):
    """FPL's rule, in tenths of a million: you keep half of any rise (rounded down), all of a fall."""
    if now_cost <= purchase_cost:
        return now_cost
    return purchase_cost + (now_cost - purchase_cost) // 2


def bought_prices(transfers, history):
    """{player id: price of the latest transfer in, in tenths}, ignoring Free Hit weeks (the squad
    reverts after them)."""
    freehit_events = {c["event"] for c in history.get("chips", []) if c["name"] == "freehit"}
    paid = {}
    for t in sorted(transfers, key=lambda t: t.get("time") or ""):
        if t["event"] not in freehit_events:
            paid[t["element_in"]] = t["element_in_cost"]
    return paid


def price_at(gameweek_rows, event):
    """A player's price (tenths) in a gameweek, from element-summary history rows; None if unknown."""
    rows = sorted((r for r in gameweek_rows if r.get("round", 0) >= event), key=lambda r: r["round"])
    return int(rows[0]["value"]) if rows else None


def purchase_costs(squad_ids, transfers, history, players, joined_prices=None):
    """{player id: price paid, in tenths}. The last transfer in wins. Players in the squad the team
    started with cost their price in the gameweek it joined (joined_prices, for teams that started
    after GW1) or else the start-of-season price."""
    paid = bought_prices(transfers, history)
    joined_prices = joined_prices or {}
    start = (players["now_cost"] - players["cost_change_start"]).astype(int)
    start_cost = dict(zip(players["id"], start))
    return {pid: int(paid.get(pid) or joined_prices.get(pid) or start_cost.get(pid, 0)) for pid in squad_ids}


def squad_table(picks, players, transfers, history, joined_prices=None):
    """One row per squad player with the model's numbers plus pick details and selling price."""
    rows = pd.DataFrame(picks)[["element", "position", "is_captain", "is_vice_captain"]]
    rows = rows.rename(columns={"element": "id", "position": "slot"})
    squad = rows.merge(players, on="id", how="left")
    paid = purchase_costs(squad["id"].tolist(), transfers, history, players, joined_prices)
    squad["paid"] = squad["id"].map(paid)
    squad["sell"] = [selling_price(int(n), int(p)) / 10 for n, p in zip(squad["now_cost"], squad["paid"])]
    squad["starting"] = squad["slot"] <= 11
    return squad.sort_values("slot").reset_index(drop=True)


# --- Line-up ------------------------------------------------------------------------------
FORMATIONS = [(d, m, f) for d, m, f in product(range(3, 6), range(2, 6), range(1, 4)) if d + m + f == 10]


def _best_xi(rows):
    """rows: [(id, position, points)]. Plain Python, because transfer search calls this hundreds of
    times. Returns (xi ids in position order, bench ids, xi total)."""
    ranked = {pos: sorted((r for r in rows if r[1] == pos), key=lambda r: -r[2]) for pos in POSITION_ORDER}
    best, best_total = None, float("-inf")
    for d, m, f in FORMATIONS:
        counts = (("GKP", 1), ("DEF", d), ("MID", m), ("FWD", f))
        if any(len(ranked[p]) < n for p, n in counts):
            continue
        chosen = [r for p, n in counts for r in ranked[p][:n]]
        total = sum(r[2] for r in chosen)
        if total > best_total + 1e-9:
            best, best_total = chosen, total
    if best is None:
        return [], [r[0] for r in rows], 0.0
    xi_ids = {r[0] for r in best}
    rest = [r for r in rows if r[0] not in xi_ids]
    bench = ([r[0] for r in rest if r[1] == "GKP"]
             + [r[0] for r in sorted((r for r in rest if r[1] != "GKP"), key=lambda r: -r[2])])
    return [r[0] for r in best], bench, best_total


def _rows(squad, score):
    return list(zip(squad["id"], squad["position"], squad[score].astype(float)))


def best_xi(squad, score="xp_next"):
    """The highest-scoring legal XI (1 keeper, 3-5 DEF, 2-5 MID, 1-3 FWD) and a bench order:
    the spare keeper first, then outfield players by expected points. Returns (xi ids, bench ids)."""
    xi, bench, _ = _best_xi(_rows(squad, score))
    return xi, bench


def captain_pick(squad, xi, score="xp_next"):
    """Captain and vice: the two highest expected scorers in the XI."""
    order = squad[squad["id"].isin(xi)].sort_values(score, ascending=False)["id"].tolist()
    return (order + [None, None])[:2]


def projected_points(squad, xi, captain, score="xp_next"):
    """Expected points for an XI with a captain (counted twice)."""
    pts = squad.set_index("id")[score]
    return float(sum(pts[i] for i in xi) + (pts[captain] if captain in pts else 0))


def _plays(row):
    return getattr(row, "available", 1) > 0


def current_lineup(squad, playing=None):
    """Your XI and captain as FPL would play them: a starter with no chance of playing is replaced
    by the first bench player who can play and keeps the formation legal (keeper for keeper), and
    if the captain won't play the vice takes the armband. playing: the team ids with a match that gameweek
    (a fit player whose club has none doesn't play either). Returns (xi ids, captain id or None)."""
    if playing is not None:
        squad = squad.assign(available=squad["available"].where(squad["team"].isin(playing), 0))
    ordered = list(squad.sort_values("slot").itertuples())
    xi, bench = ordered[:11], ordered[11:]
    used = set()
    for i, starter in enumerate(xi):
        if _plays(starter):
            continue
        for sub in bench:
            if sub.id in used or not _plays(sub) or (sub.position == "GKP") != (starter.position == "GKP"):
                continue
            trial = [p.position for p in xi[:i] + [sub] + xi[i + 1:]]
            if all(lo <= trial.count(pos) <= hi for pos, (lo, hi) in FORMATION_LIMITS.items()):
                xi[i] = sub
                used.add(sub.id)
                break
    by_id = {p.id: p for p in ordered}
    xi_ids = [p.id for p in xi]
    captain = next((p.id for p in ordered if p.is_captain), None)
    vice = next((p.id for p in ordered if p.is_vice_captain), None)
    for choice in (captain, vice):
        if choice is not None and choice in xi_ids and _plays(by_id[choice]):
            return xi_ids, choice
    return xi_ids, None


def lineup_changes(squad, xi):
    """Who to bring onto the pitch and who to drop to the bench, versus the team as picked."""
    current = set(squad.loc[squad["starting"], "id"])
    return [i for i in xi if i not in current], [i for i in current if i not in set(xi)]


# --- Transfers ----------------------------------------------------------------------------
BENCH_WEIGHT = 0.1  # bench players only score when a starter drops out


def squad_strength(rows):
    """What a squad is worth over the window: its best XI, plus the captain's points again (the
    best scorer in the XI), plus a little for the bench as cover. rows: [(id, position, points)].
    Upgrading a bench player barely moves this, on purpose."""
    xi, bench, total = _best_xi(rows)
    if not xi:
        return 0.0
    pts = {r[0]: r[2] for r in rows}
    return total + max(pts[i] for i in xi) + BENCH_WEIGHT * sum(pts[i] for i in bench)


def clubs_over_limit(squad):
    """Clubs you own more than three players from (a real-life move can do that). Until it's put right, FPL
    only accepts a transfer that sells one of them."""
    counts = squad["team"].value_counts()
    return set(counts[counts > MAX_PER_CLUB].index)


def transfer_options(squad, players, bank, score="xp_5", min_minutes=270, top=5, candidates=12):
    """The best single transfers. For each player you own, try the strongest affordable players in
    the same position (three-per-club rule respected) and measure how much each swap improves the
    squad's strength (best XI + captain + a little bench). Ranked by that gain."""
    owned = set(squad["id"])
    clubs = squad["team"].value_counts()
    over = clubs_over_limit(squad)
    pool = players[(~players["id"].isin(owned)) & (players["minutes"] >= min_minutes)
                   & (players["available"] >= 0.75) & (players["status"] != "u")]
    rows = _rows(squad, score)
    base = squad_strength(rows)
    pairs = []
    for out in squad.itertuples():
        if over and out.team not in over:
            continue
        budget = out.sell + bank
        same = pool[(pool["position"] == out.position) & (pool["price"] <= budget + 1e-9)]
        club_ok = pd.Series([clubs.get(t, 0) - (1 if t == out.team else 0) < MAX_PER_CLUB for t in same["team"]],
                            index=same.index, dtype=bool)  # a Series, so an empty mask still selects rows
        same = same[club_ok].sort_values(score, ascending=False).head(candidates)
        kept = [r for r in rows if r[0] != out.id]
        for cand in same.itertuples():
            gain = squad_strength(kept + [(cand.id, cand.position, float(getattr(cand, score)))]) - base
            if gain > 0.05:
                pairs.append({"out": out.id, "in": int(cand.id), "gain": gain,
                              "bank_after": round(budget - cand.price, 1)})
    # Best first, each player sold or bought at most once: the same striker shouldn't appear three
    # times, and a player's second-best target still shows if his best one is taken
    pairs.sort(key=lambda o: -o["gain"])
    used_out, used_in, options = set(), set(), []
    for o in pairs:
        if o["out"] not in used_out and o["in"] not in used_in:
            used_out.add(o["out"])
            used_in.add(o["in"])
            options.append(o)
    return options[:top]


def transfer_path(squad, players, bank, steps, min_minutes=270):
    """The best transfer, then the best one for the team you'd have after it, and so on: up to `steps`
    transfers, each with its gain, the bank it leaves and the squad after it.
    shortcut: the best single move each time, not the best set of moves; search sets if pairs turn out to
    beat it by enough to matter."""
    path = []
    for _ in range(steps):
        options = transfer_options(squad, players, bank, min_minutes=min_minutes, top=1)
        if not options:
            break
        move = options[0]
        slot = squad["id"] == move["out"]
        new = players[players["id"] == move["in"]].assign(
            sell=lambda d: d["price"], slot=squad.loc[slot, "slot"].iloc[0], starting=squad.loc[slot, "starting"].iloc[0],
            is_captain=False, is_vice_captain=False)
        squad = pd.concat([squad[~slot], new], ignore_index=True).sort_values("slot", ignore_index=True)
        players = players[~players["id"].isin([move["out"]])]  # selling a player to buy him back is no plan
        bank = move["bank_after"]
        path.append({**move, "squad": squad})
    return path


def best_swap(squad, cand, bank, score="xp_5"):
    """Which of your players a candidate should replace, and what it adds: (out id, gain) over the window,
    measured exactly as transfer_options measures it (squad strength: best XI + captain + a little bench),
    so Transfers and My team never quote different numbers for the same swap. (None, None) if no sale in
    that position pays for the candidate (selling price + bank) or the swap would break the club limit."""
    clubs = squad["team"].value_counts()
    over = clubs_over_limit(squad)
    rows = _rows(squad, score)
    base = squad_strength(rows)
    best = (None, None)
    for out in squad[squad["position"] == cand["position"]].itertuples():
        if over and out.team not in over:
            continue
        if cand["price"] > out.sell + bank + 1e-9:
            continue
        if clubs.get(cand["team"], 0) - (1 if out.team == cand["team"] else 0) >= MAX_PER_CLUB:
            continue
        kept = [r for r in rows if r[0] != out.id]
        gain = squad_strength(kept + [(cand["id"], cand["position"], float(cand[score]))]) - base
        if best[1] is None or gain > best[1]:
            best = (int(out.id), gain)
    return best


def swap_blocker(squad, cand, bank):
    """Why best_swap found no sale for a candidate: 'over' (you own four from one club, none of them in this
    position, and one has to go first), 'budget' (no player in that position sells for enough) or 'club'
    (every affordable swap would make four from his club)."""
    same = squad[squad["position"] == cand["position"]]
    over = clubs_over_limit(squad)
    if over:
        same = same[same["team"].isin(over)]
        if same.empty:
            return "over"
    if not (same["sell"] + bank + 1e-9 >= cand["price"]).any():
        return "budget"
    return "club"


def transfer_verdict(gain, free_transfers):
    """Plain advice for one transfer over the five-gameweek window."""
    if free_transfers >= 1:
        return "Use a free transfer" if gain >= 1 else "Marginal: worth it only if you'd waste the free transfer"
    net = gain - HIT
    return f"Worth a −{HIT} hit" if net >= 2 else f"Not worth a −{HIT} hit"
