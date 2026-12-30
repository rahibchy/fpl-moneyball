"""Fetching from the public FPL API, and the image URLs for players and teams.

The API is public but undocumented. Everything here runs on the server (the API sends no CORS
headers), and the app caches the results, so a page view never hits the API directly.
"""
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

API = "https://fantasy.premierleague.com/api"
HEADERS = {"User-Agent": "fpl-moneyball (github.com/rahibchy/fpl-moneyball)"}

# Image CDNs (checked December 2026). A missing photo returns 403, not 404; see resolve_photos.
PHOTO = "https://resources.premierleague.com/premierleague25/photos/players/110x140/{code}.png"
PHOTO_LEGACY = "https://resources.premierleague.com/premierleague/photos/players/110x140/p{code}.png"
PHOTO_PLACEHOLDER = "https://resources.premierleague.com/premierleague25/photos/players/110x140/placeholder.png"
# The standard badge set: the "badges-alt" set is drawn for dark pages, and its Spurs, Liverpool and Forest
# badges are white or blank on a light page
BADGE = "https://resources.premierleague.com/premierleague25/badges/{code}.svg"
SHIRT = "https://fantasy.premierleague.com/dist/img/shirts/standard/shirt_{code}{gk}-110.png"


def get_json(path, timeout=10):
    response = requests.get(f"{API}/{path}", headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.json()


def fetch_core():
    """bootstrap-static (players, teams, gameweeks) and every fixture of the season."""
    return get_json("bootstrap-static/"), get_json("fixtures/")


class LiveCore:
    """fetch_core, refreshed once an hour. While FPL can't be reached, the last good copy stands in and FPL is
    tried again at most once a minute, so an outage neither empties the page nor makes every visitor wait."""
    FRESH, RETRY = 3600, 60  # seconds

    def __init__(self):
        self.core, self.at, self.failed = None, None, None
        self.lock = threading.Lock()

    def get(self):
        with self.lock:
            now = time.time()
            due = self.at is None or now - self.at >= self.FRESH
            if due and (self.failed is None or now - self.failed >= self.RETRY):
                try:
                    self.core, self.at, self.failed = fetch_core(), now, None
                except (requests.RequestException, ValueError):
                    logging.getLogger(__name__).exception("Fetching from FPL failed")
                    self.failed = time.time()
            if self.core is None:
                raise requests.ConnectionError("FPL can't be reached")
            return self.core


def fetch_histories(player_ids, workers=4):
    """Per-gameweek history for a handful of players (element-summary), a few at a time.
    Returns {player id: list of gameweek rows}; a player whose request fails gets None."""
    def one(pid):
        try:
            return pid, get_json(f"element-summary/{pid}/", timeout=15).get("history", [])
        except (requests.RequestException, ValueError):
            return pid, None

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(one, player_ids))


def fetch_live(events, workers=6):
    """Every player's stats for each gameweek in events (event/{gw}/live): {gameweek: JSON}. One request a
    gameweek, so a whole season is under 40 requests."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(zip(events, pool.map(lambda gw: get_json(f"event/{gw}/live/"), events)))


def fetch_team_picks(team_id, events, workers=6):
    """A team's picks for each gameweek in events: {gameweek: JSON or None}. None for a gameweek before the
    team started (FPL answers 404)."""
    def one(gw):
        try:
            return get_json(f"entry/{int(team_id)}/event/{gw}/picks/", timeout=15)
        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code == 404:
                return None
            raise

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(zip(events, pool.map(one, events)))


class TeamNotFound(Exception):
    pass


def fetch_team(team_id):
    """Public data for one FPL team: entry summary, season history (with chips), transfer history,
    and the picks that describe the squad going into the next deadline."""
    from fpl import squad  # local import keeps data.py free of model code at import time

    team_id = int(team_id)
    try:
        entry = get_json(f"entry/{team_id}/", timeout=15)
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code == 404:
            raise TeamNotFound(team_id) from error
        raise
    history = get_json(f"entry/{team_id}/history/", timeout=15)
    transfers = get_json(f"entry/{team_id}/transfers/", timeout=15)
    event = squad.squad_event(entry, history)
    picks = get_json(f"entry/{team_id}/event/{event}/picks/", timeout=15) if event else None
    # A team that started after GW1 bought its first squad at that gameweek's prices
    joined = entry.get("started_event") or 1
    joined_prices = {}
    if picks and joined > 1:
        bought = squad.bought_prices(transfers, history)
        held = [p["element"] for p in picks["picks"] if p["element"] not in bought]
        for pid, rows in fetch_histories(held).items():
            if rows is None:  # guessing his price would give a wrong budget without saying so
                raise requests.ConnectionError(f"No price history for player {pid}")
            value = squad.price_at(rows, joined)
            if value:
                joined_prices[pid] = value
    return {"entry": entry, "history": history, "transfers": transfers, "picks": picks, "event": event,
            "joined_event": joined, "joined_prices": joined_prices}


def resolve_photos(codes, workers=8):
    """{player code: photo URL}. Streamlit strips onerror handlers from HTML, so the fallback
    happens here: the current photo, then the older one, then FPL's own placeholder. When the check itself
    fails the photo is assumed to be there, since the answer is kept for a day. Call it only
    for the few players shown as cards: it makes up to two HEAD requests per player."""
    def exists(url):
        try:
            return requests.head(url, headers=HEADERS, timeout=5).status_code == 200
        except requests.RequestException:
            return True

    def one(code):
        for pattern in (PHOTO, PHOTO_LEGACY):
            url = pattern.format(code=code)
            if exists(url):
                return code, url
        return code, PHOTO_PLACEHOLDER

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(one, codes))


def badge_url(team_code):
    return BADGE.format(code=team_code)


def shirt_url(team_code, goalkeeper=False):
    return SHIRT.format(code=team_code, gk="_1" if goalkeeper else "")
