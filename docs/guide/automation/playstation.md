# PlayStation

The library logs a play session for each game that a PlayStation console plays. The
minutes of the session go on the play time of that game. With a PSN account for a
person, the library also reads the trophies and the PSN play time of that person.

## Requirements

- The [PlayStation Network](https://www.home-assistant.io/integrations/playstation_network/)
  integration, set up with your account. It adds a media player for each console, such as
  `media_player.playstation_5`.
- Optional: the [IGDB keys](../start/installation.md#igdb-keys), so that a new game gets
  its details and cover.

## Add a console

1. Go to **Settings → Devices & services → Home Keeper Games** and select **Configure**.
2. Select **Submit** on the first page. The second page is **Consoles**.
3. In **New console**, select the media player of the console. Select the person who
   plays on it and the platform.
4. Select **Submit**.

To remove a console, clear it in **Consoles** on the same page. Each console is for 1
person. If 2 people play on 1 console, the sessions go to the person of the console.

## What the library records

- **A known game.** The library finds the game by its PlayStation title ID, or by its
  title. A game that you renamed with **Change IGDB game** still matches.
- **A new game.** The library adds the game and a digital copy on the platform of the
  console. With the IGDB keys, the game gets its details when IGDB has a game with the
  same title. Else the game shows **This game needs details** in the tab: select
  **Change IGDB game** to correct it.
- **The progress.** A new game or a game in the backlog becomes **Playing**. The last
  played date and the play time change.
- **A short session.** A session of less than 1 minute is not kept.

The PlayStation Network integration reads PSN at an interval, so the start and the end of
a session can be a short time late.

- **No PSN data for a time.** The session continues. If the game stopped in that time,
  the end of the session is the start of that time.
- **Restart of Home Assistant.** The session ends at the stop, and a new session starts
  after the restart.

The [Play log](../start/work-in-progress.md#play-log) page of the Games tab shows the
sessions of each person, and **Delete** removes a wrong one. Automations can use
`list_sessions` and `delete_session` ([Services and events](services.md#play-sessions)). The events
`home_keeper_games_session_started` and `home_keeper_games_session_logged` fire when a
session starts and ends.

## Trophies and PSN play time

With the PSN account of a person, the library reads the PS4 and PS5 games of that account
every 6 hours: the play time, the play dates and the trophies of each game.

### Sign in a person

1. On a computer, sign in at [playstation.com](https://www.playstation.com) with the PSN
   account of the person.
2. In the same browser, open <https://ca.account.sony.com/api/v1/ssocookie>. The page
   shows `{"npsso":"..."}`. Copy the 64 characters between the quotes. This is the NPSSO
   token. Keep it secret: it gives access to the account.
3. Go to **Settings → Devices & services → Home Keeper Games** and select **Configure**.
4. Select **Submit** on the first 2 pages. The third page is **PSN accounts**.
5. Select the **Person**, paste the token in **NPSSO token**, and select **Submit**.

The library signs in before it keeps the token, and the first sync starts 30 seconds
later. The first sync of a big account can take some minutes. The token stays in the setup of the integration. No service, event, log or
diagnostics file shows it.

To remove an account, clear it in **PSN accounts** on the same page.

### What the sync writes

- **A new game.** A PS4 or PS5 game that the library does not have gets a digital copy,
  as for a console. A game that you delete does not come back.
- **The play time.** The PSN play time replaces the play time of the game on that
  platform. A play time that you set by hand for a PS game changes at the next sync.
- **The dates.** The last played date is the PSN date. The start date is the first
  played date if the game has none.
- **The trophies.** The progress in percent and the number of bronze, silver, gold and
  platinum trophies, earned and in total.
- **The play status.** A new game is **Playing**. The sync does not change the play
  status of a game that you have.

PS3 and PS Vita games are not in the sync, because PSN has no play time for them. The
trophies are part of the progress, so a person who does not share their progress does
not share their trophies.

### See the trophies

Open a PS4 or PS5 game in the Games tab. In the **Progress** part, a trophy line shows
the percent and the earned and total count of each grade. **From PSN** under the play
time and the last played date tells you that the next sync sets them.

![The Progress part of a game with its PSN trophies](../../images/trophies-desktop.png)

![The trophies at phone width](../../images/trophies-mobile.png)

The [Play log](../start/work-in-progress.md#play-log) rows and the **Playing** rows of
the [card](../views/dashboard-card.md) show the trophy percent next to a cup.

![The Playing rows of the card, with the trophy percent of a PS5 game](../../images/card-trophies-mobile.png)

### When the token stops

A token stops after about 2 months. Then a repair shows in **Settings → Repairs**: "The
PSN token of *person* does not work". Get a new token and sign in that person again: the
new token replaces the old one, and the repair goes away at the next good sync.

To sync now, call `home_keeper_games.sync_psn`
([Services and events](services.md#psn-sync)). The event `home_keeper_games_psn_synced`
fires after each sync of a person.
