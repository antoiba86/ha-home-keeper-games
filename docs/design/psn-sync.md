---
title: PSN sync
summary: How the PSN sync reads the trophies and the play time of each PSN account, links each PSN title to a game, and writes the progress rows.
implements:
  - custom_components/home_keeper_games/psn.py
  - custom_components/home_keeper_games/psn_client.py
  - custom_components/home_keeper_games/psn_sync.py
related: [console-activity, store-models, people-privilege, events-api]
source_hash: d710829a691b
---

# PSN sync

An admin signs in a person with the NPSSO token of their PSN account, in the options of
the integration. Every 6 hours the sync reads the play stats and the trophies of that
account. It adds the PS4 and PS5 games that the library does not have, and it writes the
PSN play time, the play dates and the trophies on the progress rows of that person.

## Goals

- **G1. The token stays in the entry data.** It comes in only through the options step.
  No service field, event, reply, log line or diagnostics has it.
- **G2. PSN wins.** The play time, the last played date and the trophies of a synced row
  are the PSN values. The play status, the rating and the review stay.
- **G3. 1 game for 1 title.** The sync links each PSN title id to a game and keeps the
  link, so a later sync and a later rename find the same game.
- **G4. A deleted game stays deleted.** The sync skips the title of a game that the
  admin deleted.
- **G5. Pure planning.** `psn.py` decides each change and imports no Home Assistant
  code. Only `psn_client.py` calls PSNAWP.

## Non-goals

- PS3 and PS Vita games. PSN has no play stats for them.
- The trophies of each game one by one. The sync keeps the counts of each grade.
- A sync of the friends, the presence or the store of PSN.

## Design

### Accounts and tokens

`entry.data["psn_npsso"]` is `{person_id: npsso}`. `entry.options["psn_accounts"]` is a
list of `{person_id, online_id}` (`psn.clean_accounts`), so the form can show each
account with no token. The options flow has a third step, `psn`, after `consoles`. It
keeps or removes the accounts, and signs in 1 person (`config_flow.async_psn_from_input`):
`psn_client.check_token` signs in and returns the online ID before the flow saves the
token. A person who signs in again gets the new token. An options update restarts the
sync. The diagnostics redact `online_id`.

### Passes

`PsnSync` runs a pass 30 seconds after Home Assistant has started or the entry has
loaded, every 6 hours (`const.PSN_SYNC_INTERVAL_S`), and with the admin-only service
`sync_psn`. The delay lets the setup finish, because a pass adds games with the library
services. A lock lets 1 pass run at a time. A pass syncs each account in turn:

1. `psn_client.fetch` reads `title_stats`, `trophy_titles`, and `trophy_titles_for_title`
   in chunks of 5 for each title that the store did not check before. It runs in the
   executor and returns plain dicts. PSNAWP sends at most 1 request each 3 seconds, so
   the first pass of an account with 200 games takes about 2 minutes.
2. `psn.title_row` keeps the PS4 and PS5 games. `psn.add_trophy_links` sets the trophy
   set id (`np_id`) of each checked title, or None for a title with no trophies.
3. `psn.linked_game` gives the game of each title: its link, else
   `activity.match_game` (the console sessions, then the title). With no game, the sync
   adds it with `activity_listener.async_add_game`, as the console listener does.
4. `psn.plan_rows` and `psn.sync_row` give the rows that change. A new row starts as
   `playing`. The start date is the first played date when the row has none.
5. `store.apply_psn_sync` writes the rows and `psn[person_id]`, fires the progress event
   of each row, then `psn_synced`.

### Store

The `psn` section has `{person_id: {synced_at, links}}`, and `links` has
`{title_id: {game_id, np_id}}`. `store.delete_game` sets `game_id` None on each link to
the game (`psn.forget_game`). The `trophies` field of a progress row is
`{progress, earned, defined}`, with `bronze`, `silver`, `gold` and `platinum` counts.
Only the sync sets it: `set_progress` and the import do not know it. It goes through
`projections.visible_progress`, so `share_progress` covers it. The export has the
`trophies` of each row, but not the `psn` section.

### Errors

`psn_client` turns each PSNAWP error into a `LibraryError`: `psn_auth` when PSN does not
accept the token, else `psn_unavailable`. `psn_auth` makes the repair issue
`psn_token_invalid_<person_id>`, and the next good pass deletes it. A start deletes the
issue of each person with no account now. The other accounts still sync.

## Trade-offs

- **An own PSN client** over **the token of the core PSN integration**: each person can
  sign in, and no code reads the entry of another integration. The cost is a second token
  for the account of the admin, and a token that stops after about 2 months.
- **The trophy counts** over **each trophy**: 1 call for each 50 games, not 1 for each
  game.
- **PSN wins** over **the higher value**: the maintainer chose it. A play time that a
  person logs by hand for a PS game goes away at the next sync.

## One-way doors

- The entry data key `psn_npsso`, the option key `psn_accounts` and their record keys.
- The store section `psn` and the progress field `trophies` with its keys.
- The service `sync_psn`, its reply, and the event `psn_synced`.
- The repair issue id `psn_token_invalid_<person_id>`.
