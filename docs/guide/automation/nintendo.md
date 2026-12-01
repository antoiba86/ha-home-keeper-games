# Nintendo Switch

The library logs the play time of each game that a person plays on a Nintendo Switch or
Switch 2. It reads the daily usage report of the player in Nintendo Switch Parental
Controls, and keeps 1 play session for each game and day.

## Requirements

- The [Nintendo Switch Parental Controls](https://www.home-assistant.io/integrations/nintendo_parental_controls/)
  integration, set up with the Nintendo account of the parent. It adds a sensor for each
  player on each console, such as `sensor.alex_used_screen_time`.
- The console is on the internet, so that it sends the play time to Nintendo.
- Optional: the [IGDB keys](../start/installation.md#igdb-keys), so that a new game gets
  its details and cover.

## Add a player

1. Go to **Settings → Devices & services → Home Keeper Games** and select **Configure**.
2. Select **Submit** on the first page. The second page is **Consoles**.
3. In **New console**, select the used screen time sensor of the player. Select the person
   who is that player, and the platform **Switch 2** or **Switch**.
4. Select **Submit**.

To remove a player, clear it in **Consoles** on the same page. If you select a
PlayStation platform for a Nintendo player, the form shows an error.

## What the library records

- **1 session for each game and day.** When the sensor of the player changes, the library
  reads the usage report of today, at most 1 time in 5 minutes. A later report of the same
  day changes the minutes of the session. Only the added minutes go on the play time.
- **A known game.** The library finds the game by its title.
- **A new game.** The library adds the game and a digital copy on the platform of the
  player, as for a [PlayStation](playstation.md#what-the-library-records) console.
- **The progress.** A new game or a game in the backlog becomes **Playing**. The last
  played date and the play time change.

The report has no start time and no end time. So the session has only the date and the
minutes. The minutes that a player plays after the last report of a day can be lost.

The [Play log](../start/work-in-progress.md#play-log) page of the Games tab shows the
sessions, with the platform as the source. The event
`home_keeper_games_session_logged` fires for the first report of a game on a day, and
`home_keeper_games_session_updated` fires when a later report adds minutes
([Services and events](services.md#play-sessions)).
