---
title: "Search, keys and access"
description: "Find a page with the command palette or the search page. Use the keyboard and a small screen. Read what the dashboard does for accessibility."
weight: 11
type: docs
---

> **NOTE:** This page describes the dashboard release that has the new look.

This page tells how to find a page fast and how to use the keyboard and a small screen. It also tells what the dashboard does for accessibility. For the theme and the row density, see [Pages and look](/dashboard/look/).

## The command palette

![The command palette over the Fleet page, with the search text orders and results in the groups Features, Operations and Actions.](/images/dashboard/palette.jpg)

*The command palette with the search text `orders`.*

The palette finds a page, a kernel, a feature, an operation or an action. To open it, do one of these steps:

- Press **Ctrl+K**. On a Mac, press **Cmd+K**.
- Press **/** when the focus is not in a field.
- Select the search box in the top bar.

Then type a part of a name. The list changes as you type.

### The groups

The palette puts the results in five groups.

| Group | What it holds |
| --- | --- |
| Pages | The pages of the left rail that your role can see, and the Account page. |
| Kernels | Each kernel, with its status. |
| Features | Each feature, with the number of kernels that have it. A result opens the panel of the feature. |
| Operations | The operations of the first connected kernel. A result opens the page of the operation. |
| Actions | For an operator or an admin only: each form of the Actions page, and "Turn ... on or off" for each feature and operation. |

The palette asks the server for the list one time, when you first open it on a page. The server builds the list from what it holds, and it never waits for a kernel. So the group **Operations** can be empty the first time. The next time, the server has the operations.

The palette shows at most 50 results. The best match comes first. The order is the same text, a name that starts with the text, then a word that starts with the text. Then comes a name that contains the text. A name that contains the letters in the same order comes last. Upper and lower case do not count.

### What the palette never does

The palette never sends a change. An action result only opens the form or the panel of the change. You must then send the change there, as on any other page.

### Keys in the palette

| Key | What it does |
| --- | --- |
| **↑**, **↓** | Go to the result above or below. |
| **Ctrl+Home**, **Ctrl+End** | Go to the first or the last result. |
| **Enter** | Open the result. |
| **Esc** | Close the palette. |
| **Tab** | Go to the next control. The focus stays in the palette. |

A click outside the palette also closes it. The link **Open the search page** opens the same search on a page of its own.

## The search page

The search page is at `/search`. It uses the same list and the same rules as the palette, but it needs no script. Without JavaScript, the search box in the top bar opens this page.

Type a text and select **Search**. The page shows at most 50 results. With no text, the page shows all pages that your role can see. The search text can have at most 100 characters.

## Messages after a change

Some changes end on a new page, for example a silence, a user or a password. The new page then shows a short message at the bottom of the screen. The message starts with **Done:** or **Not done:**.

- A **Done** message goes away after 6 seconds. It waits while the pointer is on it or the focus is in it.
- A **Not done** message stays until you close it.
- Press **Esc** or select the close button to close a message.

Without JavaScript, a message stays until you open the next page.

A change of a feature or an operation does not use these messages. The page shows the answer of each kernel instead. See [Features and operations](/dashboard/features-and-operations/).

## The keyboard

You can use all pages with the keyboard:

- The first link on each page is **Skip to the main content**. It shows when it gets the focus. Press **Enter** to go past the left rail.
- A control that has the focus shows a clear ring.
- The heads of the columns that sort are links. Press **Enter** on a head to sort.
- A box that asks you to confirm, for example **Turn off**, opens with **Enter** or **Space**.

## Small screens

The dashboard changes its layout on a narrow screen:

- Below 900 pixels wide, the left rail becomes a bar at the top with the button **Menu**. Select **Menu** to show the sections.
- On a touch screen, each item of the menu is at least 44 pixels tall, or 40 pixels in the compact density.
- A wide table scrolls from side to side inside its card.
- Below 1,200 pixels wide, the panel of a feature moves above the table of features.
- Below 560 pixels wide, the top bar hides the path of the page, and the search box gets more room.

## Accessibility

The dashboard follows these rules on each page:

- **No status shows only with a color.** A word, or an icon with a word, comes with each status. Each line of a chart has a name at its end, and the lines differ by their dash patterns.
- **Contrast.** Text has a contrast of at least 4.5 to 1 with its background, in the light and the dark theme. The edges of fields and the focus ring have at least 3 to 1.
- **Keyboard.** Each control works with the keyboard. See [The keyboard](#the-keyboard).
- **Screen readers.** Each chart has a name that tells its newest value and its highest value. The live pages change each second, so they do not read all changes aloud. They tell only a change of state, for example the health of the fleet or the status of a kernel.
- **System settings.** The dashboard follows the setting for less motion and the forced colors mode of Windows.

For the fonts and the smallest text size, see [Pages and look](/dashboard/look/).
