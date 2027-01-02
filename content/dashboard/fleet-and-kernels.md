---
title: "Fleet and kernel pages"
description: "Read the Fleet page and the page of one kernel: the health banner, the tiles, the tables and the marks."
weight: 8
type: docs
---

> **NOTE:** This page describes the dashboard release that has the new look.

The Fleet page is the first page after you sign in. It shows the state of all kernels on one page. Each kernel also has a page of its own. This page tells what each part of the two pages shows and which rules it uses.

## The Fleet page

![The Fleet page with a red health banner, five tiles, a table of four kernels, the Needs attention list and the Recent changes list.](/images/dashboard/fleet-attention.jpg)

*The Fleet page when one kernel is down, one alert fires and one kernel runs another config.*

The kernels send their numbers once a second. The banner, the tiles, the table and the **Needs attention** list change at the same rate. You do not need to reload the page.

### The status of a kernel

The table and the lists use these status words.

| Status | Meaning |
| --- | --- |
| `up` | The kernel has a connection, sends numbers and is ready. |
| `stale` | The kernel has a connection, but no numbers came for more than 5 seconds. |
| `down` | The dashboard has no connection to the kernel. The table shows the reason, for example the error of the last connection. |
| `draining` | The kernel finishes the calls in progress and takes no new calls. |
| `not ready` | The kernel has a connection, but it is not ready to take calls. |

### The health banner

The banner at the top gives the state of the fleet in one line. It counts the items of the **Needs attention** list and names the first item, which is the most serious one.

| Banner | When |
| --- | --- |
| **All kernels are healthy** (a plain card with a teal icon) | The **Needs attention** list is empty. |
| **1 thing needs attention now**, or **N things need attention now** (brown, or amber in the dark theme) | At least one item is a kernel that is down, a kernel that is not ready, or an alert that fires. |
| The same text (light amber, or brown in the dark theme) | All items are kernels that are stale, that drain, or that differ. |
| **No kernels are set up** | The dashboard has no kernels. The banner links to [Connect kernels](/dashboard/kernels/). |

The banner has a link that goes to the cause. For a kernel, the link opens the page of the kernel. For an alert, the link opens the Alerts page. For a kernel that differs, the link goes to the table.

### The rules for each cause

The dashboard puts the causes in this order. Inside each kind, the kernels are in the order of their names.

1. A kernel is **down**.
2. Alerts **fire** on a kernel that is `up`. The dashboard counts only kernels that are `up`, because the numbers of the other kernels are old.
3. A kernel is **stale**.
4. A kernel is **not ready**.
5. A kernel **drains**.
6. A kernel **differs**: it runs another version or another config hash than most kernels.

### The rule for "differs"

The dashboard compares the connected kernels:

- It finds the version that most connected kernels run. It also finds the config hash that most connected kernels have.
- If two values have the same count, the value of the first kernel in name order wins.
- A connected kernel with another version gets the mark **differs** next to its version. A connected kernel with another config hash gets the mark next to its config.

A kernel that is down does not count, and it gets no mark. Under the table, a line tells the version and the config that most kernels run.

### The five tiles

| Tile | What it shows |
| --- | --- |
| Kernels up | The kernels with the status `up`, out of all kernels. The tile says **needs attention** when a kernel is not up. |
| Calls a second | The calls a second of all kernels that are `up`, with a line of the last 2 minutes. |
| Server errors a second | The calls with status 500 or more, a second, of all kernels that are `up`, with a line of the last 2 minutes. |
| Alerts firing | The alerts that fire on the kernels that are `up`. The tile links to the Alerts page. |
| Kernels that differ | The number of kernels with the mark **differs**. The tile also tells the version that most kernels run. |

### The table of kernels

The table has one row for each kernel.

| Column | What it shows |
| --- | --- |
| Kernel | The name of the kernel, with a link to its page, and the instance id. |
| Status | The status word. If the kernel is not up, a line under it gives the reason. |
| Version | The kernel version, and the mark **differs** when it applies. |
| Config | The first characters of the config hash, and the mark **differs** when it applies. |
| Calls/s, 5xx/s | The calls a second and the server errors a second. |
| In flight | The requests in progress now. |
| Features on | The features that are on, out of all features of the kernel. |
| Alerts | The alerts that fire on the kernel. |
| Last 2 minutes | A small line of the calls a second. |
| Up for | The time since the kernel started. A kernel that is down shows a dash. |

