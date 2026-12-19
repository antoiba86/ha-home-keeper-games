"""Component tests: the barcode lookup with UPCitemdb.

``aioclient_mock`` is a fake UPCitemdb and IGDB. The ``barcode_http``
fixture puts back the real request that ``no_barcode_services`` replaces.
"""

from __future__ import annotations

import logging

import aiohttp
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.home_keeper_games.barcode_client import BarcodeClient
from custom_components.home_keeper_games.const import (
    IGDB_API_URL,
    IGDB_IMAGES_URL,
    IGDB_TOKEN_URL,
    UPCITEMDB_URL,
)

_REAL_GET = BarcodeClient._get
CODE = "0711719577966"
OTHER = "0045496590420"
UPC = f"{UPCITEMDB_URL}/lookup"
HADES = {"id": 113112, "name": "Hades", "platforms": [167, 130]}
UPC_HADES = {"code": "OK", "items": [{"title": "Hades - PS5, Standard Edition"}]}
UPC_ODYSSEY = {"items": [{"title": "Super Mario Odyssey - Nintendo Switch"}]}


@pytest.fixture
def barcode_http(monkeypatch) -> None:
    """Send the barcode requests to ``aioclient_mock``."""
    monkeypatch.setattr(BarcodeClient, "_get", _REAL_GET)


@pytest.fixture
def igdb(aioclient_mock) -> None:
    """A fake IGDB: a search of Hades finds it, each other search finds nothing."""

    async def games(method, url, data):
        found = [HADES] if data.decode().lower().startswith('search "hades"') else []
        return AiohttpClientMockResponse(method, url, json=found)

    token = {"access_token": "tok", "expires_in": 5000000, "token_type": "bearer"}
    aioclient_mock.post(IGDB_TOKEN_URL, json=token)
    aioclient_mock.post(f"{IGDB_API_URL}/games", side_effect=games)
    aioclient_mock.get(f"{IGDB_IMAGES_URL}/t_cover_big/x.jpg", status=404)


async def _igdb_keys(hass, entry) -> None:
    data = {**entry.data, "igdb_client_id": "cid", "igdb_client_secret": "secret"}
    hass.config_entries.async_update_entry(entry, data=data)
    await hass.async_block_till_done()


def _lookup(entry):
    return entry.runtime_data.barcodes.async_lookup


def _requests(aioclient_mock, url: str) -> list:
    return [c for c in aioclient_mock.mock_calls if str(c[1]).startswith(url)]


# ── The client ───────────────────────────────────────────────────────────────


async def test_upcitemdb_gives_the_name(
    hass, setup_entry, barcode_http, aioclient_mock
) -> None:
    aioclient_mock.get(UPC, json=UPC_HADES)
    assert await _lookup(setup_entry)(CODE) == {
        "title": "Hades",
        "platform": "ps5",
        "source": "upcitemdb",
    }
    [(method, url, _data, headers)] = aioclient_mock.mock_calls
    assert method == "GET" and url.query == {"upc": CODE}
    assert "Authorization" not in headers


@pytest.mark.parametrize(
    ("reply", "line"),
    [
        ({"status": 429}, "UPCitemdb is over its limit"),
        ({"status": 500}, "UPCitemdb answered HTTP 500"),
        ({"status": 404}, None),
        (
            {"exc": aiohttp.ClientConnectionError()},
            "The barcode lookup failed: ClientConnectionError",
        ),
        ({"exc": TimeoutError()}, "The barcode lookup failed: TimeoutError"),
        ({"text": "not json"}, "The barcode lookup failed: JSONDecodeError"),
        ({"json": {}}, None),
    ],
)
async def test_a_failed_lookup_is_no_name(
    hass, setup_entry, barcode_http, aioclient_mock, caplog, reply, line
) -> None:
    aioclient_mock.get(UPC, **reply)
    with caplog.at_level(logging.DEBUG):
        assert await _lookup(setup_entry)(CODE) is None
    assert len(aioclient_mock.mock_calls) == 1
    logged = [
        r.getMessage() for r in caplog.records if r.name.endswith("barcode_client")
    ]
    assert logged == ([line] if line else [])


async def test_a_code_that_is_not_digits_is_not_sent(
    hass, setup_entry, barcode_http, aioclient_mock
) -> None:
    assert await _lookup(setup_entry)("ABC-123") is None
    assert await _lookup(setup_entry)("1234567") is None
    assert aioclient_mock.mock_calls == []


# ── The services ─────────────────────────────────────────────────────────────


