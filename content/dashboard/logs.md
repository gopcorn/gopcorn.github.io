---
title: "Logs"
weight: 8
type: docs
---

The Logs page shows one list of what happened. The newest entry is first. The list has entries from four sources.

| Source | What it shows | Who sees it |
| --- | --- | --- |
| Failed calls | Calls that ended with status 500 or more | Everyone |
| Kernel audit | The audit events of each kernel | Everyone |
| Dashboard audit | What people did in the dashboard | Everyone |
| Kernel log lines | The log lines of each kernel, with the levels debug, info, warn and error | Operators and admins |

## Kernel log lines

The dashboard reads the newest 200 lines of each kernel from `GET /admin/logs`. A kernel older than v1.8.0 has no such route. The page shows a note for such a kernel. The kernel sends lines from one of two sources:

- A dev kernel keeps its newest log lines in a memory buffer. It sends lines from this buffer.
- A production kernel keeps no buffer. When it writes a log file, it sends the lines at the end of this file. The page then shows the note "the end of its log file" for this kernel.

A log line shows its message first. The attributes follow as `key value` text. The request ID links to all entries with the same request ID.

A log file can have text lines. A text line has no known level. The page shows the word LOG for such a line. Only the All chip shows these lines. The Errors, Warn and Info chips do not show them.

The dashboard reads the lines only while a person views the Logs page. It keeps the lines in memory for 3 seconds. Many viewers cause at most one read of each kernel in 3 seconds. The dashboard does not write log lines to PostgreSQL.

Log lines hold request details. A viewer does not see them. The page tells the viewer that kernel log lines need the operator role.

### What the kernel needs

- The kernel must have the route `GET /admin/logs`. Use a kernel version that has this route.
- A dev kernel serves its buffer. Dev mode means that `KERNEL_ENV` is empty or is `development`.
- A production kernel serves its log file only when it writes one. Set `KERNEL_LOG_OUTPUT=both` and `KERNEL_LOG_FILE` on the kernel.
- The token of the dashboard must have the scope `log:read`. The scope is optional. Without it, the Logs page works, but it shows no kernel log lines.

The page tells you the state of each kernel:

| Note on the page | Meaning |
| --- | --- |
| Log lines shown from the kernel | The kernel sent its lines |
| The kernel: the end of its log file | The lines come from the log file of the kernel, not from a buffer |
| The kernel: the message of the kernel | The kernel answered 404. The page shows the message of the kernel. The message tells you why the kernel serves no lines |
| The kernel serves no log lines (it runs in production or an older version) | The kernel answered 404 without a message |
| The token of the kernel needs the scope `log:read` | The kernel answered 403 |
| The dashboard could not read the log lines of the kernel | The kernel did not answer in 2 seconds, or it sent an error |

## Filters

The level chips are All, Errors, Warn, Info and Audit. Each chip sets `?level=` in the address: `error`, `warn`, `info` or `audit`. Use `?source=log` to show only kernel log lines.

The search, the kernel filter and the time range apply to every source, also to kernel log lines. The search finds text in the message, the attributes and the request ID.
