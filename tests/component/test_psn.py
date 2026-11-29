"""Component tests: the PSN accounts options step and the PSN sync.

The 2 calls of ``psn_client`` are fakes, so no test goes to PSN.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.home_keeper_games import psn_client
from custom_components.home_keeper_games.const import (
    CONF_PSN_ACCOUNTS,
    CONF_PSN_NPSSO,
    DOMAIN,
)
from custom_components.home_keeper_games.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.home_keeper_games.models import LibraryError

BOB = "p_bob"
CAROL = "p_carol"
TOKEN = "b" * 64
NEW_TOKEN = "n" * 64
TROPHIES = {
    "progress": 40,
    "earned": {"bronze": 10, "silver": 2, "gold": 1, "platinum": 0},
    "defined": {"bronze": 30, "silver": 8, "gold": 3, "platinum": 1},
}


def _data(**extra: Any) -> dict[str, Any]:
    """The reply of a fake ``psn_client.fetch``: 1 PS5 game with trophies."""
    return {
        "titles": [
            {
                "title_id": "PPSA01",
                "name": "Astro Bot",
                "category": "ps5_native_game",
                "play_seconds": 2 * 3600,
                "first_played": "2026-10-01T20:00:00+00:00",
                "last_played": "2026-11-28T21:00:00+00:00",
            },
            {"title_id": "PPSA99", "name": "Netflix", "category": "unknown"},
        ],
        "trophies": {"NPWR01": TROPHIES},
        "found": {"PPSA01": "NPWR01"},
        "checked": ["PPSA01"],
        **extra,
    }


class FakePsn:
    """The fakes of ``check_token`` and ``fetch``, with the calls they got."""

    def __init__(self) -> None:
        self.fetch_reply: dict[str, Any] | Exception = _data()
        self.check_reply: str | Exception = "BobPlays"
        self.fetches: list[tuple[str, set[str]]] = []
        self.checks: list[str] = []

    def fetch(self, npsso: str, known: set[str]) -> dict[str, Any]:
        self.fetches.append((npsso, set(known)))
        if isinstance(self.fetch_reply, Exception):
            raise self.fetch_reply
        return self.fetch_reply

    def check_token(self, npsso: str) -> str:
        self.checks.append(npsso)
        if isinstance(self.check_reply, Exception):
            raise self.check_reply
        return self.check_reply


@pytest.fixture
def fake_psn(monkeypatch) -> FakePsn:
    fake = FakePsn()
    monkeypatch.setattr(psn_client, "fetch", fake.fetch)
    monkeypatch.setattr(psn_client, "check_token", fake.check_token)
    return fake


@pytest.fixture
async def psn_entry(hass, persons, hk_entry, fake_psn) -> MockConfigEntry:
    """The library with the PSN account of Bob. The first sync runs at setup."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Home Keeper Games",
        data={CONF_PSN_NPSSO: {BOB: TOKEN}},
        options={
            "currency": "EUR",
            CONF_PSN_ACCOUNTS: [{"person_id": BOB, "online_id": "BobPlays"}],
        },
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert fake_psn.fetches == []
    await _first_pass(hass)
    return entry


async def _first_pass(hass) -> None:
    """Let the first pass run: it waits 30 seconds after the start."""
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done()


def _store(entry) -> Any:
    return entry.runtime_data.store


def _game(entry, title: str) -> dict[str, Any]:
    games = [g for g in _store(entry).state["games"].values() if g["title"] == title]
    assert len(games) == 1
    return games[0]


async def _psn_step(hass, entry) -> dict[str, Any]:
    flows = hass.config_entries.options
    result = await flows.async_init(entry.entry_id)
    result = await flows.async_configure(result["flow_id"], {"currency": "EUR"})
    result = await flows.async_configure(result["flow_id"], {})
    assert result["step_id"] == "psn"
    assert result["description_placeholders"] == {
        "sso_url": "https://ca.account.sony.com/api/v1/ssocookie"
    }
    return result


# ── Options step ─────────────────────────────────────────────────────────────


