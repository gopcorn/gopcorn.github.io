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

Two switches are at the bottom of the rail.

| Switch | Choices | Default |
| --- | --- | --- |
| Theme | System, Light, Dark | System. The dashboard follows the setting of your computer. |
| Density | Comfortable, Compact | Comfortable. Compact makes table rows and tiles smaller. |

To change a choice, select its button. The page changes at once. The dashboard keeps your choice in a cookie for one year. The cookie holds no secret. You must select the switch again in each browser that you use.

The switches need JavaScript. Without it, they show the choice but do not change it.

## Text and fonts

The dashboard uses the fonts Atkinson Hyperlegible Next and Atkinson Hyperlegible Mono. Both fonts are free (SIL Open Font License). They make letters such as `I`, `l` and `1`, and `0` and `O`, easy to tell apart. The dashboard has the font files inside it. It does not call a font site.

The smallest text is 13 px. A status never shows only with a color. A word or an icon with a word comes with it.
