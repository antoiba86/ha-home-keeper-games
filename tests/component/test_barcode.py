"""Component tests: the barcode lookup with ScanDex and UPCitemdb.

``aioclient_mock`` is a fake ScanDex, UPCitemdb and IGDB. The ``barcode_http``
fixture puts back the real request that ``no_barcode_services`` replaces.
"""

from __future__ import annotations

import logging

import aiohttp
import pytest
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.home_keeper_games.barcode_client import BarcodeClient
from custom_components.home_keeper_games.const import (
    IGDB_API_URL,
    IGDB_IMAGES_URL,
    IGDB_TOKEN_URL,
    SCANDEX_URL,
    UPCITEMDB_URL,
)

_REAL_GET = BarcodeClient._get
CODE = "0711719577966"
OTHER = "0045496590420"
SCANDEX = f"{SCANDEX_URL}/lookup"
UPC = f"{UPCITEMDB_URL}/lookup"
HADES = {"id": 113112, "name": "Hades", "platforms": [167, 130]}
ODYSSEY = {
    "igdb_metadata": {
        "id": 26758,
        "name": "Super Mario Odyssey",
        "platform": {"id": 130, "name": "Nintendo Switch"},
    }
}
UPC_HADES = {"code": "OK", "items": [{"title": "Hades - PS5, Standard Edition"}]}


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


async def _configure(hass, entry, *, token=None, source=None, igdb=False) -> None:
    data = dict(entry.data)
    if token:
        data["scandex_token"] = token
    if igdb:
        data.update(igdb_client_id="cid", igdb_client_secret="secret")
    options = dict(entry.options)
    if source:
        options["barcode_source"] = source
    hass.config_entries.async_update_entry(entry, data=data, options=options)
    await hass.async_block_till_done()


def _lookup(entry):
    return entry.runtime_data.barcodes.async_lookup


def _requests(aioclient_mock, url: str) -> list:
    return [c for c in aioclient_mock.mock_calls if str(c[1]).startswith(url)]


# ── The client ───────────────────────────────────────────────────────────────


async def test_scandex_first_with_the_token(
    hass, setup_entry, barcode_http, aioclient_mock
) -> None:
    aioclient_mock.get(SCANDEX, json=ODYSSEY)
    await _configure(hass, setup_entry, token="tok-1")
    found = await _lookup(setup_entry)(CODE)
    assert found == {
        "title": "Super Mario Odyssey",
        "platform": "switch",
        "source": "scandex",
    }
    [(method, url, _data, headers)] = aioclient_mock.mock_calls
    assert method == "GET" and url.query == {"value": CODE}
    assert headers["Authorization"] == "tok-1"


async def test_upcitemdb_after_a_scandex_miss_and_with_no_token(
    hass, setup_entry, barcode_http, aioclient_mock
) -> None:
    aioclient_mock.get(SCANDEX, status=404, json={"message": "no"})
    aioclient_mock.get(UPC, json=UPC_HADES)
    assert await _lookup(setup_entry)(CODE) == {
        "title": "Hades",
        "platform": "ps5",
        "source": "upcitemdb",
    }
    # With no token, ScanDex is not asked.
    assert _requests(aioclient_mock, SCANDEX) == []
    [(_m, url, _d, headers)] = _requests(aioclient_mock, UPC)
    assert url.query == {"upc": CODE} and "Authorization" not in headers
    await _configure(hass, setup_entry, token="tok-1")
    assert (await _lookup(setup_entry)(CODE))["source"] == "upcitemdb"
    assert len(_requests(aioclient_mock, SCANDEX)) == 1


async def test_upcitemdb_first_when_the_option_says_so(
    hass, setup_entry, barcode_http, aioclient_mock
) -> None:
    aioclient_mock.get(SCANDEX, json=ODYSSEY)
    aioclient_mock.get(UPC, status=404, json={"code": "NOT_FOUND"})
    await _configure(hass, setup_entry, token="tok-1", source="upcitemdb")
    assert (await _lookup(setup_entry)(CODE))["source"] == "scandex"
    assert [str(c[1]).split("?")[0] for c in aioclient_mock.mock_calls] == [
        UPC,
        SCANDEX,
    ]


