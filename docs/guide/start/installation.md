# Installation

You install Home Keeper Games from the
[Marketplace](https://www.home-assistant.io/integrations/marketplace/) of Home Assistant.
The Marketplace replaced HACS in Home Assistant 2026.11. For an earlier version, see
[Install with HACS](#install-with-hacs).

It requires Home Assistant 2025.7 or later, and Home Keeper.

The video game version is in beta. Make a Home Assistant backup before you install it.

## Install Home Keeper first

1. Go to **Settings → Marketplace** and search for **Home Keeper**. Open it and select
   **Install**.
2. If **Settings → Repairs** asks for a restart, restart Home Assistant.
3. Add the Home Keeper integration in **Settings → Devices & services → Add
   integration**.

The Games tab needs Home Keeper version 0.30.0 or later.

## Install the library

1. Go to **Settings → Marketplace** and select **Add from link**. Enter
   `https://github.com/antoiba86/ha-home-keeper-games` and select **Add**. The
   Marketplace asks you to connect a GitHub account, because the project is not in its
   catalog.
2. Open the page of **Home Keeper Games**. In the menu with 3 dots, select **Include
   pre-releases** and confirm.
3. Make sure that the available version has a `b` in its number, such as `v0.5.0b18`. Do
   not install `v0.4.0`: it is the old version for books.
4. Select **Install**. If **Settings → Repairs** asks for a restart, restart Home
   Assistant.
5. Go to **Settings → Devices & services → Add integration**, and select **Home Keeper
   Games**.
6. Enter the currency of the prices and values of your games, such as `EUR` or `USD`.
   The default is the currency of Home Assistant.
7. Optional: enter a **Twitch client ID** and **Twitch client secret** to get game
   details from IGDB ([IGDB keys](#igdb-keys)).
8. Select **Submit**.

The Home Keeper panel then has a **Games** tab. Open it from the Home Keeper entry in
the sidebar.

To change the currency or the IGDB keys later, open **Settings → Devices & services →
Home Keeper Games** and select **Configure**.

## Updates to a new beta

With **Include pre-releases** on, each new beta shows in **Settings → Updates**. Restart
Home Assistant after each update.

## Install with HACS

Use these steps only with a Home Assistant version before 2026.11. When you update Home
Assistant later, the Marketplace takes over what you installed with HACS.

1. In [HACS](https://hacs.xyz/), open the menu with 3 dots and select **Custom
   repositories**. Enter `https://github.com/antoiba86/ha-home-keeper-games`, select the
   type **Integration** and add it.
2. Open **Home Keeper Games** and select **Download**.
3. Select **Need a different version?**, then select the newest version with a `b` in its
   number.
4. Download it and restart Home Assistant.
5. Continue with step 5 of [Install the library](#install-the-library).

To get the updates to a new beta, enable the **Pre-release** entity of Home Keeper Games
in the entity list of HACS, then turn it on.

## IGDB keys

IGDB is the game database of Twitch. With its keys, the library finds a game by title
and adds it with its summary, genres, release date, franchise and cover.

1. Sign in at [dev.twitch.tv/console](https://dev.twitch.tv/console). Twitch asks for
   two-factor authentication.
2. Select **Register Your Application**. Enter a name, the OAuth redirect URL
   `http://localhost`, and the category **Application Integration**.
3. Open the application. Copy the **Client ID**, then select **New Secret** and copy the
   secret.
4. Enter both in the setup step or in **Configure**.

The library checks the keys before it saves them. In **Configure**, keep the secret
empty to keep the stored secret, or clear the client ID to remove both keys.

## Setup messages

If Home Keeper is not ready, the setup stops with 1 of these messages:

| Message | What to do |
|---|---|
| Home Keeper Games requires Home Keeper. | Install Home Keeper from the Marketplace, restart Home Assistant, then add Home Keeper Games again. |
| Add the Home Keeper integration first. | Add the Home Keeper integration, then add Home Keeper Games again. |
| Update Home Keeper to version 0.30.0 or later. | Update Home Keeper in **Settings → Updates**, restart Home Assistant, then add Home Keeper Games again. |

## Repair issues

If Home Keeper goes away after the setup, the library keeps its data. The card, the
entities and the services still work. **Settings → Repairs** shows 1 of these issues:

- **Home Keeper is not installed.** Install Home Keeper from the Marketplace and
  restart Home Assistant.
- **Home Keeper is not set up.** Add or enable the Home Keeper integration.
- **Home Keeper is too old.** Update Home Keeper.

While the issue shows, the Games tab and the loan tasks are off. When Home Keeper is
ready again, the issue goes away. The tab and the tasks then come back with no restart.

## Data

The library is 1 JSON document in `.storage/home_keeper_games`. The covers are JPEG
files in `.storage/home_keeper_games_covers/`. Both are in each Home Assistant backup.
