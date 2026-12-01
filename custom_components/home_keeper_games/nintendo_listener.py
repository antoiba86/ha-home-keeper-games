"""The Home Assistant side of the Nintendo play time.

A Nintendo console of the options is the player sensor of the Nintendo Switch
Parental Controls integration. When the sensor changes, this module calls the
``player_usage_report`` action of that integration, at most once in
``COOLDOWN_S``, and sets 1 session for each game of the report on today
(``store.set_day_session``). A game that the library does not have is added as
for the PSN listener. The pure part is ``nintendo.py``.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.start import async_at_started

from . import activity, nintendo
from .activity_listener import async_add_game
from .const import CONF_CONSOLES, DOMAIN
from .models import LibraryError
from .store import today

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .coordinator import LibraryCoordinator

_LOGGER = logging.getLogger(__name__)
ORIGIN = "nintendo"
#: The shortest time between 2 reports of 1 console. The sensor changes each
#: minute while a game plays.
COOLDOWN_S = 300
#: The delay of the first pass after the start, when the services are loaded.
START_DELAY_S = 30


class NintendoListener:
    """Sets the daily play time from the Nintendo player sensors."""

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
        self._debouncers: dict[str, Debouncer[Any]] = {}
        self._unsubs: list[Callable[[], None]] = []

    @property
    def consoles(self) -> list[dict[str, str]]:
        """The valid Nintendo consoles of the options."""
        return [
            c
            for c in activity.clean_consoles(self._entry.options.get(CONF_CONSOLES))
            if c["source"] == nintendo.SOURCE
        ]

    @callback
    def async_start(self) -> None:
        """Watch the player sensors, and read each one soon after the start."""
        consoles = {c["entity_id"]: c for c in self.consoles}
        if not consoles:
            return
        for entity_id, console in consoles.items():
            self._debouncers[entity_id] = Debouncer(
                self._hass,
                _LOGGER,
                cooldown=COOLDOWN_S,
                immediate=True,
                function=self._reader(console),
            )
        self._unsubs.append(
            async_track_state_change_event(
                self._hass, list(consoles), self._state_changed
            )
        )
        self._unsubs.append(async_at_started(self._hass, self._on_started))

    @callback
    def async_stop(self) -> None:
        """Stop watching and drop the waiting reads."""
        while self._unsubs:
            self._unsubs.pop()()
        for debouncer in self._debouncers.values():
            debouncer.async_cancel()
        self._debouncers = {}

    @callback
    def _on_started(self, _hass: HomeAssistant) -> None:
        self._unsubs.append(async_call_later(self._hass, START_DELAY_S, self._read_all))

    @callback
    def _read_all(self, _now: Any) -> None:
        for debouncer in self._debouncers.values():
            self._hass.async_create_task(
                debouncer.async_call(), f"{DOMAIN} nintendo start"
            )

    @callback
    def _state_changed(self, event: Event[Any]) -> None:
        new = event.data.get("new_state")
        if new is None or new.state in activity.UNKNOWN_STATES:
            return
        debouncer = self._debouncers.get(event.data["entity_id"])
        if debouncer is not None:
            self._hass.async_create_task(
                debouncer.async_call(), f"{DOMAIN} nintendo {new.entity_id}"
            )

    def _reader(self, console: dict[str, str]) -> Callable[[], Any]:
        async def _read() -> None:
            await self.async_read(console)

        return _read

    async def async_read(self, console: dict[str, str]) -> int:
        """Read the report of 1 console into the store. Return the games set."""
        entity_id = console["entity_id"]
        entry = er.async_get(self._hass).async_get(entity_id)
        if entry is None or entry.device_id is None:
            _LOGGER.warning("The Nintendo player sensor %s has no device", entity_id)
            return 0
        try:
            reply = await self._hass.services.async_call(
                nintendo.USAGE_DOMAIN,
                nintendo.USAGE_ACTION,
                {"device_id": entry.device_id, "entity_id": entity_id},
                blocking=True,
                return_response=True,
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Cannot read the play time of %s: %s", entity_id, err)
            return 0
        done = 0
        async with self._lock:
            day = today()
            for app in nintendo.usage_apps(reply):
                if await self._set(console, app, day):
                    done += 1
        return done

    async def _set(
        self, console: dict[str, str], app: dict[str, Any], day: str
    ) -> bool:
        store = self._coordinator.store
        playing = {"title": app["title"], "title_id": None}
        try:
            game_id = activity.match_game(store.state, playing, nintendo.SOURCE)
            if game_id is None:
                game_id = await async_add_game(
                    self._hass, app["title"], console["platform"]
                )
            await store.set_day_session(
                game_id=game_id,
                person_id=console["person_id"],
                platform=console["platform"],
                source=nintendo.SOURCE,
                day=day,
                minutes=app["minutes"],
                origin=ORIGIN,
            )
        except (HomeAssistantError, LibraryError) as err:
            _LOGGER.warning("Cannot set the play time of %s: %s", app["title"], err)
            return False
        return True
