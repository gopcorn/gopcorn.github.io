---
title: "History and metrics"
description: "Read the History page and the Metrics page: the ranges, what a point is, the percentiles, the comparisons and the CSV export."
weight: 9
type: docs
---

> **NOTE:** This page describes the dashboard release that has the new look.

The dashboard has two pages for numbers over time:

- The **History** page shows the calls, the errors and the requests in flight of each feature. The kernels send these numbers once a second.
- The **Metrics** page shows the latency, the calls and the errors of each operation. The dashboard reads these numbers from the metrics of each kernel once a minute.

All times on the two pages are in UTC.

## The History page

![The History page for all kernels and the last hour, with four charts and a list of two admin changes.](/images/dashboard/history.jpg)

*The History page for all kernels. Two marks under the charts show two admin changes.*

### Ranges

Select a range chip at the top of the card. The default range is 1 hour.

| Range | Where the points come from | What one point is |
| --- | --- | --- |
| Live | The memory of the dashboard: the last 2 minutes. | One second. |
| 15 min | The stored samples of one second. | The mean of 3 seconds. |
| 1 hour | The stored samples of one second. | The mean of 9 seconds. |
| 6 hours | The stored means of one minute. | The mean of one minute. |
| 24 hours | The stored means of one minute. | The mean of 4 minutes. |

A chart draws at most 400 points. So the dashboard puts the samples in equal steps and draws the mean of each step. The line under the card tells what one point is, for example "Each point is the mean of 9 seconds."

The Live range does not update by itself. Reload the page to see new points. The memory of the dashboard has no history for each feature. So the Live range for one feature reads the stored samples of the last 2 minutes.

### Kernel and feature

Use the lists **Kernel** and **Feature** to choose what the charts add up, then select **Show**. The default is all kernels and all features. The page of one kernel shows the same card for that kernel only.

### The four charts

| Chart | What it shows |
| --- | --- |
| Calls a second | All calls. |
| Server errors a second (5xx) | The calls with status 500 or more. |
| Client errors a second (4xx) | The calls with status 400 to 499. |
| Requests in flight | The requests in progress. The kernels count them for all features together, so this chart is empty when you choose one feature. |

Above each chart, the page shows the newest value and the highest value of the range. A dot marks the newest point. If the samples have a gap, the line stops at the gap.

### Marks for admin changes

A triangle under the time axis marks each admin change in the range. A change comes from the audit log of the dashboard. When you choose one kernel, the page leaves out the changes that went only to other kernels. Point at a mark to see the time, the person and the action.

These actions get no mark: sign in, sign out, and changes to your own password, passkeys and sessions. The list **Changes in this range** under the charts names each change, newest first. It shows at most 20 changes. If there are more, a link opens the Audit page.

## The Metrics page

![The top of the Metrics page for all kernels and the last hour, with the comparison with 24 hours ago, six tiles and four charts.](/images/dashboard/metrics-compare-yesterday.jpg)

*The Metrics page with the comparison with 24 hours ago. A grey dashed line shows the values of 24 hours ago.*

The Metrics page reads only the minutes that the dashboard stores. It has no live range. The address of the page holds all your choices, so you can send a view to another person.

### Where the numbers come from

Once a minute, at second 55, the dashboard reads the metrics of each connected kernel. It reads the path in `metrics_path` on the admin address of the kernel. The default path is `/metrics`. The token of each kernel needs the scope `metrics`.

The dashboard subtracts the totals of the last read from the totals of this read. It stores the result as one row for each operation and minute. It also stores one row for each kernel and minute, with the alerts that fire and the time since the start. See [Settings and limits](/dashboard/settings/).

> **NOTE:** The first minute after a dashboard start has no data. The first read has nothing to compare with. The first row comes at the end of the first full minute.

### Ranges and kernels

The ranges are 15 min, 1 hour, 6 hours and 24 hours. The default is 1 hour. Up to 6 hours, each point is one minute. For 24 hours, each point adds up 5 minutes.

