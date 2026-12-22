---
title: "Hardening"
weight: 6
type: docs
---

This runbook turns on the protections that are off by default. Start from
`deploy/production.env.example` and `deploy/admin-tokens.example.json`.

Set `KERNEL_ENV=production` when the settings below are in place. The kernel then refuses to start if any of these items is missing:

- TLS.
- A separate admin address.
- No `KERNEL_ADMIN_TOKEN`.
- A secret on the socket, when you use a socket.
- No `KERNEL_MARIADB_SQL=shared`.
- A storage: `DATABASE_URL`, `MARIADB_DSN`, `SQLITE_DIR` or `MONGODB_URI`. To run on memory on purpose, set `KERNEL_STORAGE=memory`.

The kernel lists every problem at once. Without the setting, nothing changes. The kernel refuses any value other than `production` or `development`. So a typo such as `prod` cannot switch the checks off.

Production mode also changes the logs (kernel 1.8.0 and later). The kernel keeps no log lines in memory. `GET /admin/logs` reads the end of the log file. Set `KERNEL_LOG_OUTPUT=both` and `KERNEL_LOG_FILE` to use it. See [Logs](/operate/logging/#read-the-log-with-the-admin-api).

We checked every setting here against a scratch kernel with a test CA. See
"How it was verified" at the end.

## What to set, and why

| # | Setting | Why |
| --- | --- | --- |
| 1 | `KERNEL_ADMIN_ADDR` on a private interface | Without it the admin API and `/metrics` share the public listener. With it, the public port answers 404 for admin routes. |
| 2 | `KERNEL_TLS_CERT`, `KERNEL_TLS_KEY`, `KERNEL_TLS_CLIENT_CA` | Without TLS, tokens cross the network in clear text. A client CA makes the admin port refuse any connection without a certificate that the CA signed. The client CA needs `KERNEL_ADMIN_ADDR`. |
| 3 | `KERNEL_ADMIN_TOKENS_FILE`, and no `KERNEL_ADMIN_TOKEN` | `KERNEL_ADMIN_TOKEN` is one token with every scope and no expiry. It is deprecated. The kernel logs a warning when you set it. It refuses a value shorter than 16 characters, as it does for the tokens in the file. The file holds one token for each person or tool, with scopes and an expiry. |
| 4 | `KERNEL_SOCKET_TOKEN_FILE`, `KERNEL_SOCKET_UIDS`, and a socket in a 0700 directory | With no secret, any process of an allowed user can say hello, and the kernel refuses a hello for a feature that another process owns. After the kernel has started, there are two exceptions. One is a redeploy, where the new process reports the same features socket as the owner. The other is an owner that the kernel cannot reach. The secret stops a stranger from using them. The kernel makes the socket file with mode 0600 from the start. |
| 5 | `KERNEL_RATE_LIMIT`, `KERNEL_RATE_LIMIT_OPS`, `KERNEL_MAX_IN_FLIGHT`, and `KERNEL_RATE_LIMIT_SCOPE=shared` with several instances | All three are off by default. Shared scope needs `REDIS_URL` or `VALKEY_URL`. Production mode logs a warning when the rate limit is counted for one process only. With a load balancer see [Run more than one instance](/operate/instances/), which also covers `KERNEL_TRUSTED_PROXIES`. |
| 6 | `KERNEL_AUDIT_LOG`, and `KERNEL_MARIADB_SQL` not `shared` | The audit file records every failed admin sign-in and every admin change. `shared` lets features read each other's tables. |

## Formats

- `KERNEL_ADMIN_TOKENS_FILE` is JSON: `[{"name": "...", "token": "...", "scopes": ["read"], "expires": "2027-03-01"}]`. `expires` is a date (end of that day, UTC) or an RFC 3339 time. Scopes are `*`, `read`, `metrics`, `flags:write` and `flags:write:<feature>`, plus others the admin API lists.
- `KERNEL_RATE_LIMIT` is `per_second:burst`, for example `50:100`. `KERNEL_RATE_LIMIT_OPS` is `feature.op=5:10;other.op=1:2`.
- `KERNEL_ADMIN_LOCKOUT` is `off` or `failures:window:block`. The default is `5:5m:15m`, and it is per connection address.
- The socket path must be short: a Unix socket path is limited to about 104 characters on macOS and 108 on Linux.
- Secrets can come from files instead of the environment: `DATABASE_URL_FILE`, `KERNEL_JWT_SECRET_FILE` and so on.

## Limits and abuse (phase 2)

- **Production mode sets limits for you.** With `KERNEL_ENV=production`, an empty `KERNEL_RATE_LIMIT` becomes `100:200`. Each caller can send 100 requests a second to one operation, with a burst of 200. An empty `KERNEL_MAX_IN_FLIGHT` becomes `1000`. The kernel logs each default that it sets.

  The defaults are high on purpose. Lower them to fit your traffic. To have no limit, set a variable to `off`.
- **A failed shared rate backend is counted.** With `KERNEL_RATE_LIMIT_SCOPE=shared`, if Redis cannot be reached the kernel limits with its own counters, so the real limit grows with the number of kernels. Each failed call adds to `kernel_rate_backend_failures_total` in `/metrics`, and the kernel logs the first failure and then one line every 30 seconds. Alert when the counter rises. Set `KERNEL_RATE_LIMIT_ON_FAILURE=closed` to answer 503 (`rate_limit_unavailable`) instead, when a limit must hold across all kernels and you accept that a Redis outage stops the API. The default is `local`.
- **Failed admin sign-ins no longer pile up.** A failed sign-in still waits `250 ms` before the answer. At most 64 can wait at once. The kernel answers the rest with no wait. Every failure still counts toward the block.
- **Behind a proxy**, the kernel sees the proxy's address, so anonymous callers share one rate-limit bucket and one lockout counter. Keep the admin listener off the proxy, and rate limit anonymous callers in the proxy as well.

## Data and isolation (phase 3)

- **MariaDB events.** MariaDB has no durable outbox by default. With the in-memory bus, the kernel loses an event if the process stops between a commit and its delivery. `KERNEL_MARIADB_OUTBOX=on` turns on an outbox in `kernel_system.outbox`. The kernel writes the events in the transaction of the request, and a relay delivers them, like the Postgres outbox.

  The outbox needs MariaDB 10.6 or newer. It uses `FOR UPDATE SKIP LOCKED`. It is off by default, because only the integration tests in CI have tested it so far. They run with `go test -tags integration ./...` in `adapters`, with `TEST_MARIADB_DSN` set. Run them against your MariaDB version before you turn the outbox on.

  In production mode with MariaDB, the kernel refuses to start unless the outbox is on. The other choice is `KERNEL_EVENTS=at-most-once`, which accepts lost events. The kernel keeps sent rows. Delete old rows with a job of your own.
- **Feature database passwords.** By default the kernel makes a random password for the MariaDB user of each feature. It stores the password in plain text in `kernel_system.feature_users`. To derive each password with HMAC-SHA256 instead, set `KERNEL_MARIADB_SECRET` (or `KERNEL_MARIADB_SECRET_FILE`) to 32 characters or more. Then the kernel stores nothing. It deletes the rows of earlier versions as each feature starts.

  Every kernel on the same database must use the same secret. To change it, restart all of the kernels with the new one. Do not run a kernel with the secret and a kernel without it on the same database. They keep resetting each other's passwords. Production mode requires the secret when you use MariaDB.
- **Where feature users may connect from.** `KERNEL_MARIADB_USER_HOST` (for example `10.0.0.%`) sets the host part of the feature users. The default is `%`. It applies to users made after the change, so drop existing users to move them.
- **`KERNEL_MARIADB_SQL=shared` is deprecated.** The kernel logs that it will be removed in the next major version.
- **Handle each event once.** The kernel delivers events at least once. Wrap the handler with `sdk.Once(store, key, handler)`. The writes of the handler and a mark that the event was handled commit in one transaction, so a repeat does nothing. Test every event handler by delivering each event twice and checking the effect happened once (see `sdk/events_test.go`).
- **Scoped operations called from another feature.** A call between features skips `Requires` scopes. Each such call is counted in `kernel_feature_calls_to_scoped_ops_total{from,feature,op}`, and the first of each kind is logged. Review every `from` in that metric: that feature must check the scope itself.

## Callbacks from senders that cannot sign (phase 2b)

- **Signed callback URLs.** Use them for a provider that calls back to a URL that you gave it, and signs nothing. Make a URL for each payment with `sdk.SignCallbackURL`. Guard the operation with `sdk.SignedURL("YOUR_SECRET")`.

  The kernel checks the signature, the expiry and the path. The URL works once. A repeat of a handled callback gets 409 `already_handled`, and the handler does not run. A failed call (400 or more) leaves the URL free for the retry of the provider. See the guards reference on the site for the code.
- **Mark the operation.** `Callback: true` on the operation makes startup stop unless it has a guard that authenticates the sender (HMAC, signed URL or a custom guard). An address list or a static key alone is refused. The mark is optional today, so existing operations are unaffected.
- **The secret.** The kernel reads the guard secret from the environment, and so does the process that makes the URLs. Give each callback guard its own secret, 16 characters or more. Rotate with `NAME_PREVIOUS`.
- **Several kernels.** By default, each kernel keeps the used URLs in its own memory. With more than one kernel, set `KERNEL_CALLBACK_REPLAY=shared`. It needs `REDIS_URL` or `VALKEY_URL`. Then all the kernels together handle a callback at most once. If the store fails, the kernels answer callbacks with 503 and the provider retries.
- **Still confirm and still be idempotent.** A signed URL proves the call used your URL, not that the payment happened. Confirm the payment with the provider before you give value, and wrap the handler in `sdk.Once`.
- **Not done:** reading `X-Forwarded-For` for `AllowIPs` behind a proxy. It reverses a design choice and a wrong proxy list allows spoofing, so keep the address list in the proxy.

## Rules

- Keep the admin listener off any shared proxy. Behind a proxy every caller has the proxy's address, so five failed sign-ins block every admin for 15 minutes.
- Create the files with mode 0600 and the socket directory with mode 0700. The kernel creates the audit log with mode 0600, and the socket with mode 0600 from the first moment.
- Issue each person or tool its own token, with only the scopes it needs, and an expiry.
- Reload with SIGHUP after a certificate or key change. Admin tokens and the socket secret are read at startup, so restart for those.

## Check it yourself

Replace the values with yours. A deployment passes when every line below gives the answer shown.

```sh
# Admin routes are not on the public port:
curl -s -o /dev/null -w '%{http_code}\n' https://PUBLIC:8080/admin/whoami      # 404

# The admin port refuses a connection without a client certificate:
curl -s https://ADMIN:8443/admin/whoami                                         # curl exit 56 or 35

# With a certificate and a scoped token it answers with that token's scopes only:
curl -s --cert cli.crt --key cli.key https://ADMIN:8443/admin/whoami \
  -H "Authorization: Bearer $TOKEN"                                             # {"name":...,"scopes":[...]}

# A token without the scope is refused:
curl -s -o /dev/null -w '%{http_code}\n' --cert cli.crt --key cli.key \
  -X PUT https://ADMIN:8443/admin/limits -d '{"max_in_flight":1}' \
  -H "Authorization: Bearer $READ_ONLY_TOKEN"                                   # 403

# Five wrong tokens, then the sixth request (even with the right token) is blocked:
#                                                                                # 401 x5, then 429

stat -f '%Lp' "$SOCKET_DIR"     # macOS: 700   (Linux: stat -c '%a')
```

The audit file then holds `admin.denied` entries for each failed attempt. It holds an
`admin.block` entry when the block starts. It holds an `admin.blocked` entry for the first
refused request after it.

## How it was verified

We started a scratch kernel. It had a test CA, a server certificate and a client
certificate. It had a one-token file with the scopes `read` and `metrics`. The rate limit was
`50:100` and the in-flight cap was 200. Results:

- Admin and metrics routes on the public port: 404.
- Admin port with no client certificate: the connection is refused.
- `/admin/whoami` with a certificate and the scoped token: the token's name and scopes only.
- `PUT /admin/limits` with that token: 403, and an `admin.denied` audit entry.
- Six wrong tokens: 401 five times, then 429. The right token is then also answered 429 until the block ends.
- The socket-secret, session, TLS, lockout and admin-token tests in `cmd/kernel` and `kernel` pass with `-race`. The socket-secret test sends real hellos over a Unix socket with no secret, a wrong secret and the right one.

Not covered: rate limiting across several instances.

## Production mode

We checked `KERNEL_ENV=production` by starting the built binary. With
nothing set, it lists the TLS and admin-address problems. With TLS and an admin
address, but with the old token and a socket without a secret, it lists those two. A
fully safe setup starts. A short `KERNEL_ADMIN_TOKEN` stops startup with or
without production mode.

With the config sections, production mode also refuses, and lists with the other problems:

- `log.file.mode` (or `KERNEL_LOG_FILE_MODE`) that gives other users read access (`0644`, `0666`). The default is `0640`. The audit log is always `0600`.
- `metrics.address` that listens on every interface (`:9100`, `0.0.0.0:9100`). Use a private address, or leave it empty so that `/metrics` stays on the admin address with its token.
- `runners.stop_timeout`, also per feature, longer than the 15 second shutdown window: the kernel would stop waiting before the runner is allowed to. Without a setting the ready-made kernel uses 10 seconds.
- `temporal.enabled` without `temporal.tls.enabled`: workflow input and output (which can hold payment data) would cross the connection in plain text.

These checks are covered by `TestProductionChecksTheConfigSections`.

## Things the batteries add (runners, workflows, metrics)

- A **runner** runs your code for as long as the process lives, with the rights of the feature. A runner that ignores its context holds up shutdown for its stop timeout, then is left running until the process exits. Review runners as you review operations.
- A **workflow step** is an internal call from the feature that declared the workflow: it skips `Requires`, like any call between features. A feature that starts a workflow for a user must check the user's scope first, and put what the steps need in the input. Steps carry an idempotency key (`wf:<id>:<step>`), but only an operation that uses it is safe to repeat.
- `workflows:write` can signal any workflow and can run `terminate` on it. Give it to few tokens. The kernel audits both actions.
- `/metrics` shows feature names, topic names and operation names, and the outbox backlog. Keep it on the admin address, and keep the scrape token in a file.
