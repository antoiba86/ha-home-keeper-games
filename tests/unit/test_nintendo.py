"""Unit tests for the Nintendo play time: the report, the day session, the consoles."""

from __future__ import annotations

import ex.activity as a
import ex.models as m
import ex.nintendo as n
import pytest

NOW = "2026-10-05T12:00:00+00:00"
DAY = "2026-10-05"
PLAYER = "sensor.alex_used_screen_time"


def _app(name, minutes, **extra) -> dict:
    return {"name": name, "playing_time": minutes, "image": "x", **extra}


def test_usage_apps_reads_each_game_once() -> None:
    reply = {
        "apps": [
            _app(" Mario Kart World ", 42),
            _app("Celeste", 0),
            _app("", 30),
            _app(None, 30),
            _app("Hades", "17.9"),
            _app("Pikmin 4", True),
            _app("Pikmin 4", "lots"),
            _app("Pikmin 4", None),
            _app("Tetris 99", float("inf")),
            "not an app",
            _app("mario kart world", 10),
            _app("Zelda", 2000),
            _app("Tetris", 1),
        ]
    }
    assert n.usage_apps(reply) == [
        {"title": "Mario Kart World", "minutes": 52},
        {"title": "Hades", "minutes": 17},
        {"title": "Zelda", "minutes": 1440},
        {"title": "Tetris", "minutes": 1},
    ]


def test_usage_apps_caps_the_sum_of_a_title() -> None:
    reply = {"apps": [_app("Hades", 1000), _app("HADES", 1000)]}
    assert n.usage_apps(reply) == [{"title": "Hades", "minutes": 1440}]


@pytest.mark.parametrize("reply", [None, [], {}, {"apps": None}, {"apps": "x"}])
def test_usage_apps_of_a_bad_reply_is_empty(reply) -> None:
    assert n.usage_apps(reply) == []


def _day(**data) -> dict:
    args = {
        "game_id": "g1",
        "person_id": "alex",
        "platform": "switch",
        "source": "nintendo",
        "day": DAY,
        "minutes": 42,
        "now": NOW,
        **data,
    }
    return m.build_day_session(**args)


def test_build_day_session_shape() -> None:
    session = _day()
    assert session == {
        "id": session["id"],
        "person_id": "alex",
        "game_id": "g1",
        "platform": "switch",
        "source": "nintendo",
        "external_id": None,
        "started_at": None,
        "ended_at": None,
        "date": DAY,
        "minutes": 42,
        "created_at": NOW,
    }
    assert session["id"]
    assert _day(minutes=1)["minutes"] == 1


@pytest.mark.parametrize(
    ("data", "key", "field"),
    [
        ({"minutes": 0}, "out_of_range", "minutes"),
        ({"minutes": 1441}, "out_of_range", "minutes"),
        ({"minutes": None}, "field_required", "minutes"),
        ({"platform": "atari_2600"}, "invalid_choice", "platform"),
        ({"source": "steam"}, "invalid_choice", "source"),
        ({"day": "soon"}, "invalid_date", "date"),
    ],
)
def test_build_day_session_refuses(data, key, field) -> None:
    with pytest.raises(m.LibraryError) as info:
        _day(**data)
    assert (info.value.key, info.value.placeholders["field"]) == (key, field)


def test_day_session_finds_the_session_of_the_day() -> None:
    mine = {**_day(), "id": "s1"}
    others = [
        {**_day(), "id": "s2", "source": "manual"},
        {**_day(), "id": "s3", "person_id": "bob"},
        {**_day(), "id": "s4", "game_id": "g2"},
        {**_day(), "id": "s5", "platform": "switch2"},
        {**_day(), "id": "s6", "date": "2026-10-04"},
    ]
    state = {"sessions": {s["id"]: s for s in [*others, mine]}}
    state["sessions"]["bad"] = "not a session"
    find = {
        "source": "nintendo",
        "person_id": "alex",
        "game_id": "g1",
        "platform": "switch",
        "day": DAY,
    }
    assert m.day_session(state, **find) == mine
    assert m.day_session(state, **{**find, "day": "2026-10-03"}) is None


def test_clean_consoles_keeps_a_nintendo_player_sensor() -> None:
    console = {
        "entity_id": PLAYER,
        "person_id": "alex",
        "platform": "switch2",
        "source": "nintendo",
    }
    raw = [
        console,
        {**console, "entity_id": "media_player.switch"},
        {**console, "entity_id": "sensor.other", "platform": "ps5"},
        {**console, "entity_id": "sensor.ps5", "source": "psn"},
        {**console, "entity_id": "sensor.none", "source": "manual"},
        {**console, "person_id": "bob"},
    ]
    assert a.clean_consoles(raw) == [console]
