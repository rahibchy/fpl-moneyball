"""Fetching from the public FPL API, and the image URLs for players and teams.

The API is public but undocumented. Everything here runs on the server (the API sends no CORS
headers), and the app caches the results, so a page view never hits the API directly.
"""
from concurrent.futures import ThreadPoolExecutor

import requests

API = "https://fantasy.premierleague.com/api"
HEADERS = {"User-Agent": "fpl-moneyball (github.com/rahibchy/fpl-moneyball)"}

# Image CDNs (checked December 2026). A missing photo returns 403, not 404; see resolve_photos.
PHOTO = "https://resources.premierleague.com/premierleague25/photos/players/110x140/{code}.png"
PHOTO_LEGACY = "https://resources.premierleague.com/premierleague/photos/players/110x140/p{code}.png"
PHOTO_PLACEHOLDER = "https://resources.premierleague.com/premierleague25/photos/players/110x140/placeholder.png"
BADGE = "https://resources.premierleague.com/premierleague25/badges-alt/{code}.svg"  # FPL's dark-theme set
SHIRT = "https://fantasy.premierleague.com/dist/img/shirts/standard/shirt_{code}{gk}-110.png"


def get_json(path, timeout=30):
    response = requests.get(f"{API}/{path}", headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.json()


def fetch_core():
    """bootstrap-static (players, teams, gameweeks) and every fixture of the season."""
    return get_json("bootstrap-static/"), get_json("fixtures/")


def fetch_histories(player_ids, workers=4):
    """Per-gameweek history for a handful of players (element-summary), a few at a time.
    Returns {player id: list of gameweek rows}; a player whose request fails gets an empty list."""
    def one(pid):
        try:
            return pid, get_json(f"element-summary/{pid}/", timeout=15).get("history", [])
        except (requests.RequestException, ValueError):
            return pid, []

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(one, player_ids))


def resolve_photos(codes, workers=8):
    """{player code: photo URL}. Streamlit strips onerror handlers from HTML, so the fallback
    happens here: the current photo, then the older one, then FPL's own placeholder. Call it only
    for the few players shown as cards: it makes up to two HEAD requests per player."""
    def exists(url):
        try:
            return requests.head(url, headers=HEADERS, timeout=5).status_code == 200
        except requests.RequestException:
            return False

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