Use the list **Kernel** to choose one kernel or **All kernels**. If the address names no kernel, the page shows the first kernel. The link from the Fleet page opens **All kernels**.

### The tiles

| Tile | What it shows |
| --- | --- |
| Calls | All calls of the range, and the calls a second. |
| Error rate | The share of calls with status 500 or more. A second line gives the share of calls with status 400 to 499. |
| p50, p95, p99 | Estimates of the percentiles of the call time. |
| Slowest bucket reached | The slowest latency bucket that has calls in the range. |

The rates divide by the time that the stored minutes cover, not by the full range. So a range that starts before the dashboard started does not show a rate that is too low. The tile **Calls** tells this time, for example "36.8 a second over 58 minutes".

### Percentiles are estimates

The kernel does not keep the time of each call. It counts each call in a latency bucket, and the dashboard stores these counts. So the page finds a percentile from the buckets:

- **≈ 37 ms** is an estimate inside a bucket. Point at the value to see the bounds of the bucket.
- **> 10 s** means that the percentile is above the last bucket bound. The page cannot tell the value.

For **All kernels**, the page adds up the buckets of all kernels first, and then finds the percentiles. It never takes the mean of the percentiles of the kernels. The time of a call is the whole call. It includes the refusals of the kernel, some at 0 seconds, and the calls to other features.

The kernel keeps no slowest call for each minute. So the page shows the slowest bucket that has calls, for example "250 ms to 500 ms". A text such as **up to 1 ms** means that all calls are in the first bucket, which starts at 0. A text such as **over 10 s** means that some calls are above the last bucket bound.

### The rule for a high error rate

The page marks an error rate as **high** when both of these are true:

- The calls with status 500 or more are 5 percent of the calls, or more.
- The range has 20 calls or more.

Client errors (status 400 to 499) do not count. A kernel refuses many calls on purpose, for example with 401, 403 or 429.

### The charts and the marks

| Chart | What it shows |
| --- | --- |
| Latency | p50 as a solid line, p95 as a dashed line and p99 as a dotted line. |
| Calls a second | All calls. |
| Errors a second | 5xx as a solid line and 4xx as a dashed line. |
| Alerts firing | The alerts that fire on the kernels. In each step, the chart shows the highest sum of one minute. |

Each line has its name at its newest point, so the color is not the only key. A triangle under the time axis marks a kernel restart. The dashboard finds a restart in two ways:

- The stream of the kernel says hello again with a new start time.
- The time since the start of the kernel goes back.

The list **Kernel restarts in this range** names each restart. It shows at most the 20 newest restarts.

### The operations table

![The operations table of the Metrics page, with eleven operations and the columns for calls, error rate, percentiles, mean and slowest bucket.](/images/dashboard/metrics-operations.jpg)

*The operations table of the Metrics page, sorted by calls.*

The table has one row for each operation with calls in the range.

| Column | What it shows |
| --- | --- |
| Operation | The name `feature.op`. The name `_unmatched` counts the calls to a name that is not a real operation. |
| Calls, Calls/s | The calls of the range, and the calls a second. |
| Error rate | The share of server errors, with a bar and the mark **high**. A second line gives the share of client errors. |
| p50, p95, p99 | Estimates, as in the tiles. |
| Mean | The sum of the call times, divided by the calls. |
| Slowest bucket | The slowest bucket that has calls. **(coarse buckets)** means that the kernels have other bucket bounds. The page then adds them up on the bounds that they share. |

To sort the table, select the head of the column **Operation**, **Calls**, **Error rate**, **p95** or **Mean**. Select it again to turn the order round. The default order is the most calls first.

To filter the table, choose a feature, or type a part of a name in **Search**, and then select **Filter**. Select **Clear the filters** to show all rows again.

To show one operation in the tiles and the charts, select its name. The page then shows **Showing only** and the name. Select **Show all** to go back.

