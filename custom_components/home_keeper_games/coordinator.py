"""The coordinator: the read path of the entities, and the runtime data of the entry.

The library has no external data to poll. The store tells the coordinator about
each change, and the coordinator sends the document to its entities. The
coordinator also holds the parts of a loaded entry that the services, the
websocket commands and the views use.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    BARCODE_SOURCES,
    CONF_BARCODE_SOURCE,
    CONF_CURRENCY,
    CONF_IGDB_CLIENT_ID,
    CONF_IGDB_CLIENT_SECRET,
    CONF_SCANDEX_TOKEN,
    DEFAULT_BARCODE_SOURCE,
    DEFAULT_CURRENCY,
    DOMAIN,
)
from .store import LibraryStore

if TYPE_CHECKING:
    from .activity_listener import ActivityListener
    from .barcode_client import BarcodeClient
    from .home_keeper import HomeKeeperLink
    from .igdb import IgdbClient
    from .loan_sync import LoanSync
    from .nintendo_listener import NintendoListener
    from .psn_sync import PsnSync
    from .wishlist_sync import WishlistSync

_LOGGER = logging.getLogger(__name__)


class LibraryCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Sends the library document to the entities after each change."""

    config_entry: ConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, store: LibraryStore
    ) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN)
        self.store = store
        # Set by async_setup_entry.
        self.wishlist_sync: WishlistSync
        self.loan_sync: LoanSync
        self.activity: ActivityListener
        self.nintendo: NintendoListener
        self.psn: PsnSync
        self.igdb: IgdbClient
        self.barcodes: BarcodeClient
        self.home_keeper: HomeKeeperLink
        self.tab_registered = False
        self._currency_seen = self.currency

    @property
    def currency(self) -> str:
        """The currency option of the entry."""
        entry = self.config_entry
        value = entry.options.get(CONF_CURRENCY) or entry.data.get(CONF_CURRENCY)
        return str(value or self.hass.config.currency or DEFAULT_CURRENCY)

    @property
    def scandex_token(self) -> str | None:
        """The ScanDex token of the entry data, or None."""
        token = self.config_entry.data.get(CONF_SCANDEX_TOKEN)
        return token if isinstance(token, str) and token else None

    @property
    def barcode_source(self) -> str:
        """The service that the barcode lookup asks first."""
        value = self.config_entry.options.get(CONF_BARCODE_SOURCE)
        return value if value in BARCODE_SOURCES else DEFAULT_BARCODE_SOURCE

    @property
    def igdb_keys(self) -> tuple[str, str] | None:
        """The IGDB keys of the entry data, or None if 1 of them is missing."""
        data = self.config_entry.data
        client_id = data.get(CONF_IGDB_CLIENT_ID)
        secret = data.get(CONF_IGDB_CLIENT_SECRET)
        if (
            isinstance(client_id, str)
            and client_id
            and isinstance(secret, str)
            and secret
        ):
            return client_id, secret
        return None

    @callback
    def async_check_settings(self) -> None:
        """Fire ``settings_updated`` once when the currency changed.

        The ``set_settings`` service and the update listener of the entry (the
        options flow) call this. The second call finds no change.
        """
        currency = self.currency
        if currency != self._currency_seen:
            self._currency_seen = currency
            self.store.async_settings_updated([CONF_CURRENCY], currency)

    async def _async_update_data(self) -> dict[str, Any]:
        """Return the document. A local read never fails."""
        return self.store.state

    @callback
    def async_store_changed(self) -> None:
        """Send the changed document to the entities."""
        self.async_set_updated_data(self.store.state)


def find_coordinator(hass: HomeAssistant) -> LibraryCoordinator | None:
    """The coordinator of the loaded entry, or None."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        coordinator = getattr(entry, "runtime_data", None)
        if isinstance(coordinator, LibraryCoordinator):
            return coordinator
    return None
