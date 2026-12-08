---
title: "Admin API and dashboard"
weight: 9
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

All admin routes need `Authorization: Bearer <admin token>`. The token must have the correct scope. See [Operations](/reference/separate-process/#operations-limits-breakers-health-metrics-traces-and-audit).

| Route | Scope | Purpose |
| --- | --- | --- |
| `GET /admin/features` | `read` | All features: name, state, operations, version, rollout percent, tenant switches, circuit state. |
| `PUT /admin/features/{name}` | `flags:write` | `{"enabled": false}` switches a feature for all callers. `{"percent": 10}` gives it to 10% of users. 100 removes the limit. You can send one or both. |
| `PUT /admin/features/{name}/tenants/{tenant}` | `flags:write` | `{"enabled": true\|false\|null}` sets the switch of one tenant. `null` removes it. |
| `GET /admin/catalog` | `read` | The operations with their access level, scopes, headers, guards, policy additions, request and response shape, and the version of each feature. `kernelctl ops [feature]` shows the access columns. |
| `GET /admin/policy` | `read` | The policy in force: its rules, its file, its SHA-256 and its load time. |
| `POST /admin/policy/reload` | `policy:write` | Reads the policy file again. If the file has an error, the kernel refuses it and keeps the old policy. The audit log records both results. |
| `GET /admin/metrics` | `metrics` | Counts of calls and statuses, as JSON. |
| `GET /metrics` | `metrics` | The same counts, in the Prometheus text format. |
| `GET /admin/whoami` | any valid token | The name and scopes of the token that calls it. It never returns the token. The dashboard uses it to show who is signed in and to disable actions the token cannot do. |
| `GET /admin/ui` | none for the page; its calls need a token | The dashboard. See below. |

```sh
curl -X PUT localhost:8080/admin/features/hello \
  -H "Authorization: Bearer $KERNEL_ADMIN_TOKEN" -d '{"enabled": false}'
# now POST /v1/hello/say returns 503 feature_disabled
```

## Dashboard

The kernel serves a dashboard at `/admin/ui`. It uses only the admin API, with the token that you paste. The token stays in the browser tab, and the page forgets it when you close the tab.

| View | What it shows and does |
| --- | --- |
| Overview | Readiness, requests per second, the share of server errors, p95 latency, requests in flight, items that need attention, a summary of each feature, and sign-in results. |
| Features | Switch a feature on or off, set a rollout (0, 10, 50 or 100 %), and add or remove tenant switches. It also shows the circuit state and the operations of each feature. |
| Operations | Each operation with its access level, required scopes, guards, policy additions and request fields. You can search and filter by access level. |
| Access | Accepted and rejected sign-ins for each provider, the scopes of your token, and the policy file. You can reload the policy. |

- The dashboard refreshes every 10 seconds while the tab is visible.
- Rates come from the difference between two reads of `/metrics`. Thus the first rates show after a few seconds. Latency shows as the upper limit of a histogram bucket, for example "≤ 25 ms".
- Actions that your token cannot do are disabled, with the reason. For example, "Reload policy" needs the scope `policy:write`.
- The traffic numbers need the scope `metrics`. Without it, the page shows the rest.
- Each change goes to the audit log under the name of your token.
- On a phone, the sections move to a bar at the bottom of the screen.

## Policy file

A feature declares who can call each operation. An operator can make those rules stricter without a new release of the feature. Use a policy file in `KERNEL_POLICY_FILE` (or `kernel.WithPolicyFile` in your own `main`):

```yaml
operations:                     # one entry for each feature.op
  wallet.credit:
    access: admin               # raise User to Admin
    requires: [wallet:credit]   # added to the Requires of the operation
  orders.cancel:
    requires: [orders:cancel]
```

Rules:

- **A policy can only make rules stricter.** `access` can raise an operation to `user` or `admin`. It can never lower it. `requires` adds scopes. It never removes the scopes that the feature declared.
- The kernel refuses scopes on a `Public` operation, because anonymous callers hold no scopes. It also refuses all rules for an `Internal` operation.
- **Errors stop the kernel.** The kernel reads the file at startup, after it loads all features. These errors stop the start: an unknown operation, a rule that makes access lower, an unknown field, or a bad scope name. An empty file means no rules.
- Like `Requires`, a policy does not apply to calls between features. Operators are not exempt.

To change the policy without a restart:

1. Edit the policy file.
2. Run `kernelctl policy reload` (or send `POST /admin/policy/reload` with the admin scope `policy:write`).

   Result: the kernel replaces the full policy. If the file has an error, the kernel refuses it, tells you the reason and keeps the old policy.

3. Run `kernelctl policy show` (or send `GET /admin/policy` with the scope `read`). It shows the rules, the file and the load time.

The audit log records each reload as `policy.reload`. The entry has the name of the admin token and the first 12 characters of the SHA-256 of the old file and the new file. `kernelctl ops` and the catalog show what the policy adds to each operation.

## Tenants, rollouts and versions

**Tenants.** A `Caller` has a `Tenant`, which is a customer organisation. The sign-in sets it. For example, the `jwt` provider reads the `tenant` claim. Your feature uses the tenant to keep the data of each tenant apart: put `caller.Tenant` at the start of the storage keys. The kernel uses the tenant for two things:

- *Tenant switches.* The switch of a tenant is stronger than the global switch **in both directions**. You can switch a feature off for one customer. You can also switch a feature on for one customer while it is off for all others (a beta). To remove the switch of a tenant, send `null`. Then the tenant follows the global switch again.
- *Tenant quotas.* `RateLimits.PerTenant` (and `Tenants` for exceptions) is one limit of requests each second. All users of a tenant share it, across all operations.

**Rollouts.** `{"percent": 10}` gives a feature to 10% of users.

- The same user always gets the same result. The kernel uses a hash of the feature name and the user.
- The kernel puts callers without an identity in a random group. This gives the correct share of the traffic.
- Rollouts do not apply to calls between features, only to the first call from outside.
- To release a feature, increase the percent in steps (10, 50, 100). To stop a bad release without a new deployment, set it to 0.

**Order of decisions** for an outside call:

1. If the tenant has a switch, the kernel uses it.
2. If not, the kernel uses the global switch.
3. If a rollout is set, the kernel checks if the user is in it.

**Versions.** If a feature has a `Version() string` method (see `sdk.Versioned`), `/admin/features`, the catalog and `kernelctl features` show the version.

The switches, tenant switches and rollouts are in the flag store. The stock binary keeps them in Postgres, MariaDB, SQLite or MongoDB, as you use. Or it keeps them in a file, with `KERNEL_FLAGS_FILE`. If you write your own `kernel.FlagStore`, also implement `kernel.SettingStore` for tenant switches and rollouts. Without it, those two features answer 501.
