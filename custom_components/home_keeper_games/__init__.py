"""Home Keeper Games: the games of a household, as a companion of Home Keeper.

Setup order:

1. Load the string tables and the store.
2. Make the coordinator, the IGDB client and the syncs.
3. Register the frontend, the websocket commands and the cover views.
4. Set up the entity platforms and register the services.
5. Start the to-do, loan and PSN syncs, the console listener and the overdue
   check.
6. Link to Home Keeper: the tab, the companion, the loan tasks or a repair.
"""

from __future__ import annotations

import os
from datetime import timedelta
from functools import partial
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from . import backend_i18n, card, covers, frontend_assets, home_keeper, websocket_api
from .activity_listener import ActivityListener
from .api_surface import SERVICE_NAMES
from .barcode_client import BarcodeClient, barcode_urls
from .const import DOMAIN, OVERDUE_CHECK_INTERVAL_S, PLATFORMS, SIGNAL_STORE_CHANGED
from .coordinator import LibraryCoordinator
from .igdb import IgdbClient, igdb_urls
from .loan_sync import LoanSync
from .nintendo_listener import NintendoListener
from .psn_sync import PsnSync
from .services import async_register_services
from .store import LibraryStore, today
from .wishlist_sync import WishlistSync

_VIEWS_REGISTERED = f"{DOMAIN}_views_registered"
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type LibraryConfigEntry = ConfigEntry[LibraryCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the integration. It has only a config entry."""
    return True


@callback
def _drop_old_barcode_settings(hass: HomeAssistant, entry: LibraryConfigEntry) -> None:
    """Delete the ScanDex token and the source option that a 0.5.0 beta stored."""
    data = {k: v for k, v in entry.data.items() if k != "scandex_token"}
    options = {k: v for k, v in entry.options.items() if k != "barcode_source"}
    if data != dict(entry.data) or options != dict(entry.options):
        hass.config_entries.async_update_entry(entry, data=data, options=options)


async def async_setup_entry(hass: HomeAssistant, entry: LibraryConfigEntry) -> bool:
    """Set up Home Keeper Games from its config entry."""
    _drop_old_barcode_settings(hass, entry)
    await hass.async_add_executor_job(backend_i18n.preload)
    store = LibraryStore(hass)
    await store.load()
    store.on_cover_released = partial(covers.release_cover, hass)

    coordinator = LibraryCoordinator(hass, entry, store)
    coordinator.igdb = IgdbClient(
        hass, lambda: coordinator.igdb_keys, **igdb_urls(os.environ)
    )
    coordinator.barcodes = BarcodeClient(hass, **barcode_urls(os.environ))
    coordinator.wishlist_sync = WishlistSync(hass, coordinator)
    coordinator.loan_sync = LoanSync(hass, coordinator)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(store.async_add_listener(coordinator.async_store_changed))

    @callback
    def _send_changed() -> None:
        # The websocket subscriptions listen to the signal, not to the store,
        # so they keep working after a reload makes a new store.
        async_dispatcher_send(hass, SIGNAL_STORE_CHANGED, store.revision)

    entry.async_on_unload(store.async_add_listener(_send_changed))
    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))

    await frontend_assets.async_register(hass)
    websocket_api.async_register(hass)
    if not hass.data.get(_VIEWS_REGISTERED):
        hass.http.register_view(covers.CoverView())
        hass.http.register_view(covers.CoverUploadView())
        hass.data[_VIEWS_REGISTERED] = True

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async_register_services(hass)

    coordinator.wishlist_sync.async_start()
    entry.async_on_unload(coordinator.wishlist_sync.async_stop)
    coordinator.loan_sync.async_start()
    entry.async_on_unload(coordinator.loan_sync.async_stop)
    coordinator.activity = ActivityListener(hass, entry, coordinator)
    await coordinator.activity.async_start()
    entry.async_on_unload(lambda: coordinator.activity.async_stop())
    coordinator.nintendo = NintendoListener(hass, entry, coordinator)
    coordinator.nintendo.async_start()
    entry.async_on_unload(lambda: coordinator.nintendo.async_stop())
    coordinator.psn = PsnSync(hass, entry, coordinator)
    coordinator.psn.async_start()
    entry.async_on_unload(lambda: coordinator.psn.async_stop())
    # The link checks Home Keeper now and when it changes. It adds the tab and
    # turns the loan tasks on only while Home Keeper can take them.
    link = home_keeper.HomeKeeperLink(hass, entry, coordinator)
    coordinator.home_keeper = link
    await link.async_start()
    entry.async_on_unload(link.async_stop)

    await store.fire_overdue(today())

    @callback
    def _check_overdue(_now: Any) -> None:
        # The date sensors read the date, so they update with the hourly check.
        coordinator.async_update_listeners()
        hass.async_create_task(store.fire_overdue(today()))

    entry.async_on_unload(
        async_track_time_interval(
            hass,
            _check_overdue,
            timedelta(seconds=OVERDUE_CHECK_INTERVAL_S),
            cancel_on_shutdown=True,
        )
    )
    await covers.async_cleanup_pending(hass)
    return True


async def _async_entry_updated(hass: HomeAssistant, entry: LibraryConfigEntry) -> None:
    """Fire ``settings_updated`` when the options flow changes the currency.

    The activity listener reads the consoles again. The open sessions stay in the
    store, so a session that plays now continues. The PSN sync reads the accounts
    again.
    """
    coordinator = entry.runtime_data
    coordinator.async_check_settings()
    coordinator.activity.async_stop()
    await coordinator.activity.async_start()
    coordinator.nintendo.async_stop()
    coordinator.nintendo.async_start()
    coordinator.psn.async_stop()
    coordinator.psn.async_start()


async def async_unload_entry(hass: HomeAssistant, entry: LibraryConfigEntry) -> bool:
    """Unload the config entry and remove the services."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        # The model is the list of services, so a new service is removed here
        # with no second edit.
        for service in SERVICE_NAMES:
            hass.services.async_remove(DOMAIN, service)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: LibraryConfigEntry) -> None:
    """Remove the card resource when the integration is removed (not on unload)."""
    await card.async_unregister_card(hass)
