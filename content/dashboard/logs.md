---
title: "Logs"
weight: 8
type: docs
---

The Logs page shows one list of what happened. The newest entry is first. The list has entries from five sources.

| Source | What it shows | Who sees it |
| --- | --- | --- |
| Failed calls | Calls that ended with status 500 or more | Everyone |
| Kernel audit | The audit events of each kernel | Everyone |
| Dashboard audit | What people did in the dashboard | Everyone |
| Kernel log lines | The log lines of each kernel, with the levels debug, info, warn and error | Operators and admins |
| Feature log lines | The log lines of each features process that you name in `feature_logs` | Operators and admins |

## Kernel log lines

The dashboard reads the newest 200 lines of each kernel from `GET /admin/logs`. A kernel older than v1.8.0 has no such route. The page shows a note for such a kernel. The kernel sends lines from one of two sources:

- A dev kernel keeps its newest log lines in a memory buffer. It sends lines from this buffer.
- A production kernel keeps no buffer. When it writes a log file, it sends the lines at the end of this file. The page then shows the note "the end of its log file" for this kernel.

A log line shows its message first. The attributes follow as `key value` text. The request ID links to all entries with the same request ID.

A log file can have text lines. A text line has no known level. The page shows the word LOG for such a line. The All chip shows these lines. The other chips do not show them. To see only these lines, use the query `severity=LOG`.

The dashboard reads the lines only while a person views the Logs page. It keeps the lines in memory for 3 seconds. Many viewers cause at most one read of each kernel in 3 seconds. The dashboard does not write log lines to PostgreSQL.

Log lines hold request details. A viewer does not see them. The page tells the viewer that kernel log lines need the operator role.

### Log lines of features

When your features run in their own process, their log lines do not go to the kernel. The dashboard reads them from the features process. To set this up, see [Logs of a features process](/operate/logging/#show-these-lines-on-the-dashboard).

If a features process does not answer, the page shows the address and the note "no feature log lines from". The other lines stay on the page. After a restart, the features process has only its new lines.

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

There are four ways to filter. You can use them together. Each filter is in the address of the page, so you can send a link to a person.

- **Level chips:** All, Errors, Warn, Info, Debug and Audit.
- **Fields panel:** the list of severities, sources, kernels, features and operations. Each value has the number of its entries. Select a value to add it. Select it again to remove it. You can select more than one value of a field.
- **Form:** the search, the kernel, the feature and the time range.
- **Query:** a text with conditions, as in Google Cloud Logging.

The filters apply to every source. They search only the entries that the dashboard has. For log lines, these are the newest 200 lines of each process.

### Write a query

| Query | What it finds |
| --- | --- |
| `severity>=WARNING` | Warnings and errors |
| `feature="orders"` | Entries of one feature. Upper case and lower case are the same |
| `kernel!=eu-2` | Entries of all other kernels |
| `message:"timeout"` | Entries with this text in the message |
| `attrs.err:*` | Log lines that have the attribute `err` |
| `message=~"^ledger"` | Entries whose message matches the regular expression. Use `!~` for the opposite |
| `status>=500 AND duration_ms>1000` | Failed calls that took more than one second |
| `timestamp>="2027-01-31T15:04:05Z"` | Entries from this time. Use UTC |
| `severity=(ERROR OR WARNING)` | Entries with one of the values |
| `NOT source=log` | Entries that are not log lines. `-source=log` is the same |
| `"ledger down"` | Entries with this text in any part |

Write `AND`, `OR` and `NOT` in capitals. Two conditions with only a space between them are the same as `AND`. `OR` binds before `AND`, as in Google Cloud. Use parentheses to change this.

The fields are:

| Field | Value |
| --- | --- |
| `severity` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `AUDIT`, or `LOG` for a line with no level. `AUDIT` and `LOG` have no order, so use only `=` and `!=` for them |
| `source` | `log`, `call`, `kernel` or `dashboard` |
| `kernel`, `feature`, `op` | The name |
| `message`, `request_id`, `trace_id`, `actor` | The text |
| `status`, `duration_ms` | A number. Only failed calls have them |
| `timestamp` | The time |
| `attrs.NAME` | An attribute of a log line |

If the query has an error, the page shows the error and no entries.

### Look at one entry

Select the arrow at the start of a row. The row opens and shows each field. **Show matching** adds the field to the query. **Hide matching** removes the entries that have the same value.

### Stop the live stream

The list changes while new entries come. Select **Pause** to keep the list as it is. Select **Stream logs** to start again.
