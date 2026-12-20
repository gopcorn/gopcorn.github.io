---
title: "Settings and limits"
weight: 6
type: docs
---

All settings are environment variables. `NAME_FILE` reads the value of `NAME` from a file, which is the
way to use Docker and Kubernetes secrets.

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL` | PostgreSQL. **Required.** |
| `DASHBOARD_SECRET_KEY` (`_FILE`) | 32 bytes as 64 hex characters or base64. **Required.** Encrypts the kernel tokens |
| `DASHBOARD_ORIGIN` | The address people open. **Required** unless `DASHBOARD_DEV=true` |
| `DASHBOARD_RP_ID` | The host name for passkeys. Default: the host of the origin. Not an IP address |
| `DASHBOARD_ADDR` | Where to listen. Default `:8090` |
| `DASHBOARD_TLS_CERT`, `DASHBOARD_TLS_KEY` | Serve HTTPS |
| `DASHBOARD_TRUSTED_PROXIES` | Addresses or networks of your proxy. Only then is `X-Forwarded-For` read |
| `DASHBOARD_KERNELS_FILE`, `DASHBOARD_KERNELS` | The kernels. See [Connect kernels](/dashboard/kernels/) |
| `DASHBOARD_KERNEL_CA`, `DASHBOARD_CLIENT_CERT`, `DASHBOARD_CLIENT_KEY` | Defaults for every kernel |
| `DASHBOARD_ADMIN_USER`, `DASHBOARD_ADMIN_PASSWORD` (`_FILE`) | The first admin |
| `DASHBOARD_SESSION_IDLE`, `DASHBOARD_SESSION_MAX` | Default `30m` and `12h` |
| `DASHBOARD_PASSWORD_BLOCKLIST` | A file of passwords to refuse, one on a line |
| `DASHBOARD_HISTORY`, `DASHBOARD_HISTORY_DAYS` | `off` to keep no history. Days of 1 minute detail, default 30 |
| `DASHBOARD_DEV` | `true`: plain HTTP and cookies without `Secure`. A trial only |

## Live updates

The fleet, kernel, features, failed calls and kernel audit pages are live. Each kernel sends its totals every
second. The dashboard turns them into rates and sends the new HTML to the browser. The pages of the
admin data (events, storage, tokens and so on) and the alerts refresh every 5 seconds. The kernel
does not push this data.

If a kernel stops sending for more than 5 seconds, the page shows it as `stale`. The page shows `down` when the connection is gone. The dashboard reconnects with a pause that grows to 30 seconds.

A browser stream ends with the session. When a kernel shuts down it sends a last snapshot with
`draining` and closes the stream.

## History

The dashboard writes the rates of each feature of each kernel once a second. It keeps one hour of them, and
rolls them up into one-minute means that it keeps for 30 days. It stores calls, 4xx and 5xx a second and requests in
flight. It does not store latencies, request bodies or error text. For long, detailed history, use
Prometheus (see [Metrics](/operate/metrics/)). If the database is slow, the dashboard drops samples before it
slows down the pages.

## Limits to know

- **One dashboard instance** is the supported setup.
- A kernel keeps 200 failed calls and 1,000 audit events in memory. The dashboard shows what arrived while
  it was connected.
- A **silence** hides an alert warning in the dashboard only. The kernel still fires the alert and calls its webhook.
- A change that goes to several kernels is not a transaction. Some can succeed and some fail. The dashboard shows the answer of
  each kernel. A kernel that failed did not change.
- The dashboard's token is as strong as the scopes that you gave it. Give it only what people need to do.
