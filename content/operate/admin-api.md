---
title: "Admin API"
weight: 7
type: docs
---

The admin API controls a running kernel. It is on the admin address (`KERNEL_ADMIN_ADDR`) or, if you set none, on the main address. [Security](/security/) tells how to protect it.

Each call has a header `Authorization: Bearer <token>`. A token has **scopes**. A scope is a permission. The token `*` has all scopes. Give each person or tool its own token, with the scopes that it needs, and an expiry date (`KERNEL_ADMIN_TOKENS_FILE`). A call that changes something goes in the audit log, with the name of the token.

| Route | Scope | What it does |
| --- | --- | --- |
| `GET /admin/whoami` | any token | The name and scopes of the token that you use |
| `GET /admin/info` | `read` | The version, the config hash, the layers of the config, the Go version |
| `GET /admin/features` | `read` | The features and whether each is on |
| `PUT /admin/features/{name}` | `flags:write` or `flags:write:<name>` | Switch a feature on or off, or set a percentage rollout |
| `PUT /admin/features/{name}/tenants/{tenant}` | `flags:write` | Switch a feature for one tenant |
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
| `GET /admin/metrics` | `metrics` | The metrics as JSON |
| `GET /metrics` | `metrics` | The metrics for Prometheus (the path can change: `metrics.path`) |
| `GET /admin/ui` | a token, in the page | The dashboard |

Other routes of the kernel:

| Route | Who | What it does |
| --- | --- | --- |
| `POST /v1/{feature}/{op}` | Callers | An operation of a feature |
| `GET /healthz` | Anybody | The process is alive (also on the admin address) |
| `GET /readyz` | Anybody | The kernel is ready: storage, cache, broker, runners and workflows are fine |

`kernelctl` has a command for some of these routes: `kernelctl features`, `ops`, `workflows`, `runners list`, `policy` and `version`. It reads `KERNEL_URL` and `KERNEL_ADMIN_TOKEN` from the environment. Run `kernelctl` with no arguments to see them all. For the other routes, use `curl` or the dashboard.
