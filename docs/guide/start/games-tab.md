# Games tab

An admin manages the library in the **Games** tab of the Home Keeper panel.

## What you can do

- Keep the rooms, the cabinets, the shelves and the games on them.
- Scan a barcode into a shelf. A [barcode lookup](#barcode-lookup) finds the name of a
  new barcode, else the scan asks for the title.
- Keep copies with a [platform](#consoles), a physical or digital format, and the barcode of
  the case.
- Set the [play progress](#play-progress) of each person on each platform.
- Read the [Play log](#play-log) of each person, with each play session.
- Correct the [IGDB game](#igdb-game) of a game.
- Keep the loans, each with a Home Keeper task, and a wishlist for each person.
- Import and export a [CSV file](#csv-files) in the format of Home Keeper Games, also to
  update many games at once.

The library can also add a game [from Telegram](../automation/telegram.md), and record the
play time from [PlayStation](../automation/playstation.md) and
[Nintendo Switch](../automation/nintendo.md).

## Digital games

To add a digital game, select **Add game**, keep **I own this game** on, and set the format
to **Digital**. A digital copy has no shelf, so the list shows "Digital" as its place.

The list and the search show the games that you own. If a search also matches games with no
copy, a link below the filters shows them.

![The Add game dialog for a digital game](../../images/add-game-desktop.png)

![A search with a match that you do not own](../../images/search-not-owned-desktop.png)

## Consoles

The platform of a copy is 1 of these consoles, **PC** or **Other platform**:

| Brand | Consoles |
| --- | --- |
| PlayStation | PS5, PS4, PS3, PS2, PS1, PS Vita, PSP |
| Nintendo | Switch 2, Switch, Wii U, Wii, GameCube, Nintendo 64, SNES, NES |
| Nintendo portable | 3DS, DS, Game Boy Advance, Game Boy Color, Game Boy |
| Xbox | Xbox Series, Xbox One, Xbox 360, Xbox |
| Sega | Dreamcast, Saturn, Mega Drive, Master System, Game Gear |

The first part of the platform menu is **In your library**: the consoles of your copies.
Below it are the other consoles, by brand. Type the first letters of a console to go to it.

![The platform menu of a copy, with the consoles of the library first](../../images/platform-menu-desktop.png)

![The platform menu at phone width](../../images/platform-menu-mobile.png)

In the **Games** tab, each cover shows the icon and the short name of the consoles of its
copies. A game with copies for more than 2 consoles shows 2 of them and the number of the
others, such as **+1**. A copy with **Other platform** shows no icon.

![The Games tab with the consoles on each cover](../../images/games-desktop.png)

![The Games tab at phone width](../../images/games-mobile.png)

Many old games have no barcode, or the [barcode lookup](#barcode-lookup) does not know
it. Then you type the title. A shop often writes only "Xbox" or "PlayStation" for any
console of that brand, so the lookup does not set a platform from the brand alone.

## Play progress

Each person has 1 progress row for each platform of a game. A row has the play status
(**Backlog**, **Playing**, **Completed** or **Abandoned**), a rating, the play time in
minutes, the start, completion and last-played dates, the number of completions and a
private review.

Open a game in the **Games** tab. The **Progress** part has 1 chip for each platform that
has a copy or a row. Select a chip to edit the row of that platform. Select
**+ Platform** to add a row for another platform. **Remove this platform** removes the
row. The household lines show the shared rows of the other people, such as "Switch 2
Completed".

![The Progress part of a game, with a chip for each platform](../../images/progress-desktop.png)

![The Progress part of a game at phone width](../../images/progress-mobile.png)

When the status changes to **Completed**, the date of completion is today and the number
of completions goes up by 1.

## Play log

The **Play log** page of the **Games** tab shows the play time of 1 person. Select the
person at the top. Each row is 1 game on 1 platform, with the play status, the play
time, the number of sessions and the last played date. The game played last is first.

Select a row to see its sessions. A console session shows its start and end time, and
each session shows its source, **PSN** or **Manual**. **Delete** removes a wrong session
and takes its minutes off the play time. **Log session** adds a session by hand.

![The Play log of Alex with the sessions of Outer Wilds](../../images/playlog-desktop.png)

![The Play log at phone width](../../images/playlog-mobile.png)

A user who is not an admin sees the log of a person who shares the progress, and their
own log.

## CSV files

An admin can change many games at once in a spreadsheet:

1. In the **Games** tab, select **Settings** and export the library as a CSV file.
2. Edit the cells in a spreadsheet app. Keep the `game_id` and `copy_id` columns, because
   they tell the import which game and which copy a row is.
3. Save the file as CSV.
4. In the **Games** tab, select **Import** and choose the file.
5. Select **Update the games that are in the library**.
6. Check the preview. It shows each change, such as "price: 20 → 15", and each error.
7. Select **Import** to save the changes, or **Discard** to save nothing.

![The import preview with the changes of 2 games and an error](../../images/import-update-desktop.png)

![The import preview at phone width](../../images/import-update-mobile.png)

- An empty cell or a missing column changes nothing. An import never deletes a game or a
  copy, and it cannot make a field empty. To do that, use the **Games** tab.
- A game with more than 1 copy has 1 row for each copy. Edit the title, genres and other
  game cells in only 1 of the rows.
- A row with an error changes nothing. The other rows are imported.
- The play progress stays, unless you select **Replace the progress**.
- A spreadsheet app can change a date, a price or a barcode. The import reads `25/12/2026`
  and `12,50`. If it cannot be sure, as with `04/06/2026` or `5.02E+12`, the row is an
  error. Then write the date as `2026-06-04`, or write the full barcode.

## Home Keeper export

The Home Keeper export holds the section of Home Keeper Games. 1 export and 1 import move
Home Keeper and Home Keeper Games together. The import adds a record or updates the record
that matches, and never deletes a record that is not in the file.

## Barcode lookup

A scanned barcode that no copy has goes to UPCitemdb, which gives the name of the game.
IGDB then gives the details for that name, as for a title. If UPCitemdb does not know the
barcode, the scan asks for the title. The copy gets the platform of the scan setup, or the
platform from UPCitemdb if the setup has **Other**.

UPCitemdb needs no setup and no account. It gives 100 lookups a day and 6 lookups a
minute for each Home Assistant. A fast scan of a full shelf can go past the limit, and
then the scan asks for the titles.

Only the barcode goes to UPCitemdb. The [Telegram blueprint](../automation/telegram.md)
and other automations can use the lookup with `add_game`, `lookup: true` and a `barcode`
with no title.

## IGDB game

With the [IGDB keys](installation.md#igdb-keys), a game gets its details and its cover
from IGDB. If an automation added the wrong game, or IGDB did not find the title, correct
the game in the tab:

1. Open the game in the **Games** tab.
2. Select **Change IGDB game**. For a game that needs details, you can also select
   **Find in IGDB** in the banner.
3. The dialog searches the title of the game, on the platform of its copies. To search
   again, change the text or the platform and select **Search**.
4. Select the correct game, then select **Use this game**.

The title, summary, genres, release date, franchise and cover come from IGDB. The tags,
notes, copies, progress and loans do not change. A cover that you uploaded stays. A game
that is already in the library shows **In library**, and you cannot select it.

To use the IGDB cover in place of a cover that you uploaded, select **Remove cover** below
the cover. If the game has no IGDB game, or the IGDB keys are not set, the game gets no
cover.

![The Change IGDB game dialog with 3 results](../../images/igdb-dialog-desktop.png)

![The Change IGDB game dialog at phone width](../../images/igdb-dialog-mobile.png)