async def test_psn_step_signs_in_a_person(hass, setup_entry, fake_psn) -> None:
    result = await _psn_step(hass, setup_entry)
    flows = hass.config_entries.options
    result = await flows.async_configure(result["flow_id"], {"person_id": BOB})
    assert result["errors"] == {"base": "psn_incomplete"}
    result = await flows.async_configure(result["flow_id"], {"npsso": TOKEN})
    assert result["errors"] == {"base": "psn_incomplete"}
    fake_psn.check_reply = LibraryError("psn_auth")
    result = await flows.async_configure(
        result["flow_id"], {"person_id": BOB, "npsso": TOKEN}
    )
    assert result["errors"] == {"base": "invalid_npsso"}
    fake_psn.check_reply = LibraryError("psn_unavailable")
    result = await flows.async_configure(
        result["flow_id"], {"person_id": BOB, "npsso": TOKEN}
    )
    assert result["errors"] == {"base": "psn_cannot_connect"}
    assert CONF_PSN_NPSSO not in setup_entry.data
    fake_psn.check_reply = "BobPlays"
    result = await flows.async_configure(
        result["flow_id"], {"person_id": BOB, "npsso": f"  {TOKEN}  "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert fake_psn.fetches == []
    assert fake_psn.checks[-1] == TOKEN
    assert setup_entry.data[CONF_PSN_NPSSO] == {BOB: TOKEN}
    assert setup_entry.options[CONF_PSN_ACCOUNTS] == [
        {"person_id": BOB, "online_id": "BobPlays"}
    ]
    # The new account syncs soon.
    await _first_pass(hass)
    assert fake_psn.fetches == [(TOKEN, set())]
    assert TOKEN not in str(setup_entry.options)


async def test_psn_step_replaces_and_removes_a_token(hass, psn_entry, fake_psn) -> None:
    flows = hass.config_entries.options
    fake_psn.check_reply = "BobAgain"
    result = await _psn_step(hass, psn_entry)
    result = await flows.async_configure(
        result["flow_id"], {"keep": [BOB], "person_id": BOB, "npsso": NEW_TOKEN}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert psn_entry.data[CONF_PSN_NPSSO] == {BOB: NEW_TOKEN}
    assert psn_entry.options[CONF_PSN_ACCOUNTS] == [
        {"person_id": BOB, "online_id": "BobAgain"}
    ]
    # A form with no new sign-in keeps the token.
    result = await _psn_step(hass, psn_entry)
    result = await flows.async_configure(result["flow_id"], {"keep": [BOB]})
    assert psn_entry.data[CONF_PSN_NPSSO] == {BOB: NEW_TOKEN}
    result = await _psn_step(hass, psn_entry)
    result = await flows.async_configure(result["flow_id"], {"keep": []})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert CONF_PSN_NPSSO not in psn_entry.data
    assert psn_entry.options[CONF_PSN_ACCOUNTS] == []


# ── Sync ─────────────────────────────────────────────────────────────────────


async def test_first_sync_adds_the_game_with_play_time_and_trophies(
    hass, psn_entry, fake_psn
) -> None:
    assert fake_psn.fetches == [(TOKEN, set())]
    game = _game(psn_entry, "Astro Bot")
    assert game["needs_details"] is True
    store = _store(psn_entry)
    copies = [c for c in store.state["copies"].values() if c["game_id"] == game["id"]]
    assert [(c["platform"], c["format"]) for c in copies] == [("ps5", "digital")]
    row = store.state["progress"][BOB][game["id"]]["ps5"]
    assert row["play_status"] == "playing"
    assert row["playtime_minutes"] == 120
    assert row["started_at"] == "2026-10-01"
    assert row["last_played_at"] == "2026-11-28"
    assert row["trophies"] == TROPHIES
    record = store.state["psn"][BOB]
    assert record["links"] == {"PPSA01": {"np_id": "NPWR01", "game_id": game["id"]}}
    assert record["synced_at"]
    assert not [g for g in store.state["games"].values() if g["title"] == "Netflix"]


async def test_sync_service_psn_wins_and_fires_the_events(
    hass, psn_entry, fake_psn, call
) -> None:
    game = _game(psn_entry, "Astro Bot")
    await call(
        "set_progress",
        {
            "game_id": game["id"],
            "person_id": BOB,
            "platform": "ps5",
            "playtime_minutes": 999,
            "rating": 4,
        },
    )
    synced = async_capture_events(hass, f"{DOMAIN}_psn_synced")
    updated = async_capture_events(hass, f"{DOMAIN}_progress_updated")
    reply = await call("sync_psn", {})
    await hass.async_block_till_done()
    assert reply == {"people": {BOB: {"games_added": 0, "rows_updated": 1}}}
    assert fake_psn.fetches[-1] == (TOKEN, {"PPSA01"})
    row = _store(psn_entry).state["progress"][BOB][game["id"]]["ps5"]
    assert row["playtime_minutes"] == 120
    assert row["rating"] == 4
    assert [e.data["changed_fields"] for e in updated] == [["playtime_minutes"]]
    assert [e.data for e in synced] == [
        {"person_id": BOB, "games_added": 0, "rows_updated": 1, "origin": "psn"}
    ]
    assert TOKEN not in str(synced[0].data)
    # With no change, only psn_synced fires.
    reply = await call("sync_psn", {"person_id": BOB})
    await hass.async_block_till_done()
    assert reply == {"people": {BOB: {"games_added": 0, "rows_updated": 0}}}
    assert len(updated) == 1
    assert len(synced) == 2


async def test_a_deleted_game_does_not_come_back(
    hass, psn_entry, fake_psn, call
) -> None:
    game = _game(psn_entry, "Astro Bot")
    await call("delete_game", {"game_id": game["id"]})
    links = _store(psn_entry).state["psn"][BOB]["links"]
    assert links["PPSA01"]["game_id"] is None
    reply = await call("sync_psn", {})
    assert reply == {"people": {BOB: {"games_added": 0, "rows_updated": 0}}}
    assert not _store(psn_entry).state["games"]


async def test_sync_matches_a_library_game_by_title(
    hass, setup_entry, fake_psn, call
) -> None:
    added = await call("add_game", {"title": "Astro Bot"})
    game_id = added["game"]["id"]
    hass.config_entries.async_update_entry(
        setup_entry,
        data={CONF_PSN_NPSSO: {BOB: TOKEN}},
        options={
            **setup_entry.options,
            CONF_PSN_ACCOUNTS: [{"person_id": BOB, "online_id": "BobPlays"}],
        },
    )
    await hass.async_block_till_done()
    await _first_pass(hass)
    store = _store(setup_entry)
    assert len(store.state["games"]) == 1
    assert store.state["progress"][BOB][game_id]["ps5"]["trophies"] == TROPHIES
    # The game got no new copy.
    assert not store.state["copies"]


async def test_sync_psn_is_admin_only(hass, psn_entry, call) -> None:
    with pytest.raises(Unauthorized):
        await call("sync_psn", {}, as_="user")


async def test_sync_psn_of_a_person_with_no_account(hass, psn_entry, call) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await call("sync_psn", {"person_id": CAROL})
    assert err.value.translation_key == "psn_account_not_found"


async def test_a_refused_token_makes_a_repair_issue(
    hass, psn_entry, fake_psn, call
) -> None:
    registry = ir.async_get(hass)
    fake_psn.fetch_reply = LibraryError("psn_auth")
    reply = await call("sync_psn", {})
    assert reply == {"people": {BOB: {"error": "psn_auth"}}}
    issue = registry.async_get_issue(DOMAIN, f"psn_token_invalid_{BOB}")
    assert issue is not None
    assert issue.translation_key == "psn_token_invalid"
    assert issue.translation_placeholders == {"person": "Bob"}
    fake_psn.fetch_reply = LibraryError("psn_unavailable")
    reply = await call("sync_psn", {})
    assert reply == {"people": {BOB: {"error": "psn_unavailable"}}}
    assert registry.async_get_issue(DOMAIN, f"psn_token_invalid_{BOB}") is not None
    fake_psn.fetch_reply = _data()
    await call("sync_psn", {})
    assert registry.async_get_issue(DOMAIN, f"psn_token_invalid_{BOB}") is None


async def test_removed_account_drops_its_issue(hass, psn_entry, fake_psn, call) -> None:
    registry = ir.async_get(hass)
    fake_psn.fetch_reply = LibraryError("psn_auth")
    await call("sync_psn", {})
    assert registry.async_get_issue(DOMAIN, f"psn_token_invalid_{BOB}") is not None
    hass.config_entries.async_update_entry(
        psn_entry, options={**psn_entry.options, CONF_PSN_ACCOUNTS: []}
    )
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, f"psn_token_invalid_{BOB}") is None


async def test_trophies_follow_the_progress_privacy(hass, psn_entry, call) -> None:
    game = _game(psn_entry, "Astro Bot")
    mine = await call("get_game", {"game_id": game["id"]}, as_="user")
    assert mine["game"]["progress"][BOB]["ps5"]["trophies"] == TROPHIES


async def test_diagnostics_have_no_token_or_online_id(hass, psn_entry) -> None:
    diagnostics = await async_get_config_entry_diagnostics(hass, psn_entry)
    text = str(diagnostics)
    assert TOKEN not in text
    assert "BobPlays" not in text