### Needs attention

The list has one line for each cause, in the order of the rules above. Each line has a word for its kind (`down`, `alerts`, `stale`, `not ready`, `draining` or `differs`), one sentence and a link to the page that helps. If nothing needs attention, the list says so.

### Recent changes

This list shows the 8 newest entries of the audit log of the dashboard. It shows who made the change, the action and the target. The list reads the database, so the live stream does not draw it. The page asks for the list again every 10 seconds. The link **All changes** opens the Audit page.

### The metrics strip

![The Fleet page with a green health banner, the table of two kernels and the metrics strip at the bottom.](/images/dashboard/fleet-healthy.jpg)

*The Fleet page when all kernels are healthy. The metrics strip is the last card.*

The card **Metrics, last hour** shows the last hour of the whole fleet. It uses the minutes that the dashboard stores for each operation. See [History and metrics](/dashboard/history-and-metrics/).

| Part | What it shows |
| --- | --- |
| Calls | All calls of the last hour, and the calls a second over the time that the stored minutes cover. |
| Error rate (5xx) | The share of calls with status 500 or more. The mark **high** follows the rule of the Metrics page. |
| p95 | An estimate of the 95th percentile of the call time. |
| Slowest bucket reached | The slowest latency bucket that has calls. |
| Calls a second, each minute | A small line. A minute with no stored row is a gap, not a zero. |
| Slowest operation | The operation with the highest p95, of the operations with 20 calls or more. |
| Most server errors | The operation with the most calls with status 500 or more. |

The card loads after the page, then again every 60 seconds. The server keeps the answer for 30 seconds for all people who look at the page. Each name of an operation links to the Metrics page for that operation. The link **Open metrics** opens the Metrics page for all kernels and the last hour.

## The page of one kernel

![The top of the kernel page: the name eu-2 with the status up, the version, the config with the mark differs, and the links to the data pages.](/images/dashboard/kernel-page.jpg)

*The page of a kernel that runs another config than most kernels.*

To open the page of a kernel, select its name in the table of the Fleet page. The header, the tiles, the features and the lists of failed calls and audit events change once a second. The history card does not. Reload the page to see new points in it.

### The header

The header shows these items:

- The name and the status word of the kernel.
- A banner with the reason when the kernel is not up.
- The version and the config hash, with the mark **differs** when it applies. A line then tells what most kernels run.
- The address of the kernel, its instance id, its host name and the time it started, in UTC.
- Links to the data pages for this kernel: **Features**, **Calls**, **Events**, **Storage**, **Security** and **Limits**.

### The tiles

| Tile | What it shows |
| --- | --- |
| Calls a second | The calls a second, with a line of the last 2 minutes. |
| Server errors a second | The calls with status 500 or more, a second, with a line of the last 2 minutes. |
| In flight | The requests in progress now. |
| Alerts firing | The alerts that fire, with a link to the Alerts page. |
| Features on | The features that are on, out of all features. The tile says how many are off. |
| Up for | The time since the last start. |

If the kernel is down, the tiles show the last values that came, and say that the kernel is down.

### The history card

The history card is the same card as on the History page, for this kernel only. It has the range chips and the feature list, but no kernel list. See [History and metrics](/dashboard/history-and-metrics/).

### Features

The table has one row for each feature of the kernel.

| Column | What it shows |
| --- | --- |
| Feature | The name of the feature. |
| State | `on` or `off`. |
| Circuit | The state of the circuit breaker, or a dash when the kernel has no circuit breakers. |
| Calls/s, 4xx/s, 5xx/s | The calls, the client errors and the server errors, a second. |
| Total calls | The calls since the kernel started. |
| History | A link to the History page for this kernel and this feature, for the last hour. |

### Latest failed calls

This list shows the 15 newest failed calls of the kernel. A failed call has status 500 or more. The list holds only the calls that came while the dashboard had a connection to the kernel. The link **All failures** opens the Failures page for this kernel.

### Latest audit events

This list shows the 15 newest audit events of the kernel: the time, who, the action, the feature and the result. If the dashboard made the change for a person, the line shows the person after the word "for".
