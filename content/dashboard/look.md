---
title: "Pages and look"
weight: 7
type: docs
---

This page shows how the dashboard is laid out. It also shows how to change the theme and the row density.

## The left rail

The rail is on the left of every page. It has four groups. Each item has an icon and a name.

| Group | Items |
| --- | --- |
| Monitor | Fleet, Features, Failures, Alerts, History, Metrics |
| Run | Version and config, Operations, Calls, Events, Storage, Workflows, Runners, Processes, Catalog |
| Control | Actions, Policy, Limits, Log level, Tokens, API keys, Security |
| Record | Audit, Kernel audit, Live kernel audit, Users |

The item of the current page is a filled bar: brown in the Butter theme, amber in the Dark roast theme.

Your role decides what you see:

- A viewer sees the pages, but does not see **Actions**. A viewer cannot change anything.
- An operator and an admin see **Actions**.
- Only an admin sees **Users**.

On a narrow screen, the rail becomes a menu at the top of the page.

## Live numbers in the rail

The rail shows the state of the fleet. The numbers update every 2 seconds. You do not need to reload the page.

| Item | What it shows |
| --- | --- |
| Fleet line | The number of kernels, and either "all up" or how many are down. The dot changes its color when a kernel is down, and the text says the same. |
| Features badge | The number of features that are off, on all kernels that send data. |
| Alerts badge | The number of alerts that fire on all kernels. It includes silenced alerts. |
| Live marker (top bar) | **Live** when kernels send data. **Stale** or **Offline** when they do not. |

A badge with the number 0 is hidden. A kernel counts as down when its status is not `up`. So a kernel that drains or is not ready counts as down.

## Theme and density

Settings has a page named **Appearance**. The user menu at the bottom of the rail has a link to it.

| Setting | Choices | Default |
| --- | --- | --- |
| Theme | Butter, Dark roast | Butter |
| Density | Comfortable, Compact | Comfortable. Compact makes table rows and tiles smaller. |

| Theme | Look |
| --- | --- |
| Butter | The light theme. The rail is amber and the cards are cream. Links and buttons are teal. |
| Dark roast | The dark theme. The ground is dark brown. Links and buttons are amber. |

The two themes use only the colors of the gopcorn logo. They need dashboard v1.4.0 or later.

There is no red and no green. A problem shows as a filled label with a word, for example **down** or **ERROR**. The label is brown in Butter and amber in Dark roast. A kernel that is up has a teal label.

To change the theme:

1. Select **Settings**, then **Appearance**.
2. Select a theme card.

The page changes at once. The card that is in use shows the word **Selected**.

To change the density, use the two buttons in the user menu.

The dashboard keeps your choice in a cookie in your browser. The cookie stays for one year. The cookie holds no secret. The choice does not move to other browsers. Select the theme again in each browser that you use.

Earlier versions had other themes. The dashboard changes a saved dark theme (Night, Graphite or Dark) to Dark roast. It changes all other saved themes to Butter. No action is necessary.

The buttons need JavaScript. Without it, the page shows the choice but does not change it.

## Motion

Buttons, switches, menus and notices move a little when you use them. The movements are short. A theme change fades from the old theme to the new theme.

When you send a form, a small ring turns in its button. A second click does nothing until the page loads.

In live data, a value that changes shows a light tint for a short time. A status word that changes does the same.

If your computer is set to reduce motion, the dashboard does not move. Each state changes at once.

## Text and fonts

The two themes have the same fonts.

| Use | Font |
| --- | --- |
| Titles and numbers | Wix Madefor Display |
| Text | Radio Canada Big |
| Code, times and ids | Spline Sans Mono |

All fonts are free (SIL Open Font License). The dashboard has the font files inside it. It does not call a font site.

The smallest text is 12 px. A status never shows only with a color. A word or an icon with a word comes with it.