async def test_scan_of_a_known_name_adds_the_igdb_game(
    hass, setup_entry, barcode_http, aioclient_mock, igdb, call
) -> None:
    aioclient_mock.get(UPC, json=UPC_HADES)
    await _igdb_keys(hass, setup_entry)
    reply = await call("scan_barcode", {"barcode": CODE, "format": "physical"})
    assert reply["result"] == "added"
    game = reply["game"]
    assert (game["title"], game["igdb_id"], game["needs_details"]) == (
        "Hades",
        113112,
        False,
    )
    copy = reply["copy"]
    assert (copy["barcode"], copy["platform"], copy["format"]) == (
        CODE,
        "ps5",
        "physical",
    )
    assert [c["id"] for c in reply["existing_copies"]] == [copy["id"]]
    # The next scan of the code finds the copy, with no lookup.
    again = await call("scan_barcode", {"barcode": CODE})
    assert again["result"] == "duplicate"
    assert len(_requests(aioclient_mock, UPC)) == 1


async def test_scan_of_a_known_name_with_no_igdb_needs_details(
    hass, setup_entry, barcode_http, aioclient_mock, call
) -> None:
    aioclient_mock.get(UPC, json=UPC_ODYSSEY)
    reply = await call("scan_barcode", {"barcode": CODE, "platform": "switch2"})
    assert reply["result"] == "added"
    assert (reply["game"]["title"], reply["game"]["needs_details"]) == (
        "Super Mario Odyssey",
        True,
    )
    # The platform of the scan setup wins over the platform of the service.
    assert reply["copy"]["platform"] == "switch2"


async def test_scan_of_a_name_that_a_game_has_adds_a_copy_to_it(
    hass, setup_entry, barcode_http, aioclient_mock, call
) -> None:
    hades = (await call("add_game", {"title": "HADES"}))["game"]
    aioclient_mock.get(UPC, json=UPC_HADES)
    reply = await call("scan_barcode", {"barcode": OTHER})
    assert reply["result"] == "added" and reply["game"]["id"] == hades["id"]
    assert reply["copy"]["platform"] == "ps5"
    assert len(setup_entry.runtime_data.store.state["games"]) == 1


async def test_scan_with_the_platform_other_takes_the_platform_of_the_service(
    hass, setup_entry, barcode_http, aioclient_mock, call
) -> None:
    aioclient_mock.get(UPC, json=UPC_HADES)
    reply = await call("scan_barcode", {"barcode": CODE, "platform": "other"})
    assert reply["result"] == "added" and reply["copy"]["platform"] == "ps5"
    aioclient_mock.clear_requests()
    aioclient_mock.get(UPC, json={"items": [{"title": "Celeste"}]})
    reply = await call("scan_barcode", {"barcode": OTHER, "platform": "other"})
    assert reply["copy"]["platform"] == "other"


async def test_scan_with_no_name_is_not_found(hass, setup_entry, call) -> None:
    reply = await call("scan_barcode", {"barcode": CODE})
    assert reply["result"] == "not_found" and reply["game"]["title"] == CODE


async def test_add_game_looks_up_a_barcode_with_no_title(
    hass, setup_entry, barcode_http, aioclient_mock, igdb, call
) -> None:
    aioclient_mock.get(UPC, json=UPC_HADES)
    await _igdb_keys(hass, setup_entry)
    reply = await call("add_game", {"barcode": CODE, "lookup": True})
    assert reply["existing"] is False and reply["game"]["igdb_id"] == 113112
    # add_game adds no copy, so the code is not known yet: a new call finds the
    # same IGDB game.
    again = await call("add_game", {"barcode": CODE, "lookup": True})
    assert again["existing"] is True and again["game"]["id"] == reply["game"]["id"]
    # Without lookup, the barcode is the title, as before.
    plain = await call("add_game", {"barcode": OTHER})
    assert plain["game"]["title"] == OTHER
    assert len(_requests(aioclient_mock, UPC)) == 2


async def test_add_game_with_lookup_and_an_unknown_code(
    hass, setup_entry, call
) -> None:
    reply = await call("add_game", {"barcode": CODE, "lookup": True})
    assert reply["game"]["title"] == CODE and reply["game"]["needs_details"] is True
    copy = await call(
        "add_copy", {"game_id": reply["game"]["id"], "barcode": CODE, "platform": "ps5"}
    )
    found = await call("add_game", {"barcode": CODE, "lookup": True})
    assert found["existing"] is True and copy["copy"]["game_id"] == found["game"]["id"]


# ── The old settings ─────────────────────────────────────────────────────────


async def test_setup_deletes_the_settings_of_the_old_barcode_source(
    hass, setup_entry
) -> None:
    data, options = dict(setup_entry.data), dict(setup_entry.options)
    hass.config_entries.async_update_entry(
        setup_entry,
        data={**data, "scandex_token": "tok", "igdb_client_id": "cid"},
        options={**options, "barcode_source": "scandex", "currency": "GBP"},
    )
    assert await hass.config_entries.async_reload(setup_entry.entry_id)
    await hass.async_block_till_done()
    assert dict(setup_entry.data) == {**data, "igdb_client_id": "cid"}
    assert dict(setup_entry.options) == {**options, "currency": "GBP"}
