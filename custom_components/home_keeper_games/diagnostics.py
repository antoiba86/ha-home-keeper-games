"""Diagnostics of Home Keeper Games.

The download has the config entry, the counts and the library document. The
names of the loan parties, all notes, the reviews and the PSN online IDs are
redacted. The entry data, with the IGDB keys and the PSN tokens, is not in it.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import LibraryConfigEntry

TO_REDACT = {
    "party",
    "note",
    "review",
    "shared_notes",
    "acquired_from",
    "online_id",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: LibraryConfigEntry
) -> dict[str, Any]:
    """The diagnostics of the config entry."""
    coordinator = entry.runtime_data
    state = coordinator.store.state
    return {
        "entry": {
            "title": entry.title,
            "version": entry.version,
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "tab_registered": coordinator.tab_registered,
        "revision": coordinator.store.revision,
        "counts": {
            name: len(value)
            for name, value in state.items()
            if isinstance(value, dict | list)
        },
        "library": async_redact_data(state, TO_REDACT),
    }