@pytest.mark.parametrize(
    ("scandex", "upc"),
    [
        ({"status": 401}, {"status": 429}),
        ({"status": 403}, {"status": 500}),
        ({"status": 500}, {"exc": aiohttp.ClientConnectionError()}),
        ({"exc": TimeoutError()}, {"text": "not json"}),
        ({"json": {"status": "unmatched", "igdb_metadata": None}}, {"json": {}}),
    ],
)
async def test_a_failed_lookup_is_no_name(
    hass, setup_entry, barcode_http, aioclient_mock, caplog, scandex, upc
) -> None:
    aioclient_mock.get(SCANDEX, **scandex)
    aioclient_mock.get(UPC, **upc)
    await _configure(hass, setup_entry, token="secret-token")
    with caplog.at_level(logging.DEBUG):
        assert await _lookup(setup_entry)(CODE) is None
    assert len(aioclient_mock.mock_calls) == 2
    assert "secret-token" not in caplog.text
    refused = scandex.get("status") in (401, 403)
    assert ("ScanDex does not accept the token" in caplog.text) is refused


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
    await _configure(hass, setup_entry, igdb=True)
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
    aioclient_mock.get(SCANDEX, json=ODYSSEY)
    await _configure(hass, setup_entry, token="tok-1")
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
    await _configure(hass, setup_entry, igdb=True)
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


# ── Setup and Configure ──────────────────────────────────────────────────────


async def _init(hass, entry, data: dict) -> dict:
    flows = hass.config_entries.options
    result = await flows.async_init(entry.entry_id)
    return await flows.async_configure(
        result["flow_id"], {"currency": "EUR", "barcode_source": "scandex", **data}
    )


async def _finish(hass, result: dict) -> None:
    flows = hass.config_entries.options
    result = await flows.async_configure(result["flow_id"], {})
    result = await flows.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_configure_checks_keeps_and_removes_the_token(
    hass, setup_entry, barcode_http, aioclient_mock
) -> None:
    aioclient_mock.get(SCANDEX, status=401)
    result = await _init(hass, setup_entry, {"scandex_token": "bad"})
    assert result["errors"] == {"base": "invalid_scandex_token"}
    assert "scandex_token" not in setup_entry.data

    aioclient_mock.clear_requests()
    aioclient_mock.get(SCANDEX, exc=aiohttp.ClientConnectionError())
    result = await _init(hass, setup_entry, {"scandex_token": "tok"})
    assert result["errors"] == {"base": "scandex_cannot_connect"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(SCANDEX, json=ODYSSEY)
    result = await _init(
        hass, setup_entry, {"scandex_token": " tok-2 ", "barcode_source": "upcitemdb"}
    )
    await _finish(hass, result)
    assert setup_entry.data["scandex_token"] == "tok-2"
    assert setup_entry.options["barcode_source"] == "upcitemdb"
    [(_m, url, _d, headers)] = aioclient_mock.mock_calls
    assert url.query == {"value": CODE} and headers["Authorization"] == "tok-2"

    # An empty field keeps the token, and the box removes it.
    await _finish(hass, await _init(hass, setup_entry, {}))
    assert setup_entry.data["scandex_token"] == "tok-2"
    assert len(aioclient_mock.mock_calls) == 1
    await _finish(hass, await _init(hass, setup_entry, {"scandex_remove": True}))
    assert "scandex_token" not in setup_entry.data
    assert setup_entry.runtime_data.scandex_token is None


async def test_setup_stores_a_checked_token(
    hass, persons, hk_entry, barcode_http, aioclient_mock
) -> None:
    aioclient_mock.get(SCANDEX, status=404, json={"message": "no"})
    result = await hass.config_entries.flow.async_init(
        "home_keeper_games", context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"currency": "EUR", "scandex_token": "tok", "barcode_source": "upcitemdb"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"scandex_token": "tok"}
    assert result["options"] == {"currency": "EUR", "barcode_source": "upcitemdb"}


async def test_a_bad_source_option_is_the_default(hass, setup_entry) -> None:
    await _configure(hass, setup_entry, source="steam")
    assert setup_entry.runtime_data.barcode_source == "scandex"
