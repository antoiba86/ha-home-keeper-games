"""Component tests: the Nintendo play time listener, the day session and the form."""

from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, ServiceCall, SupportsResponse
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.home_keeper_games.const import CONF_CONSOLES, CONF_CURRENCY

BOB = "p_bob"
EVENT = "home_keeper_games_{}".format
NINTENDO = "nintendo_parental_controls"


@pytest.fixture(autouse=True)
def _noon(freezer) -> None:
    """Start at noon in the time zone of the tests, so that no test passes midnight."""
    freezer.move_to("2026-12-19T20:00:00+00:00")


class FakeReport:
    """The usage report action of Nintendo Switch Parental Controls."""

    def __init__(self) -> None:
        self.apps: list[dict] = []
        self.calls: list[dict] = []
        self.error: Exception | None = None

    async def handle(self, call: ServiceCall) -> dict:
        self.calls.append(dict(call.data))
        if self.error is not None:
            raise self.error
        return {"apps": [dict(a) for a in self.apps]}


@pytest.fixture
def report(hass) -> FakeReport:
    fake = FakeReport()
    hass.services.async_register(
        NINTENDO,
        "player_usage_report",
        fake.handle,
        supports_response=SupportsResponse.ONLY,
    )
    return fake


@pytest.fixture
def player(hass) -> tuple[str, str]:
    """A player sensor of Nintendo Switch Parental Controls, and its device id."""
    source = MockConfigEntry(domain=NINTENDO)
    source.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=source.entry_id, identifiers={(NINTENDO, "switch_1")}
    )
    entity = er.async_get(hass).async_get_or_create(
        "sensor",
        NINTENDO,
        "switch_1_player_1_player_playing_time",
        config_entry=source,
        device_id=device.id,
        suggested_object_id="alex_used_screen_time",
    )
    return entity.entity_id, device.id


async def _watch(hass, entry, entity_id: str, platform: str = "switch") -> None:
    console = {
        "entity_id": entity_id,
        "person_id": BOB,
        "platform": platform,
        "source": "nintendo",
    }
    options = {**entry.options, CONF_CONSOLES: [console]}
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()


async def _set(hass, entity_id: str, minutes: str) -> None:
    hass.states.async_set(entity_id, minutes)
    await hass.async_block_till_done()


def _sessions(entry) -> list[dict]:
    return list(entry.runtime_data.store.state["sessions"].values())


def _app(name: str, minutes: int) -> dict:
    return {"name": name, "playing_time": minutes, "image": "", "whitelisted": False}


