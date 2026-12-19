---
sidebar_position: 1
slug: /intro
title: Introduction
---

# Home Keeper Games

Home Keeper Games is a Home Assistant integration for the video games of a household. It
records the rooms and shelves of the home, the games and their copies, the play progress
of each person, the loans and a wishlist.

**Home Keeper Games requires [Home Keeper](https://github.com/prestomation/ha-home-keeper).**
Install and set up Home Keeper first. The library adds a **Games** tab to the Home
Keeper panel.

![The game list of the Games tab in Home Keeper](/img/screenshots/games-desktop.png)

## Features

- **Scan.** Fill a shelf with the camera of a phone. Each barcode adds a copy.
- **Shelves.** Each physical copy has a room, a cabinet and a shelf, so a search finds it.
- **Play progress.** Each person has a play status, a rating and a play time for each
  platform, and a yearly goal.
- **Loans.** Lent and borrowed games get a task in Home Keeper on the due date.
- **Wishlist.** The games to buy go to a to-do list of the person.
- **Import.** A CSV file moves the collection in and out.
- **Card and entities.** Every user gets a dashboard card, sensors and a backlog list.

## Next steps

- Read the [overview](/docs/guide/overview), then [Installation](/docs/guide/installation).
- To use the library from an automation or another integration, read the
  [Developer Guide](/developer/integrating).
