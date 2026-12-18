---
title: Architecture
summary: The split of Home Keeper Games into a pure core and Home Assistant glue. The setup steps. The index of the design docs.
implements:
  - custom_components/home_keeper_games/__init__.py
  - custom_components/home_keeper_games/const.py
  - custom_components/home_keeper_games/config_flow.py
  - custom_components/home_keeper_games/diagnostics.py
  - custom_components/home_keeper_games/backend_i18n.py
  - custom_components/home_keeper_games/manifest.json
related: [store-models, people-privilege, events-api, home-keeper-dependency, frontend-tab-card]
source_hash: b961dfedbf0f
---

# Architecture

Home Keeper Games is a Home Assistant integration for the games of a household. It
records the rooms, units and shelves of the home, the games and their copies, the play
progress of each person on each platform, the loans and a wishlist. It is a companion of
Home Keeper: admins manage the library in a tab of the Home Keeper panel. Every user reads
and updates their own play progress through a card, native entities and services.

## Goals

- **G1. Testable core.** The rules for records, barcodes, CSV files,
  projections and the sync plans run without Home Assistant, so the fast unit tier and
  the mutation gate can check them.
- **G2. One write path.** Every change goes through 1 store method. That method checks
  the input, saves the change and fires its events ([store-models](store-models.md)).
- **G3. Services first.** Each data action is a `home_keeper_games.*` service, so
  automations, scripts, voice and other integrations can do what the tab does.
- **G4. Per-person privacy.** A non-admin user changes only their own progress data, and
  reads only what the projections allow ([people-privilege](people-privilege.md)).
- **G5. Useful without the tab.** If Home Keeper is missing or too old, the store, the
  services, the card and the entities still work.

## Non-goals

- A sidebar panel of its own. The admin UI is a tab in the Home Keeper panel
  ([home-keeper-dependency](home-keeper-dependency.md)).
