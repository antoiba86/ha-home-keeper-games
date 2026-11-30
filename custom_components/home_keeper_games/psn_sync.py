"""The Home Assistant side of the PSN sync.

The pure planner is ``psn.py`` and the PSN calls are in ``psn_client.py``. For
each PSN account of the options, a pass reads the account, adds the games that
the library does not have (as the console listener does), and writes the play
time and the trophies through the store. A pass runs 30 seconds after Home
Assistant has started or the entry has loaded, every 6 hours, and with the
``sync_psn`` service. The delay lets the entry finish its setup first, because a
pass adds games with the library services.

When PSN does not accept the token of a person, the pass makes a repair issue
for that person and goes on with the next account. The next good pass of that
person deletes the issue.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.start import async_at_started

from . import people, psn, psn_client
from .activity_listener import async_add_game
from .const import (
    CONF_PSN_ACCOUNTS,
    CONF_PSN_NPSSO,
    DOMAIN,
    ISSUE_PSN_TOKEN_INVALID,
    PSN_SYNC_INTERVAL_S,
)
from .models import LibraryError
from .store import now

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .coordinator import LibraryCoordinator

_LOGGER = logging.getLogger(__name__)
ORIGIN = "psn"
# The delay of the first pass after the start.
START_DELAY_S = 30


def issue_id(person_id: str) -> str:
    """The repair issue id of the PSN token of *person_id*."""
    return f"{ISSUE_PSN_TOKEN_INVALID}_{person_id}"


class PsnSync:
    """Reads the PSN accounts into the library."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        coordinator: LibraryCoordinator,
    ) -> None:
        self._hass = hass
        self._entry = entry
        self._coordinator = coordinator
        self._lock = asyncio.Lock()
        self._unsubs: list[Callable[[], None]] = []

    @property
    def accounts(self) -> list[dict[str, str]]:
        """The accounts of the options that have a token in the entry data."""
        tokens = self._entry.data.get(CONF_PSN_NPSSO) or {}
        return [
            a
            for a in psn.clean_accounts(self._entry.options.get(CONF_PSN_ACCOUNTS))
            if tokens.get(a["person_id"])
        ]

    @callback
    def async_start(self) -> None:
        """Start the interval, and a pass soon after Home Assistant has started."""
        self._clear_stale_issues()
        if not self.accounts:
            return
        self._unsubs.append(
            async_track_time_interval(
                self._hass,
                self._on_interval,
                timedelta(seconds=PSN_SYNC_INTERVAL_S),
                cancel_on_shutdown=True,
            )
        )
        self._unsubs.append(async_at_started(self._hass, self._on_started))

    @callback
    def async_stop(self) -> None:
        """Stop the interval."""
        while self._unsubs:
            self._unsubs.pop()()

    @callback
    def _on_interval(self, _now: Any) -> None:
        self._hass.async_create_task(self.async_sync(), f"{DOMAIN} psn sync")

    @callback
    def _on_started(self, _hass: HomeAssistant) -> None:
        self._unsubs.append(
            async_call_later(self._hass, START_DELAY_S, self._on_interval)
        )

    def _clear_stale_issues(self) -> None:
        """Delete the token issue of each person with no account now."""
        keep = {issue_id(a["person_id"]) for a in self.accounts}
        registry = ir.async_get(self._hass)
        for domain, key in list(registry.issues):
            if (
                domain == DOMAIN
                and key.startswith(f"{ISSUE_PSN_TOKEN_INVALID}_")
                and key not in keep
            ):
                ir.async_delete_issue(self._hass, DOMAIN, key)

    async def async_sync(self, person_id: str | None = None) -> dict[str, Any]:
        """Sync each account, or the account of *person_id*.

        The reply has ``{games_added, rows_updated}`` or ``{error}`` for each
        person. A person with no account is ``psn_account_not_found``.
        """
        accounts = self.accounts
        if person_id is not None:
            accounts = [a for a in accounts if a["person_id"] == person_id]
            if not accounts:
                raise LibraryError("psn_account_not_found", person_id=person_id)
        result: dict[str, Any] = {}
        async with self._lock:
            for account in accounts:
                pid = account["person_id"]
                try:
                    result[pid] = await self._sync_one(pid)
                except LibraryError as err:
                    _LOGGER.warning(
                        "Cannot sync the PSN account of %s: %s", pid, err.key
                    )
                    result[pid] = {"error": err.key}
                    if err.key == "psn_auth":
                        self._token_issue(pid)
                    continue
                ir.async_delete_issue(self._hass, DOMAIN, issue_id(pid))
        return {"people": result}

    def _token_issue(self, person_id: str) -> None:
        names = {p["person_id"]: p["name"] for p in people.persons(self._hass)}
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id(person_id),
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_PSN_TOKEN_INVALID,
            translation_placeholders={"person": str(names.get(person_id, person_id))},
        )

    async def _sync_one(self, person_id: str) -> dict[str, int]:
        store = self._coordinator.store
        npsso = str((self._entry.data.get(CONF_PSN_NPSSO) or {})[person_id])
        record = store.state["psn"].get(person_id) or {}
        links: dict[str, Any] = dict(record.get("links") or {})
        known = {k for k, v in links.items() if isinstance(v, dict) and "np_id" in v}
        data = await self._hass.async_add_executor_job(psn_client.fetch, npsso, known)
        titles = [t for t in map(psn.title_row, data["titles"]) if t is not None]
        links = psn.add_trophy_links(links, data["checked"], data["found"])
        added = 0
        for title in titles:
            game_id, skip = psn.linked_game(store.state, links, title)
            if skip:
                continue
            if game_id is None:
                try:
                    game_id = await async_add_game(
                        self._hass, title["name"], title["platform"]
                    )
                except (HomeAssistantError, LibraryError) as err:
                    _LOGGER.warning(
                        "Cannot add the PSN game %s: %s", title["name"], err
                    )
                    continue
                added += 1
            links = psn.link_game(links, title["title_id"], game_id)
        rows = psn.plan_rows(
            store.state,
            person_id,
            titles,
            data["trophies"],
            links,
            now=now(),
        )
        await store.apply_psn_sync(
            person_id, rows, links, games_added=added, origin=ORIGIN
        )
        return {"games_added": added, "rows_updated": len(rows)}
