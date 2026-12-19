"""The Home Assistant side of the barcode lookup: the request to UPCitemdb.

``barcode.py`` reads the reply. A lookup never raises: with an error, a limit or an
unknown code, the caller adds the game with the barcode as its title.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any, TypedDict

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import barcode
from .const import (
    BARCODE_TIMEOUT_S,
    PANEL_VERSION,
    UPCITEMDB_URL,
    UPCITEMDB_URL_ENV,
    USER_AGENT,
)

_LOGGER = logging.getLogger(__name__)


class BarcodeUrls(TypedDict, total=False):
    """The URL overrides of the test setups."""

    upcitemdb_url: str


def barcode_urls(env: Mapping[str, str]) -> BarcodeUrls:
    """The URL overrides that *env* sets. An empty variable keeps the default."""
    out: BarcodeUrls = {}
    if url := env.get(UPCITEMDB_URL_ENV, "").strip().rstrip("/"):
        out["upcitemdb_url"] = url
    return out


class BarcodeClient:
    """Finds the game name of a barcode."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        upcitemdb_url: str = UPCITEMDB_URL,
    ) -> None:
        self._hass = hass
        self._upcitemdb = upcitemdb_url

    async def async_lookup(self, code: str) -> dict[str, Any] | None:
        """``{title, platform, source}`` of *code*, or None with no name."""
        digits = barcode.lookup_code(code)
        if digits is None:
            return None
        try:
            found = barcode.upcitemdb_match(await self._upcitemdb_body(digits))
        except (TimeoutError, aiohttp.ClientError, ValueError) as err:
            _LOGGER.debug("The barcode lookup failed: %s", type(err).__name__)
            return None
        return None if found is None else {**found, "source": barcode.UPCITEMDB}

    def _headers(self) -> dict[str, str]:
        return {
            "Accept": "application/json",
            "User-Agent": USER_AGENT.format(version=PANEL_VERSION),
        }

    async def _get(
        self, url: str, params: dict[str, str], headers: dict[str, str]
    ) -> tuple[int, Any]:
        session = async_get_clientsession(self._hass)
        async with session.get(
            url,
            params=params,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=BARCODE_TIMEOUT_S),
        ) as response:
            if response.status >= 300:
                return response.status, None
            return response.status, await response.json(content_type=None)

    async def _upcitemdb_body(self, code: str) -> Any:
        """The UPCitemdb reply for *code*, or None for no item or a limit."""
        status, body = await self._get(
            f"{self._upcitemdb}/lookup", {"upc": code}, self._headers()
        )
        if status == 429:
            _LOGGER.debug("UPCitemdb is over its limit")
        elif status >= 300 and status != 404:
            _LOGGER.debug("UPCitemdb answered HTTP %s", status)
        return body