- More than 1 config entry. The manifest sets `single_config_entry`.
- A cloud account of the integration, or a sync between homes. It writes only local
  data, and reads only IGDB ([catalog-igdb](catalog-igdb.md)), PSN ([psn-sync](psn-sync.md))
  and ScanDex or UPCitemdb ([scan-and-barcode](scan-and-barcode.md#barcode-lookup)).

## Design

### Module map

| Layer | Modules | Rule |
|---|---|---|
| Pure core | `const.py`, `models.py`, `catalog.py`, `barcode.py`, `events.py`, `projections.py`, `csv_io.py`, `import_export.py`, `wishlist.py`, `activity.py`, `psn.py`, `nintendo.py`, `loan_tasks.py`, `card_resource.py`, `backend_i18n.py`, `api_surface.py` | No `homeassistant` import. Time comes in as an argument. |
| Boundary | `store.py`, `coordinator.py`, `people.py` | Talks to Home Assistant storage, the bus and the person registry. |
| Glue | `__init__.py`, `services.py`, `websocket_api.py`, `covers.py`, `igdb.py`, `barcode_client.py`, `home_keeper.py`, `loan_sync.py`, `wishlist_sync.py`, `activity_listener.py`, `nintendo_listener.py`, `psn_sync.py`, `psn_client.py`, `frontend_assets.py`, `card.py`, `config_flow.py`, `diagnostics.py` | Registers surfaces and runs the syncs. |
| Platforms | `sensor.py`, `todo.py`, with `entity.py` | `const.PLATFORMS` lists them. |

The mutation allowlist (`only_mutate` in `pyproject.toml`) holds the pure modules with
logic. `api_surface.py` declares each surface that an integrator sees
([events-api](events-api.md)).

### Setup

`async_setup` does nothing. `CONFIG_SCHEMA` is `cv.config_entry_only_config_schema`.

The manifest has `lovelace` in `after_dependencies`, because the card writes a Lovelace
resource. Its 1 requirement is `PSNAWP`, for the PSN sync ([psn-sync](psn-sync.md)).

`async_setup_entry` runs these steps in order:

1. Read the string tables of each language in an executor job (`backend_i18n.preload`),
   so no lookup reads a file, and load the store.
2. Make `LibraryCoordinator` and give it the IGDB client and the 2 syncs. Store it as
   `entry.runtime_data`. A store listener sends the dispatcher signal
   `const.SIGNAL_STORE_CHANGED` for the websocket subscriptions. An update listener of the
   entry fires `settings_updated` when the currency changes and restarts the console
   listener and the PSN sync.
3. Register the static path, the card, the websocket commands and the cover views.
4. Forward `const.PLATFORMS` and register the services.
5. Start the wishlist sync, the loan sync, the console listener
   ([console-activity](console-activity.md)) and the PSN sync ([psn-sync](psn-sync.md)).
6. Start `home_keeper.HomeKeeperLink`. It adds the tab and the companion, or a repair issue.
7. Fire the overdue loans, start the hourly overdue check, and delete the old uploads
   that no game uses.

### Unload

`async_unload_entry` unloads the platforms and removes each service in
`api_surface.SERVICE_NAMES`. The syncs and the Home Keeper link stop through
`entry.async_on_unload`, and the link removes the tab. The static path and the card
resource stay, because most unloads are half of a reload. `async_remove_entry` deletes it.

### Config entry

The config flow checks Home Keeper first and aborts with the reason if the check fails.
Then it asks for the currency, with the currency of Home Assistant as the default, and the
optional IGDB keys. The options flow has the same fields, then the steps `consoles` and
`psn`. It returns `config_flow.merge_flow_input`, so no stored key is lost. The IGDB keys
and the PSN tokens are entry data, not options ([catalog-igdb](catalog-igdb.md#keys)).

### Localized text

The pure core raises `models.LibraryError` with a key of `strings.json` `exceptions`. A
service turns it into a `ServiceValidationError`, which Home Assistant translates. A
websocket or HTTP view error shows its text as is, so `backend_i18n.resolve_exception`
resolves it. Other text, such as the tab title, is in `backend_strings/<lang>.json`.

### Diagnostics

`diagnostics.async_get_config_entry_diagnostics` returns the options, the tab state, the
revision, the counts and the library document, never the entry data with the IGDB keys
and the PSN tokens. It redacts the loan parties, the notes, `acquired_from` and `online_id`.

### Design doc index

| Doc | Subject |
|---|---|
| [store-models](store-models.md) | The storage document, the records and the write path |
| [people-privilege](people-privilege.md) | The caller, the admin gate and the read projections |
| [events-api](events-api.md) | Services, websocket commands, events and the API surface model |
| [covers](covers.md) | The cover files, the upload and the cover view |
| [catalog-igdb](catalog-igdb.md) | The IGDB keys, the client, `search_catalog` and `add_game` |
| [scan-and-barcode](scan-and-barcode.md) | Barcode rules, the camera scanner and the scan service |
| [csv-import-export](csv-import-export.md) | The CSV format of the integration |
| [loans-home-keeper](loans-home-keeper.md) | Loans and their Home Keeper tasks |
| [wishlist-todo-sync](wishlist-todo-sync.md) | The wishlist and its per-person to-do list |
| [console-activity](console-activity.md) | The console listener and its play sessions |
| [psn-sync](psn-sync.md) | The PSN accounts, the trophies and the PSN play time |
| [entities](entities.md) | The coordinator, the sensors and the Backlog lists |
| [home-keeper-dependency](home-keeper-dependency.md) | The check, the tab, the companion and the repairs |
| [frontend-tab-card](frontend-tab-card.md) | The tab, the card, routing, i18n and the bundles |

## Trade-offs

- **A tab in the Home Keeper panel** over **a sidebar panel of its own**: 1 admin place for
  the home, and Home Keeper owns the history and the layout. The cost is the dependency.
- **Services registered at entry setup** over **services registered in `async_setup`**:
  the teardown reads the model, so registration and removal cannot disagree. A call
  during a reload gets "action not found".
- **1 document for the whole library** over **a file for each section**: 1 save is 1
  consistent state. A library of 5000 games is the design size.

## One-way doors

- The domain `home_keeper_games`, the static path `/home_keeper_games_static` and the
  tab path `/home-keeper/games`.
- The service names and fields, and the event names and payloads
  ([INTEGRATING.md](../INTEGRATING.md)).
- The storage key `home_keeper_games`, `const.STORAGE_VERSION` and the option key
  `currency`.