async def test_the_report_sets_1_session_for_each_game_and_day(
    hass, setup_entry, report, player, freezer
) -> None:
    entity_id, device_id = player
    logged = async_capture_events(hass, EVENT("session_logged"))
    updated = async_capture_events(hass, EVENT("session_updated"))
    await _watch(hass, setup_entry, entity_id)
    report.apps = [_app("Mario Kart World", 30), _app("Home Menu", 0)]
    await _set(hass, entity_id, "30")
    assert report.calls == [{"device_id": device_id, "entity_id": entity_id}]
    store = setup_entry.runtime_data.store
    [game] = store.state["games"].values()
    assert (game["title"], game["needs_details"]) == ("Mario Kart World", True)
    [copy] = store.state["copies"].values()
    assert (copy["platform"], copy["format"]) == ("switch", "digital")
    [session] = _sessions(setup_entry)
    assert (session["source"], session["minutes"], session["started_at"]) == (
        "nintendo",
        30,
        None,
    )
    assert len(logged) == 1 and updated == []
    row = store.progress_row(BOB, game["id"], "switch")
    assert (row["play_status"], row["playtime_minutes"]) == ("playing", 30)

    # A change in the cooldown waits for its end, then reads 1 more time.
    report.apps = [_app("Mario Kart World", 45)]
    await _set(hass, entity_id, "45")
    assert len(report.calls) == 1
    freezer.tick(timedelta(minutes=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(report.calls) == 2
    [session] = _sessions(setup_entry)
    assert session["minutes"] == 45
    assert [e.data["minutes"] for e in updated] == [45]
    assert store.progress_row(BOB, game["id"], "switch")["playtime_minutes"] == 45

    # The same minutes change nothing.
    freezer.tick(timedelta(minutes=5))
    async_fire_time_changed(hass)
    await _set(hass, entity_id, "46")
    assert len(report.calls) == 3 and len(updated) == 1
    assert len(logged) == 1


async def test_a_known_title_matches_and_a_new_day_adds_a_session(
    hass, setup_entry, report, player, call, freezer
) -> None:
    entity_id, _device = player
    hades = (await call("add_game", {"title": "Hades"}))["game"]
    await _watch(hass, setup_entry, entity_id, "switch2")
    report.apps = [_app("HADES", 20)]
    await _set(hass, entity_id, "20")
    # The pass 30 s after the start runs at this tick, and reads the next day.
    report.apps = [_app("Hades", 15)]
    freezer.tick(timedelta(days=1))
    async_fire_time_changed(hass)
    await _set(hass, entity_id, "15")
    sessions = sorted(_sessions(setup_entry), key=lambda s: s["date"])
    assert [(s["game_id"], s["minutes"]) for s in sessions] == [
        (hades["id"], 20),
        (hades["id"], 15),
    ]
    assert sessions[0]["date"] != sessions[1]["date"]
    store = setup_entry.runtime_data.store
    assert store.progress_row(BOB, hades["id"], "switch2")["playtime_minutes"] == 35
    assert len(store.state["games"]) == 1


async def test_an_unknown_state_a_failed_report_and_no_device_do_nothing(
    hass, setup_entry, report, player, freezer, caplog
) -> None:
    entity_id, _device = player
    await _watch(hass, setup_entry, entity_id)
    report.apps = [_app("Hades", 20)]
    await _set(hass, entity_id, "unavailable")
    assert report.calls == []
    report.error = HomeAssistantError("Nintendo is down")
    await _set(hass, entity_id, "20")
    assert len(report.calls) == 1 and _sessions(setup_entry) == []
    assert "Cannot read the play time" in caplog.text

    registry = er.async_get(hass)
    loose = registry.async_get_or_create("sensor", "demo", "loose").entity_id
    await _watch(hass, setup_entry, loose)
    await _set(hass, loose, "5")
    assert len(report.calls) == 1
    assert f"The Nintendo player sensor {loose} has no device" in caplog.text


async def test_a_pass_runs_after_the_start(
    hass, setup_entry, report, player, freezer
) -> None:
    entity_id, _device = player
    hass.set_state(CoreState.not_running)
    report.apps = [_app("Hades", 12)]
    await _watch(hass, setup_entry, entity_id)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert report.calls == []
    freezer.tick(timedelta(seconds=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(report.calls) == 1
    [session] = _sessions(setup_entry)
    assert session["minutes"] == 12


async def test_the_psn_listener_skips_a_nintendo_console(
    hass, setup_entry, report, player
) -> None:
    entity_id, _device = player
    await _watch(hass, setup_entry, entity_id)
    assert setup_entry.runtime_data.activity.consoles == []
    assert [c["entity_id"] for c in setup_entry.runtime_data.nintendo.consoles] == [
        entity_id
    ]


async def test_set_day_session_keeps_the_most_minutes(setup_entry, call) -> None:
    store = setup_entry.runtime_data.store
    game = (await call("add_game", {"title": "Celeste"}))["game"]
    args = {
        "game_id": game["id"],
        "person_id": BOB,
        "platform": "switch",
        "source": "nintendo",
        "day": "2026-10-05",
    }
    assert await store.set_day_session(**args, minutes=0) is None
    first = await store.set_day_session(**args, minutes=40)
    assert first["minutes"] == 40
    assert (await store.set_day_session(**args, minutes=10))["minutes"] == 40
    assert (await store.set_day_session(**args, minutes=2000))["minutes"] == 1440
    assert len(_sessions(setup_entry)) == 1
    row = store.progress_row(BOB, game["id"], "switch")
    assert row["playtime_minutes"] == 1440


async def test_options_add_a_nintendo_player(hass, setup_entry, player) -> None:
    entity_id, _device = player
    flows = hass.config_entries.options
    result = await flows.async_init(setup_entry.entry_id)
    result = await flows.async_configure(result["flow_id"], {CONF_CURRENCY: "eur"})
    result = await flows.async_configure(
        result["flow_id"], {"entity_id": entity_id, "person_id": BOB, "platform": "ps5"}
    )
    assert result["errors"] == {"base": "console_platform"}
    result = await flows.async_configure(
        result["flow_id"],
        {"entity_id": "media_player.ps5", "person_id": BOB, "platform": "switch"},
    )
    assert result["errors"] == {"base": "console_platform"}
    result = await flows.async_configure(
        result["flow_id"],
        {"entity_id": entity_id, "person_id": BOB, "platform": "switch2"},
    )
    assert result["step_id"] == "psn"
    result = await flows.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert setup_entry.options[CONF_CONSOLES] == [
        {
            "entity_id": entity_id,
            "person_id": BOB,
            "platform": "switch2",
            "source": "nintendo",
        }
    ]
