---
title: "Admin API"
weight: 7
type: docs
---

The admin API controls a running kernel. It is on the admin address (`KERNEL_ADMIN_ADDR`) or, if you set none, on the main address. [Security](/security/) tells how to protect it.

Each call has a header `Authorization: Bearer <token>`. A token has **scopes**. A scope is a permission. The token `*` has all scopes. Give each person or tool its own token, with the scopes that it needs, and an expiry date (`KERNEL_ADMIN_TOKENS_FILE`). A call that changes something goes in the audit log, with the name of the token.

A tool that acts for many people, such as the [dashboard](/dashboard/), can say who the person is. Give its token the scope `actor:assert`, and it sends the header `X-Admin-Actor: <name>` (1 to 128 printable characters). The audit log then has the name of the person as `on_behalf_of` next to the name of the token. A token without this scope cannot name a person: the header is ignored.

| Route | Scope | What it does |
| --- | --- | --- |
| `GET /admin/whoami` | any token | The name and scopes of the token that you use |
| `GET /admin/info` | `read` | The version, the config hash, the layers of the config, the Go version |
| `GET /admin/features` | `read` | The features and whether each is on |
| `PUT /admin/features/{name}` | `flags:write` or `flags:write:<name>` | Switch a feature on or off, or set a percentage rollout |
| `PUT /admin/features/{name}/tenants/{tenant}` | `flags:write` | Switch a feature for one tenant |
| `PUT /admin/operations/{feature}/{op}` | `flags:write` or `flags:write:<feature>` | Switch one operation off or on. While it is off, a call gets 503 `operation_off`. The catalog shows the state in the field `enabled` |
| `GET /admin/catalog` | `read` | Every feature and operation: access level, scopes, guards, fields, key spaces, and the config of a feature in the embedded kernel (secrets as `***`) |
| `GET /admin/policy` | `read` | The policy file that is in force |
| `POST /admin/policy/reload` | `policy:write` | Read the policy file again |
| `GET /admin/processes` | `read` | The features processes that are connected |
| `GET /admin/runners` | `runners:read` | The state of every runner (chapter 17) |
| `GET /admin/workflows` | `workflows:read` | The workflows of all engines: the kernel's own and those of features processes |
| `GET /admin/workflows/{id}` | `workflows:read` | One workflow: status, result, error |
| `POST /admin/workflows/{id}/signal/{name}` | `workflows:write` | Send a signal to a workflow |
| `POST /admin/workflows/{id}/terminate` | `workflows:write` | End a workflow |
| `GET /admin/audit` | `read` | The newest lines of the audit log |
| `GET /admin/events` | `read` | The events and the state of the outbox |
| `POST /admin/events/replay` | `events:write` | Send events again |
| `GET /admin/storage` | `read` | The storage of each feature |
| `GET /admin/security` | `read` | The security settings that are in force |
| `GET /admin/tokens` | `tokens:read` | The admin tokens (never the secrets) |
| `POST /admin/tokens/{name}/revoke` | `tokens:write` | End an admin token |
| `GET /admin/keys` | `keys:read` | The API keys of users (hashes only) |
| `POST /admin/keys/{name}/revoke` | `keys:write` | End an API key |
| `GET /admin/limits` | `read` | The rate limits in force |
| `PUT /admin/limits` | `limits:write` | Change the rate limits while the kernel runs |
| `GET /admin/log-level` | `read` | The log level |
| `PUT /admin/log-level` | `log:write` | Change the log level while the kernel runs |
| `GET /admin/logs` | `log:read` | The newest log lines, newest first (kernel 1.8.0 and later). In development they come from a buffer in memory. In production they come from the end of the log file. The field `source` tells which. Filters: `level`, `q`, `limit` (default 200, maximum 500), `after`. See [Logs](/operate/logging/#read-the-log-with-the-admin-api) |
| `GET /admin/timeseries` | `metrics` | The numbers of the last 15 minutes, 1 hour, 6 hours or 24 hours (`?range=1h`, and `&feature=orders`). The kernel keeps them in memory |
| `GET /admin/calls` | `read` | Calls from one feature to an operation of another feature, with counts, errors and mean time |
| `GET /admin/failures` | `read` | The last 200 calls that ended with status 500 or more: time, status, error code, time taken, caller. No body and no error text (`?feature=&op=&limit=`) |
| `GET /admin/alerts` | `read` | The alert rules and the state of each |
| `GET /admin/metrics` | `metrics` | The metrics as JSON |
| `GET /metrics` | `metrics` | The metrics for Prometheus (the path can change: `metrics.path`) |
| `GET /admin/stream` | `read` | A server-sent events stream for the [dashboard](/dashboard/). It sends `hello` once. It sends a `snapshot` of the totals of each feature every second. It sends an `audit` event for each audit event, and a `failure` event for each call with status 500 or more |

Other routes of the kernel:

| Route | Who | What it does |
| --- | --- | --- |
| `POST /v1/{feature}/{op}` | Callers | An operation of a feature |
| `GET /healthz` | Anybody | The process is alive (also on the admin address) |
| `GET /readyz` | Anybody | The kernel is ready: storage, cache, broker, runners and workflows are fine |

`kernelctl` has a command for some of these routes: `kernelctl features`, `op`, `ops`, `workflows`, `runners list`, `policy` and `version`. It reads `KERNEL_URL` and `KERNEL_ADMIN_TOKEN` from the environment.

`KERNEL_ADMIN_TOKEN` is the token that `kernelctl` sends. Set it to one token from the [tokens file](#admin-tokens-file). The kernel itself does not read this variable. Run `kernelctl` with no arguments to see them all. For the other routes, use `curl` or the dashboard.

## Admin tokens file

The kernel reads its admin tokens from a JSON file. The file has one entry for each person or tool. Each token has scopes and can have an expiry date.

The kernel does not read `KERNEL_ADMIN_TOKEN`. It refuses to start when you set it. Without `KERNEL_ADMIN_TOKENS_FILE`, the admin API refuses every call.

### Set the file

1. Make the file `admin-tokens.json`. Use the example below. Make each token with `openssl rand -hex 32`.
2. Let only the user of the kernel read the file:

   ```sh
   chmod 600 admin-tokens.json
   ```

3. Set `KERNEL_ADMIN_TOKENS_FILE` to the path of the file. Set it in the environment or in `kernel.env`:

   ```sh
   export KERNEL_ADMIN_TOKENS_FILE=/etc/kernel/admin-tokens.json
   ```

4. Start the kernel. The kernel reads the file at start. To add, change or remove a token, edit the file and restart the kernel.
5. Check a token:

   ```sh
   curl -H "Authorization: Bearer $TOKEN" localhost:8080/admin/whoami
   # {"name":"ops-read","scopes":["read","metrics"]}
   ```

In Docker, mount the file read-only and set the variable to the path in the container. See [Run in Docker](/getting-started/#run-in-docker).

> **WARNING:** The file contains the tokens. Do not commit it. Add it to `.gitignore`.

### The example file

The file is a JSON list. This example is `deploy/admin-tokens.example.json` in the kernel repository. Copy it and replace each token:

```json
[
  {
    "name": "ops-read",
    "token": "REPLACE-WITH-A-RANDOM-VALUE-OF-32-OR-MORE-CHARACTERS",
    "scopes": ["read", "metrics"],
    "expires": "2027-03-01"
  },
  {
    "name": "release-flags",
    "token": "REPLACE-WITH-ANOTHER-RANDOM-VALUE-OF-32-OR-MORE-CHARACTERS",
    "scopes": ["read", "flags:write"],
    "expires": "2027-03-01"
  }
]
```

| Field | Meaning |
| --- | --- |
| `name` | The name of the token. It must be unique. The audit log shows the name and never the token. |
| `token` | The secret. It must have 16 characters or more. |
| `scopes` | The scopes of the token. The list must have at least one scope. `*` is all scopes. |
| `expires` | Optional. A date (`2027-03-01`, the end of that day in UTC) or a time (`2027-03-01T12:00:00Z`). Without it, the token does not expire. |

The kernel refuses to start when an entry is not correct. The error names the entry. Chapter 10 lists the scopes.

### Use a token with kernelctl

`kernelctl` sends the token in `KERNEL_ADMIN_TOKEN`. Set it to one token from the file:

```sh
export KERNEL_ADMIN_TOKEN=<a token from the file>
kernelctl features
```

`kernelctl dev` makes a temporary file when you set no `KERNEL_ADMIN_TOKENS_FILE`. The file has one token, `change-me-please-0123`, with all scopes. Everyone knows this token. Use it only on your own computer.

## Switch one operation

A feature switch turns off all operations of the feature. To turn off one operation, use the operation switch (kernel 1.5.0 and later):

```sh
kernelctl op off orders.place      # orders.place answers 503 operation_off
kernelctl op on orders.place
kernelctl ops orders               # an off operation shows "(off)"
```

The other operations of the feature stay on. The kernel saves the switch in the flag store, so it stays after a restart. With the memory flag store it is lost at restart. Each instance reads the flag store at start only, so with more than one instance a change reaches the others after they restart.

## Alerts

Set `KERNEL_ALERTS_FILE` to a JSON file with a list of rules. To get alerts by webhook, set `KERNEL_ALERT_WEBHOOK` to an `http` or `https` URL. The kernel sends one `POST` with a JSON body each time a rule starts to fire and each time it resolves. The kernel does not follow redirects. It tries once, for 5 seconds.

```json
[
  {"name": "orders-errors", "metric": "error_rate", "feature": "orders", "above": 5, "for_seconds": 60},
  {"name": "slow", "metric": "p95_seconds", "above": 1},
  {"name": "breaker", "metric": "circuit_open", "above": 0}
]
```

| Metric | The value |
| --- | --- |
| `error_rate` | The percent of calls that ended with status 500 or more. A window with no calls does not count |
| `p95_seconds` | The upper bound of the latency slot that holds the 95th percentile |
| `server_errors` | Calls with status 500 or more, each second |
| `circuit_open` | The number of features with an open circuit (no `feature` field) |

A rule fires when the value stays above `above` for `for_seconds` (default 60, least 10). The kernel checks every 10 seconds. A change goes in the log and in the audit log (`alert.firing`, `alert.resolved`), and the [dashboard](/dashboard/) shows a firing rule on its Alerts page. A bad file stops the kernel at start. Each instance checks its own numbers.
