"""The Home Assistant side of the barcode lookup: the requests to ScanDex and UPCitemdb.

``barcode.py`` reads the replies. A lookup never raises: a service that fails,
refuses the token or is over its limit is skipped, and the next one is asked.
With no answer, the caller adds the game with the barcode as its title.
The token never goes in a log line.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any, TypedDict

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import barcode
from .const import (
    BARCODE_TIMEOUT_S,
    PANEL_VERSION,
    SCANDEX_URL,
    SCANDEX_URL_ENV,
    UPCITEMDB_URL,
    UPCITEMDB_URL_ENV,
    USER_AGENT,
)

_LOGGER = logging.getLogger(__name__)

#: A code that ScanDex knows, for the token check of the config flow.
SCANDEX_CHECK_CODE = "0711719577966"


class BarcodeUrls(TypedDict, total=False):
    """The URL overrides of the test setups."""

    scandex_url: str
    upcitemdb_url: str


def barcode_urls(env: Mapping[str, str]) -> BarcodeUrls:
    """The URL overrides that *env* sets. An empty variable keeps the default."""
    out: BarcodeUrls = {}
    if url := env.get(SCANDEX_URL_ENV, "").strip().rstrip("/"):
        out["scandex_url"] = url
    if url := env.get(UPCITEMDB_URL_ENV, "").strip().rstrip("/"):
        out["upcitemdb_url"] = url
    return out


class TokenRefused(Exception):
    """ScanDex does not accept the token."""


class BarcodeClient:
    """Finds the game name of a barcode."""

    def __init__(
        self,
        hass: HomeAssistant,
        token: Callable[[], str | None],
        first: Callable[[], str | None],
        *,
        scandex_url: str = SCANDEX_URL,
        upcitemdb_url: str = UPCITEMDB_URL,
    ) -> None:
        self._hass = hass
        self._token = token
        self._first = first
        self._scandex = scandex_url
        self._upcitemdb = upcitemdb_url

    async def async_lookup(self, code: str) -> dict[str, Any] | None:
        """``{title, platform, source}`` of the 1st service that knows *code*."""
        digits = barcode.lookup_code(code)
        if digits is None:
            return None
        token = self._token()
        for source in barcode.source_order(self._first(), bool(token)):
            try:
                if source == barcode.SCANDEX:
                    found = barcode.scandex_match(
                        await self._scandex_body(digits, str(token))
                    )
                else:
                    found = barcode.upcitemdb_match(await self._upcitemdb_body(digits))
            except TokenRefused:
                _LOGGER.warning(
                    "ScanDex does not accept the token. Check it in Configure"
                )
                continue
            except (TimeoutError, aiohttp.ClientError, ValueError) as err:
                _LOGGER.debug("The %s lookup failed: %s", source, type(err).__name__)
                continue
            if found is not None:
                return {**found, "source": source}
        return None

    async def async_check_token(self, token: str) -> None:
        """Raise :class:`TokenRefused`, or an aiohttp or timeout error."""
        await self._scandex_body(SCANDEX_CHECK_CODE, token)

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

    async def _scandex_body(self, code: str, token: str) -> Any:
        """The ScanDex reply for *code*, or None when it does not know the code."""
        status, body = await self._get(
            f"{self._scandex}/lookup",
            {"value": code},
            {**self._headers(), "Authorization": token},
        )
        if status in (401, 403):
            raise TokenRefused
        if status >= 300 and status != 404:
            _LOGGER.debug("ScanDex answered HTTP %s", status)
        return body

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
