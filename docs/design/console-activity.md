---
title: Console activity
summary: How the activity listener turns the media player of a PlayStation console into play sessions, how the Nintendo listener sets the daily play time of a Switch player, and how both find or add the game.
implements:
  - custom_components/home_keeper_games/activity.py
  - custom_components/home_keeper_games/activity_listener.py
  - custom_components/home_keeper_games/nintendo.py
  - custom_components/home_keeper_games/nintendo_listener.py
related: [store-models, catalog-igdb, events-api, psn-sync]
source_hash: aa4ee741fd30
---

# Console activity

An admin adds a console in the options of the integration: a media player of the
PlayStation Network integration, the person who plays on it, and its platform. While the
console plays a game, the listener keeps a play session open. When the game changes or
the console stops, the session closes and its minutes go on the play time. A console can
also be a player of Nintendo Switch Parental Controls: then the library sets 1 session for
each game and day from the daily usage report of that player.

## Goals

- **G1. No lost time.** An open session is in the store. A reload of the entry continues
  it, and a stop of Home Assistant closes it at the stop time.
- **G2. A short outage is not a stop.** An `unavailable` or `unknown` state keeps the
  session. The next known state decides, and a close uses the time of the first unknown
  state.
- **G3. 1 game for 1 title.** A title id that a past session has maps to the same game,
  also after a change of its title.
- **G4. Pure planning.** `activity.py` decides each step and imports no Home Assistant
  code. `activity_listener.py` only reads states and calls the store.

## Non-goals

- A direct connection to PSN in the listener. It reads the core PlayStation Network
  integration. The trophies and the PSN play time come from the PSN sync
  ([psn-sync](psn-sync.md)).
- Other sources, such as Xbox or Steam. The console record has a `source`, so a later
  source adds a value, not a new shape.
- The start and the end of a Nintendo session. The usage report gives only the minutes of
  each game for today.
- Sessions shorter than 1 minute. They are deleted.

## Design

### Consoles

`entry.options["consoles"]` is a list of `{entity_id, person_id, platform, source}`.
`activity.clean_consoles` keeps the valid ones, 1 for each entity. The options flow has a
second step, `consoles`, after the settings step: it keeps or removes the consoles and
adds 1 (`config_flow.consoles_from_input`). An options update restarts the listener.

### States

The PSN media player is `playing` with `media_title` (the game name) and
`media_content_id` (the PSN title id, such as `PPSA01234_00`) while a game runs, `on` in
the menu, and `off` when the console is off. `activity.now_playing` gives
`{title, title_id}` or None. `activity.next_step` compares it with the open session:

| Open session | Now | Step |
|---|---|---|
| none | a game | `open` |
| a game | none | `close` |
| a game | the same game | `keep` |
| a game | another game | `switch`: close, then open |
| any | `unavailable` or `unknown` | `keep`, and note the time |

The same game is the same title id, else the same `models.title_key` of the title.

### Sessions

`store.start_session` adds an open session (`source: psn`, `external_id` = the title id,
`started_at` = now, `minutes: null`) and fires `session_started`. A new or `backlog`
progress row becomes `playing` (`models.session_start_progress`). `store.end_session`
sets `ended_at` and `minutes` (`models.session_minutes`) and fires `session_logged`, and
the minutes go on the row as for `log_session`. Under 1 minute, it deletes the session
and fires `session_deleted`.

At the start, the listener takes the open session of each console from the store, with
`restored` set. If the console plays that game, the session continues. If it plays
nothing or another game, the end of the old session is not known (a crash), so the
session is deleted. A 2nd read runs `START_DELAY_S` (30 s) later: after a reload the entry is
still in setup at the 1st read, so `add_game` refuses a new game, and the 2nd read adds it.
At `homeassistant_stop` each open session closes, and a later read does nothing.

### Games

`activity.match_game` returns the game of the newest session of the source with the
same title id, else the oldest game with the same title. With no match,
`activity_listener.async_add_game` calls `add_game` with `lookup: true` and the platform,
so IGDB adds the details when it has a game with that title. When IGDB is not set up, it
calls `add_game` with `needs_details: true`. A new game gets a digital copy on the
platform of the console. "Change IGDB game" in the tab corrects a wrong match. The PSN
sync adds its games with the same function.

### Nintendo

A console of source `nintendo` is the player sensor of Nintendo Switch Parental Controls
(`sensor.*`, the used screen time of 1 player), on `switch2` or `switch`. The form finds
the source from the entity domain. `nintendo_listener.NintendoListener` watches the
sensor. A change calls `nintendo_parental_controls.player_usage_report` with the sensor
and its device, at most 1 time in 5 minutes and 1 more time at the end of the 5 minutes
(a `Debouncer`). A pass also runs 30 s after the start. The reply is the apps of today
with their minutes and no id. `nintendo.usage_apps` keeps the titles with 1 minute or
more, 1 time each. `activity.match_game` finds the game by its title, else
`async_add_game` adds it. `store.set_day_session` keeps 1 closed session for each person,
game, platform and day (`models.day_session`), with no start and no end. The first report
adds it (`session_logged`). A report with more minutes changes it (`session_updated`),
and only the added minutes go on the play time. A report with the same or fewer minutes
changes nothing.

## Trade-offs

- **The core PSN integration** over **an own PSN client**: no token in this
  integration, and Home Assistant keeps the login. The cost is a poll interval of that
  integration, so a session can start or end up to 1 poll late.
- **1 session for each day** over **1 session for each report**: the Play log shows 1
  row for each game and day. The cost is that the minutes after the last report of a day
  are lost when the sensor starts the next day.
- **Close at stop** over **keep open over a restart**: a restart splits a session in 2,
  and the time of the restart does not count as play.

## One-way doors

- The option key `consoles` and its record keys.
- The session `source` value `psn` and the meaning of `external_id` (the PSN title id).
- The session `source` value `nintendo`, 1 session for each person, game, platform and day.
- A console record of source `nintendo` with a `sensor.*` entity.
- The events `session_started` and `session_updated`.
