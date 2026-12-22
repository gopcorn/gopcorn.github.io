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

The current page has a blue mark on its item.

Your role decides what you see:

- A viewer sees the pages, but does not see **Actions**. A viewer cannot change anything.
- An operator and an admin see **Actions**.
- Only an admin sees **Users**.

On a narrow screen, the rail becomes a menu at the top of the page.

## Live numbers in the rail

The rail shows the state of the fleet. The numbers update every 2 seconds. You do not need to reload the page.

| Item | What it shows |
| --- | --- |
| Fleet line | The number of kernels, and either "all up" or how many are down. The dot is green, amber or red, and the text says the same. |
| Features badge | The number of features that are off, on all kernels that send data. |
| Alerts badge | The number of alerts that fire on all kernels. It includes silenced alerts. |
| Live marker (top bar) | **Live** when kernels send data. **Stale** or **Offline** when they do not. |

A badge with the number 0 is hidden. A kernel counts as down when its status is not `up`. So a kernel that drains or is not ready counts as down.

## Theme and density

Settings has a page named **Appearance**. The user menu at the bottom of the rail has a link to it.

| Setting | Choices | Default |
| --- | --- | --- |
| Theme | Neumorphic, Graphite, Ink | Neumorphic |
| Density | Comfortable, Compact | Comfortable. Compact makes table rows and tiles smaller. |

| Theme | Look |
| --- | --- |
| Neumorphic | Soft, raised surfaces on a cool grey ground. Fields keep a clear border. |
| Graphite | A dark theme. Flat surfaces and a soft blue accent. |
| Ink | White ground, black text and thin borders. Links have an underline. |

To change the theme:

1. Select **Settings**, then **Appearance**.
2. Select a theme card.

The page changes at once. The card that is in use shows the word **Selected**.

To change the density, use the two buttons in the user menu.

The dashboard keeps your choice in a cookie in your browser. The cookie stays for one year. The cookie holds no secret. The choice does not move to other browsers. Select the theme again in each browser that you use.

Earlier versions had the themes System, Light and Dark. The dashboard changes a saved Dark choice to Graphite. It changes a saved Light choice to Ink. No action is necessary.

The buttons need JavaScript. Without it, the page shows the choice but does not change it.

## Motion

Buttons, switches, menus and notices move a little when you use them. The movements are short. A theme change fades from the old theme to the new theme.

When you send a form, a small ring turns in its button. A second click does nothing until the page loads.

In live data, a value that changes shows a light tint for a short time. A status word that changes does the same.

If your computer is set to reduce motion, the dashboard does not move. Each state changes at once.

## Text and fonts

Each theme has its own fonts.

| Theme | Text font | Code font |
| --- | --- | --- |
| Neumorphic | Nunito Sans | DM Mono |
| Graphite | IBM Plex Sans | IBM Plex Mono |
| Ink | Inter | JetBrains Mono |

All fonts are free (SIL Open Font License). The dashboard has the font files inside it. It does not call a font site.

The smallest text is 13 px. A status never shows only with a color. A word or an icon with a word comes with it.
