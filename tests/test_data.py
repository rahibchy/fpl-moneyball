"""Checks for what happens when FPL can't be reached (no network: the requests are replaced)."""
import pytest
import requests

from fpl import data


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(data.time, "time", lambda: now[0])
    return now


def test_an_outage_keeps_the_last_good_data_and_retries_once_a_minute(monkeypatch, clock):
    calls, down = [], [False]

    def fetch():
        calls.append(clock[0])
        if down[0]:
            raise requests.ConnectionError
        return ({"n": len(calls)}, [])

    monkeypatch.setattr(data, "fetch_core", fetch)
    live = data.LiveCore()
    first = live.get()
    clock[0] += 3599
    assert live.get() is first and len(calls) == 1
    down[0] = True
    clock[0] += 1
    assert live.get() is first and live.failed and live.at == 1000      # old data, with its real time
    clock[0] += 59
    assert live.get() is first and len(calls) == 2                      # no second try within the minute
    down[0] = False
    clock[0] += 1
    assert live.get() is not first and not live.failed


def test_with_nothing_to_show_the_error_comes_at_once(monkeypatch, clock):
    calls = []

    def fetch():
        calls.append(1)
        raise requests.ConnectionError

    monkeypatch.setattr(data, "fetch_core", fetch)
    live = data.LiveCore()
    for _ in range(3):
        with pytest.raises(requests.RequestException):
            live.get()
    assert len(calls) == 1


def test_a_missing_price_history_is_an_error_not_a_guess(monkeypatch):
    answers = {"entry/7/": {"current_event": 12, "started_event": 5}, "entry/7/history/": {"chips": []},
               "entry/7/transfers/": [], "entry/7/event/12/picks/": {"picks": [{"element": 1}]}}

    def get(path, timeout=None):
        if path.startswith("element-summary"):
            raise requests.Timeout
        return answers[path]

    monkeypatch.setattr(data, "get_json", get)
    with pytest.raises(requests.RequestException):
        data.fetch_team(7)


def test_a_photo_that_could_not_be_checked_is_still_tried(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.Timeout

    monkeypatch.setattr(data.requests, "head", fail)
    assert data.resolve_photos([5]) == {5: data.PHOTO.format(code=5)}