### Top error codes

This card shows the 10 most frequent error codes in the range. Each row has the status, the code, the count, the share of all error responses and the operations that have the code. The kernel counts the code of each response with status 400 or more. It uses the code in the body, or the name of the status. It keeps at most 20 codes for each operation and counts the rest as "other".

Select a code to show only the operations that have it in the table.

### Compare with 24 hours ago

Select **Compare with 24 hours ago**. The page reads the same range 24 hours earlier, for the same kernel and operation. It moves those points by 24 hours, so both lines are at the same time of day.

- Three charts show a thin grey dashed line with the label "yesterday". The line shows p95, the calls or the server errors of 24 hours ago.
- The alerts chart has no comparison.
- Each tile tells the change in words, with an arrow. A change of less than 5 percent is "about the same". For the error rate, a change must also be 0.1 percentage point or more.
- If there are no data 24 hours ago, the tiles say so. If the data of 24 hours ago cover only a part of the range, a line tells how much.

### Compare kernels

![The Metrics page with the comparison of two kernels: three charts with one line for each kernel, and a table that marks us-1 as slower than the others.](/images/dashboard/metrics-compare-kernels.jpg)

*The Metrics page for one operation, with the comparison of the kernels.*

Select **Compare kernels**. This choice works only with **All kernels**. The card **Kernels side by side** then shows three charts: p95 latency, calls a second and error rate (5xx). Each chart has one line for each kernel. The charts show the 8 busiest kernels. The table under the charts shows all kernels.

The lines differ by their dash pattern and by the shape of the newest point. Each line has the name of its kernel at its end.

The table gives the calls, the error rate, p50, p95 and p99 of each kernel. The percentiles of a kernel come from the buckets of that kernel only.

The column **Compared with the others** shows the mark **slower than the others** when both of these are true:

- The kernel has 100 calls or more in the range.
- Its p95 is at least 1.5 times the median p95 of the other kernels that have 100 calls or more.

A p95 above the last bucket bound counts as that bound. If only one kernel has 100 calls or more, no kernel gets the mark. A kernel with fewer than 100 calls shows "too few calls to compare".

### Download CSV

Select **Download CSV** to get the numbers of the page as a file. The export uses the same range, kernel, operation and table filters as the page. It does not use the sort or the comparison. The file name has the kernel, the range and the date, for example `metrics-all-1h-2026-12-20.csv`.

The file has one row for each step. If you show one operation, or use no table filter, the file has one series. If you use a table filter and show no operation, the file has one series for each operation that the filter keeps.

| Column | Meaning |
| --- | --- |
| `time_utc` | The start of the step, in UTC. |
| `step_seconds` | The length of the step: 60 or 300. |
| `kernel` | The kernel name, or `all` for all kernels. |
| `operation` | The name `feature.op`, or `all` for all operations. |
| `calls`, `errors_4xx`, `errors_5xx` | The counts of the step. |
| `error_rate` | The server errors divided by the calls, from 0 to 1. |
| `p50_ms`, `p95_ms`, `p99_ms` | The percentiles in milliseconds. They are empty when the step has no calls or the kernel sends no buckets. |
| `percentile_kind` | `estimate`, or `over_range` when a percentile is above the last bucket bound. Then that percentile and the higher ones show the last bound. |
| `mean_ms` | The mean call time in milliseconds. |

An export has at most 100,000 rows. A larger export gets the status 413. Choose a shorter range, one kernel or one operation. A cell that starts with `=`, `+`, `-` or `@` gets an apostrophe in front, so a spreadsheet does not read it as a formula.

### Retention

The dashboard keeps the rows of each minute for the days in `DASHBOARD_HISTORY_DAYS`. The default is 30 days, and the value can be from 1 to 365. When `DASHBOARD_HISTORY=off`, the dashboard does not read the metrics of the kernels. The page then shows only the minutes that the dashboard stored before. See [Settings and limits](/dashboard/settings/).
