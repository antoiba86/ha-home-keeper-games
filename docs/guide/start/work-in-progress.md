# Work in progress

Home Keeper Games is a change of Home Keeper Library from books to video games. The change
is in progress, and only [beta versions](installation.md#install-the-library) have it, so
this guide does not describe each page of the tab.

## What works now

- The **Games** tab of the Home Keeper panel, with the rooms, shelves and items.
- A barcode scan into a shelf. A [barcode lookup](#barcode-lookup) finds the name of a
  new barcode, else the scan asks for the title.
- Copies with a platform, a physical or digital format, and the barcode of the case.
- [Play progress](#play-progress) for each person on each platform.
- The [Play log](#play-log) of each person, with each play session.
- [IGDB game](#igdb-game): correct the IGDB details of a game.
- A [Telegram blueprint](../automation/telegram.md) that adds a game from a chat.
- [Play time from a PlayStation console](../automation/playstation.md).
- Loans with a Home Keeper task, and a wishlist for each person.
- A CSV import and export in the format of Home Keeper Games.
- The [dashboard card](../views/dashboard-card.md), the sensors and the
  [services](../automation/services.md).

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

## Home Keeper export

The Home Keeper export holds the section of Home Keeper Games. 1 export and 1 import move
Home Keeper and Home Keeper Games together. The import adds a record or updates the record
that matches, and never deletes a record that is not in the file.

## Barcode lookup

For a scanned barcode that no copy has, a barcode service gives the name of the game, and
IGDB gives the details for that name, as for a title. The platform of the copy is the
platform of the scan setup. With **Other** in the setup, it is the platform from the
service. For a barcode that no service knows, the scan asks for the title.

- **UPCitemdb** needs no setup. It gives 100 lookups a day and 6 lookups a minute for
  each Home Assistant. A fast scan of a full shelf can go past the limit, and then the
  scan asks for the titles.
- **[ScanDex](https://scandex.gamery.app/documentation/api/)** knows more game editions.
  It needs the API token of a ScanDex account.

To add the ScanDex token, open **Configure** of Home Keeper Games in
**Settings → Devices & services**. Then enter the token in **ScanDex token**.
**Barcode source** sets the service that the library asks first. The other service is the
fallback. To delete the token, select **Remove the ScanDex token**.

Only the barcode goes to the service. The [Telegram blueprint](../automation/telegram.md)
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

![The Change IGDB game dialog with 3 results](../../images/igdb-dialog-desktop.png)

![The Change IGDB game dialog at phone width](../../images/igdb-dialog-mobile.png)
