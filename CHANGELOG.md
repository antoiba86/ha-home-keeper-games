# Changelog

Each change that a user can see is in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). `manifest.json` `version`
is the single source of truth (see `RELEASE.md`).

## [0.6.0b2] - 2026-12-31

### Fixed

- **Digital games in the library.** A digital game that you add in the **Games** tab now
  shows in the list and in the search, with "Digital" in place of "No shelf". The search
  also tells you when it leaves out a game that you do not own.

## [0.6.0b1] - 2026-12-29

### Changed

- **Removable uploaded covers.** The game page has a **Remove cover** button for a cover
  that you uploaded. If the game has an IGDB game, the IGDB cover comes back. The "Custom
  cover" badge no longer shows on the games list or on the game page.

## [0.5.0] - 2026-12-20

This is the first stable version for video games. It is a new integration with the domain
`home_keeper_games`, and it does not read the data of version 0.4.0. If you use 0.4.0 for
books, do not update it.

### Added

- **[Video game library](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab).**
  Keep the video games of your home: the copies with their platform, format, region and
  edition, and the shelf of each physical copy. Loans, wishlists and the shelf scan work
  as they did for books.
- **[Console platforms](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#consoles).**
  Select 1 of 29 consoles for a copy, from the NES to the PS5 and the Switch 2. Each cover
  shows the icons of the consoles that you have the game for.
- **[Play progress](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#play-progress).**
  Each person has a play status, a rating, the play time, dates and a private review for
  each platform of a game. The card, the Backlog to-do list and the sensors show it.
- **[IGDB game details](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/installation#igdb-keys).**
  Enter a Twitch client ID and secret, and the library gets the summary, genres, release
  date, franchise and cover of a game. If a match is wrong, select the correct game in the
  tab.
- **[Barcode lookup](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#barcode-lookup).**
  For a new barcode, UPCitemdb gives the game name, and IGDB gives the details and the
  cover. UPCitemdb needs no account.
- **[CSV game updates](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#csv-files).**
  Export your games, edit them in a spreadsheet, and import the file to update them all at
  once. A preview shows each change, and you import the file or discard it.
- **[Play log](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#play-log).**
  See the play time of each person for each game, with each play session. Log a session by
  hand, or from an automation.
- **[PlayStation play time](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/playstation).**
  Add a console of the PlayStation Network integration, and each game that you play on it
  becomes a play session. A game that the library does not have is added.
- **[PlayStation trophies](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/playstation#trophies-and-psn-play-time).**
  Sign in each person with their PSN account, and the library reads their trophies and
  play time every 6 hours. The game page, the Play log and the card show the trophies.
- **[Nintendo Switch play time](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/nintendo).**
  Add a player of Nintendo Switch Parental Controls, and the library logs the play time of
  each game for each day.
- **[Telegram blueprint](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/telegram).**
  Send `/juego Hades switch` to your Telegram bot to add the game with its details and a
  copy on that platform. The reply has an Undo button and an Edit button.

### Changed

- **New names for automations.** The services, events and entities use the domain
  `home_keeper_games` and game words, such as `add_game` and `set_progress`. Update each
  automation that used the book version.
- **New Home Keeper Games icon.** The icon is a house with the buttons of a game
  controller.

### Removed

- **Book features.** Open Library, the ISBN fields, the book details and the Goodreads and
  StoryGraph files are gone. The CSV import and export use only the format of Home Keeper
  Games.

### Security

- **Private loan notes.** Only an admin can now read the note of a loan, because it can
  name the borrower.
- **Safer CSV export.** A spreadsheet app no longer runs a title or another text as a
  formula. An export still imports with no change.

## [0.5.0b25] - 2026-12-20

### Added

- **[CSV game updates](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#csv-files).**
  Export your games, edit them in a spreadsheet, and import the file to update them all at
  once. A preview shows each change, and you import the file or discard it.

## [0.5.0b24] - 2026-12-20

### Added

- **[Console icons](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#consoles).**
  Each cover in the **Games** tab shows the consoles that you have the game for. The
  platform menu also has the icons, and starts with the consoles of your library.

## [0.5.0b23] - 2026-12-19

### Added

- **[Retro consoles](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#consoles).**
  You can now select 22 older consoles for a game, from the NES to the Wii U. A barcode
  scan and the IGDB search find games for these consoles too.

## [0.5.0b22] - 2026-12-19

### Removed

- **ScanDex barcode lookup.** The barcode lookup now uses only UPCitemdb, which needs no
  account. The ScanDex token and **Barcode source** are gone from Configure, and the
  library deletes a stored token at the next start.

## [0.5.0b21] - 2026-12-19

### Changed

- **New Home Keeper Games icon.** The icon is now a house with the buttons of a game
  controller, in place of a stack of books. The sensors and each new loan task also show
  new symbols.

## [0.5.0b20] - 2026-12-19

### Security

- **Private loan notes.** Only an admin can now read the note of a loan, because it can
  name the borrower.
- **Safer CSV export.** A spreadsheet app no longer runs a game title or another text as a
  formula. An export still imports with no change.

## [0.5.0b19] - 2026-12-18

### Changed

- **Marketplace install messages.** The messages about a missing Home Keeper now tell you
  to install it from the Marketplace of Home Assistant. They name HACS only for Home
  Assistant before 2026.11.

### Fixed

- **Missing IGDB covers.** A game from IGDB now gets its full cover when the image arrives
  in more than 1 part. Before, the game sometimes got no cover.

## [0.5.0b18] - 2026-12-11

### Fixed

- **Play session after reload.** A game that a console plays when you reload Home Keeper
  Games now gets its play session. Before, a game that was not in the library got no
  session until the console played another game or stopped.

## [0.5.0b17] - 2026-12-02

### Added

- **[Barcode lookup](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#barcode-lookup).**
  For a new barcode, ScanDex or UPCitemdb gives the game name, and IGDB gives the details
  and the cover. With a ScanDex token in Configure, you select the service that the
  library asks first; with no token, the library uses UPCitemdb.

## [0.5.0b16] - 2026-12-01

### Added

- **[Nintendo Switch play time](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/nintendo).**
  Add the player of Nintendo Switch Parental Controls as a console in the options, and the
  library logs the play time of each Switch game for each day. A game that the library
  does not have is added.

## [0.5.0b15] - 2026-11-30

### Added

- **[Trophies in the Games tab](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/playstation#see-the-trophies).**
  A PS4 or PS5 game shows its PSN trophies on the game page: the percent and the count of
  each grade. The Play log and the card show the trophy percent, and the game page marks
  the play time and the last played date that the next PSN sync sets.

## [0.5.0b14] - 2026-11-29

### Added

- **[PlayStation trophies](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/playstation#trophies-and-psn-play-time).**
  Sign in each person with their PSN account in the options, and every 6 hours the
  library reads the trophies and the PSN play time of their PS4 and PS5 games. The PSN
  play time replaces the play time in the library, and a game that the library does not
  have is added.

## [0.5.0b13] - 2026-11-27

### Added

- **[Play log](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#play-log).**
  A Play log page in the Games tab shows the play time of each person for each game and
  platform. Open a game to see its sessions, and log a session by hand.

## [0.5.0b12] - 2026-11-27

### Added

- **[PlayStation play time](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/playstation).**
  Add a console of the PlayStation Network integration in the options, and each game
  that you play on it becomes a play session with its minutes. A game that the library
  does not have is added with a digital copy.

## [0.5.0b11] - 2026-11-27

### Added

- **[Play sessions](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/services#play-sessions).**
  Log a play session of a game with its minutes, from an automation or a script. The
  minutes go on the play time, a game in the backlog becomes Playing, and each session
  stays in the history of the person.

## [0.5.0b10] - 2026-11-27

### Changed

- **Game words in the actions.** The names and descriptions of the actions, the errors
  and the repair issues say games and cabinets in place of books and bookcases, in each
  language. On a new install, the count sensor is `sensor.home_keeper_games_games`.

## [0.5.0b9] - 2026-11-26

### Changed

- **Game words in the tab.** The tab, the card and the Home Keeper companion list say
  games in place of books in each language, and a bookcase is now a cabinet. The names
  and descriptions of the actions still say books.

## [0.5.0b8] - 2026-11-26

### Added

- **[Telegram blueprint](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/telegram).**
  Send `/juego Hades switch` to your Telegram bot to add the game with its IGDB details
  and a copy on that platform. The reply has an Undo button, and an Edit button that
  opens the game in the tab.

## [0.5.0b7] - 2026-11-25

### Added

- **[Change of IGDB game](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#igdb-game).**
  When an automation adds the wrong game, or IGDB does not find the title, select the
  correct IGDB game from the game page in the tab. Its title, details and cover replace
  the old ones, while the copies, progress, notes and loans stay.

## [0.5.0b6] - 2026-11-25

### Added

- **[Game details from IGDB](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/services#igdb).**
  Enter a Twitch client ID and secret in the options, then find games with
  `search_catalog` and add a game with its summary, genres, release date, franchise and
  cover in 1 call to `add_game`.

## [0.5.0b5] - 2026-11-24

### Changed

- **[Play progress for each platform](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab#play-progress).**
  In place of a reading status, each person has a play status, a rating, the play time,
  dates, a completion count and a private review for each platform of a game. The card,
  the Backlog to-do list and the sensors use it, and `set_reading` is now `set_progress`
  with a `platform` field, so update each automation that uses the reading services,
  events or entities.

## [0.5.0b4] - 2026-11-23

### Changed

- **Copy details.** Each copy has a platform, a physical or digital format, a storefront,
  a region, an edition, a steelbook mark and its own barcode, and a digital copy is on no
  shelf. The signed and first edition marks are gone.

## [0.5.0b3] - 2026-11-23

### Changed

- **Game details.** A game has a summary, genres, a release date and a franchise, and it
  keeps its tags and notes. The authors, subtitle, publisher, page count, language,
  subjects and series of a book are gone, and the to-do items show only the title.

## [0.5.0b2] - 2026-11-21

### Changed

- **Service and event names.** The services, the events and the stored records use "game"
  and "unit" in place of "book" and "bookcase", such as `add_game`, `game_id` and
  `home_keeper_games_game_added`. Update each automation that calls a service or listens
  for an event.

## [0.5.0b1] - 2026-11-21

### Changed

- **[Retail barcode scanning](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/games-tab).**
  A scan reads any EAN-13, EAN-8 or UPC-A barcode, and a new barcode asks for the title.
  A book has 1 barcode field in place of its 2 ISBN fields, and `scan_isbn` is now
  `scan_barcode`.

### Removed

- **Open Library.** The library no longer reads details or covers from Open Library, and
  no longer sends books to it. Upload a photo to give a book a cover.
- **Goodreads and StoryGraph files.** The CSV import and export use only the format of
  Home Keeper Games.

## [0.4.0] - 2026-10-25

### Added

- **Open Library title match.**
  When a scanned ISBN has no match, the library looks for the title that you type on Open
  Library and asks if it is your book. If you confirm, the book gets the description,
  subjects and cover from Open Library, and keeps your ISBN.
- **SBN numbers.**
  You can type the 9-digit SBN of an old UK book where the library asks for an ISBN. The
  library finds and stores the book with the matching ISBN.

### Changed

- **Older Home Assistant.** The library now works with Home Assistant 2025.7 and later.
  Before, it needed 2026.9.

## [0.3.0] - 2026-10-12

### Added

- **Send books to Open Library.**
  An admin can connect an Open Library account and send a book that Open Library does not
  have, and the library links the new record. The **Not on Open Library** filter lists
  these books.
- **Title for unmatched scans.**
  If Open Library has no match for a scanned book, the scan stops and asks for its title,
  so you can find the book again later. You can also add the other details and a photo of
  the cover, or remove the scan.
- **Library in Home Keeper export.**
  The Home Keeper export file now holds your whole library: books, shelves, reading
  status, loans and wishlists. Its import brings them back or applies your edits, and a
  bundle export also holds the covers.

### Changed

- **Home Keeper betas.** The library works with a beta of Home Keeper. It does not
  check the Home Keeper version number now.
- **Camera on HTTP pages.** On an `http://` address, the scan says at once that the
  camera needs HTTPS, and it does not start the camera. **Enter ISBN** still works.
- **Integration icon.** Home Keeper Library now has its own icon: the Home Keeper house
  with a stack of books. It shows on the integration pages of Home Assistant.

### Fixed

- **Black camera after scan.** The camera picture stays on after each scan, so you can
  scan the next book at once. If the picture stops, tap it to start the camera again.
- **Camera after Back.** If you leave the scan step while the camera starts, the camera
  stops.
- **Changed ISBN.** When you change the ISBN of a book, its ISBN-10 changes too.
- **Custom covers.** A custom cover stays if the Open Library cover cannot be read. An
  Open Library cover does not replace a cover that you upload during its download.
- **Library CSV import.** A row with a bad copy value adds no book. A book with 2 or
  more copies counts 1 time in the reading totals.
- **ISBN with other digits.** An ISBN cell with a digit such as "²" does not stop the
  import. That row gets no ISBN.
- **Card updates after a reload.** The dashboard card shows changes again after a
  reload of the integration.
- **Wishlist privacy.** A user who is not an admin does not see the to-do list of the
  wishlist of another person.
- **Text after an error.** If a dialog or the notes editor cannot save, it keeps the
  text that you typed. A change that fails shows the stored value again.
- **Import preview.** If you change the import settings quickly, the preview shows the
  result of the last settings.
- **Home Keeper link.** A Home Keeper that refuses a field of the library no longer stops
  the setup of the library.

## [0.2.0] - 2026-10-05

### Added

- **ISBN barcode scan.** Scan the ISBN barcode of each book with a
  phone. The book goes on the selected shelf with its details and cover from Open
  Library. Enter the ISBN by hand for a book with no barcode.
- **Rooms and shelves.** Record the rooms, bookcases and
  shelves of the home. Each copy shows its shelf.
- **Book search and filters.** Find a book by its title, author, ISBN,
  series or notes. Filter the library by room, shelf, reader, subject and reading status.
- **Reading status and notes.** Each person keeps a reading status, a
  rating, the page, the dates and private notes for each book. Each copy keeps its
  format, condition, price and value.
- **Lent and borrowed books.** Record the books that are lent out or
  borrowed. Each due date gets a Home Keeper task, and the completed task returns the book.
- **Per-person wishlist.** Each person has a wishlist. The books to buy go
  to a to-do list of that person.
- **Goodreads and StoryGraph import.** Bring a reading history in
  from a Goodreads or StoryGraph CSV file, with a preview first. Export the library to a
  CSV file that both read.
- **[Dashboard card](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/dashboard-card).** Each user gets a dashboard card with their
  reading and their yearly goal. The card also shows the books to read next and the
  household activity.
- **[Per-person entities](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/services).** Each person gets a To read list and sensors for
  the books read this year and the books in progress.
- **[Services and events](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/services).** Each operation of the Library tab is a service
  for automations. Each change fires an event.
- **[People and privacy](https://antoiba86.github.io/ha-home-keeper-games/docs/guide/people-and-privacy).** Prices, borrower names and private
  notes stay with the admins. Each person can stop sharing their reading status.
