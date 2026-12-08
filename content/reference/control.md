---
title: "10. Control the kernel while it runs"
weight: 10
type: docs
---

In this chapter, you give each person who operates the shop their own admin token. Then you switch features for one tenant and for a share of users, and you make an operation stricter with a policy file. You do all of this while the server runs.

## Step 1: Give each person an admin token

One admin token for all people is dangerous: everybody can do everything, and the audit log cannot tell who did what. Give each person or tool its own token, with only the scopes that it needs.

1. In `cmd/server/main.go`, add `"encoding/json"` to the imports. Add this function at the end of the file:

   ```go
   // loadAdminTokens reads a JSON list of admin tokens:
   //
   //	[{"name": "ops", "token": "...", "scopes": ["read", "flags:write"]}]
   func loadAdminTokens(path string) []kernel.AdminToken {
   	data, err := os.ReadFile(path)
   	must(err)
   	var tokens []kernel.AdminToken
   	must(json.Unmarshal(data, &tokens))
   	for _, t := range tokens {
   		if t.Name == "" || len(t.Token) < 16 {
   			log.Fatalf("%s: each token needs a name and 16 characters or more", path)
   		}
   	}
   	return tokens
   }
   ```

2. Add this code immediately before the line `if path := os.Getenv("KERNEL_FLAGS_FILE"); path != "" {`:

   ```go
   // More admin tokens, each with its own name and scopes.
   if path := os.Getenv("KERNEL_ADMIN_TOKENS_FILE"); path != "" {
   	opts = append(opts, kernel.WithAdminTokens(loadAdminTokens(path)...))
   }
   // A policy file makes operations stricter without a code change.
   if path := os.Getenv("KERNEL_POLICY_FILE"); path != "" {
   	opts = append(opts, kernel.WithPolicyFile(path))
   }
   ```

3. Make the tokens file, `admin-tokens.json`:

   ```sh
   cat > admin-tokens.json <<EOF
   [
     {"name": "ops",         "token": "$(openssl rand -hex 20)", "scopes": ["read", "metrics", "flags:write", "policy:write"]},
     {"name": "viewer",      "token": "$(openssl rand -hex 20)", "scopes": ["read"]},
     {"name": "orders-team", "token": "$(openssl rand -hex 20)", "scopes": ["read", "flags:write:orders"]}
   ]
   EOF
   ```

   | Admin scope | Lets the token |
   | --- | --- |
   | `*` | Do all admin actions. `KERNEL_ADMIN_TOKEN` has this scope. |
   | `read` | List features, and read the catalog and the policy. |
   | `metrics` | Read the metrics. |
   | `flags:write` | Switch any feature. |
   | `flags:write:<feature>` | Switch one feature. |
   | `policy:write` | Reload the policy file. |

   > **WARNING:** This file contains the tokens. Do not commit it.

4. Make the policy file, `policy.yaml`. It makes `orders.place` stricter: a user now needs the scope `orders:place`:

   ```yaml
   operations:
     orders.place:
       requires: [orders:place]   # a user now needs this scope to order
   ```

5. Start the server with the two files:

   ```sh
   export KERNEL_ADMIN_TOKENS_FILE=admin-tokens.json KERNEL_POLICY_FILE=policy.yaml
   go run ./cmd/server
   ```

## Step 2: Try the admin scopes

1. Read the tokens into variables:

   ```sh
   OPS=$(jq -r '.[0].token' admin-tokens.json)
   VIEWER=$(jq -r '.[1].token' admin-tokens.json)
   TEAM=$(jq -r '.[2].token' admin-tokens.json)
   ```

2. Try them:

   ```sh
   KERNEL_ADMIN_TOKEN=$VIEWER kernelctl features off orders
   # kernelctl: the token does not have the scope for this (see KERNEL_ADMIN_TOKENS_FILE)

   KERNEL_ADMIN_TOKEN=$TEAM kernelctl features off wallet
   # kernelctl: the token does not have the scope for this (see KERNEL_ADMIN_TOKENS_FILE)

   KERNEL_ADMIN_TOKEN=$TEAM kernelctl features off orders
   # orders: off
   KERNEL_ADMIN_TOKEN=$TEAM kernelctl features on orders
   # orders: on

   curl -H "Authorization: Bearer $VIEWER" localhost:8080/admin/whoami
   # {"name":"viewer","scopes":["read"]}
   ```

3. Look at the log. Each admin action and each refusal is an audit line with the name of the token, never the token:

   ```text
   INFO audit audit=true actor=viewer action=admin.denied ... detail_path=/admin/features/orders detail_need=flags:write
   INFO audit audit=true actor=orders-team action=flag.set feature=orders outcome=ok ... detail_from=true detail_to=false
   ```

For the next steps, use the `ops` token:

```sh
export KERNEL_ADMIN_TOKEN=$OPS
```

## Step 3: Use the policy file

1. Alice orders:

   ```sh
   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: order-0201" -d '{"product":"book"}'
   # 403 {"error":{"code":"missing_scope","message":"this operation needs the scope orders:place"}}
   ```

   The policy added the scope. The code of `orders` did not change.

2. Look at the policy:

   ```sh
   kernelctl ops orders
   ```

   ```text
   FEATURE  OPERATION  ACCESS  REQUIRES  GUARDS  POLICY
   orders   mine       user    -         -       -
   orders   place      user    -         -       +orders:place
   ```

3. Give Alice the scope and a tenant. In `api-keys.yaml`, change the entry of `alice`:

   ```yaml
     - name: alice
       sha256: ...
       subject: alice
       tenant: acme
       scopes: [orders:place]
   ```

4. Send `SIGHUP` to the server process, so that it reads the keys again. Then order:

   ```sh
   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: order-0201" -d '{"product":"book"}'
   # 200 {"id":"order-0201","user":"alice","product":"book","price":1200}
   ```

5. Change the policy while the server runs. Put a mistake in `policy.yaml`, for example `access: public`, then reload:

   ```sh
   kernelctl policy reload
   # kernelctl: policy policy.yaml: orders.place: access "public": use user or admin; the previous policy is still in force
   ```

   The kernel refused the file and kept the old policy. Remove the mistake and reload again:

   ```sh
   kernelctl policy reload
   # policy reloaded (sha256 c1e154b1f0d4): 1 operation(s) orders.place
   kernelctl policy show
   ```

## Step 4: Switch a feature for one tenant

A tenant is a customer organisation. Alice belongs to the tenant `acme`.

1. Switch orders off for `acme` only:

   ```sh
   kernelctl features tenant orders acme off
   # orders: on; tenants acme=off
   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: order-0202" -d '{"product":"book"}'
   # 503 {"error":{"code":"feature_disabled","message":"orders"}}
   ```

2. Now do the opposite: switch orders off for all, but on for `acme` (a beta for one customer):

   ```sh
   kernelctl features off orders
   kernelctl features tenant orders acme on
   # orders: off; tenants acme=on
   curl -XPOST localhost:8080/v1/orders/mine -H "X-Api-Key: $ALICE_KEY"
   # 200: Alice can still use orders
   ```

3. Remove the tenant switch, and switch orders on for all:

   ```sh
   kernelctl features tenant orders acme clear
   kernelctl features on orders
   ```

## Step 5: Roll a feature out to a share of users

```sh
kernelctl features percent notifier 0
# notifier: 0% rollout
curl -XPOST localhost:8080/v1/notifier/inbox -H "X-Api-Key: $ALICE_KEY"
# 503 {"error":{"code":"feature_disabled","message":"notifier"}}
kernelctl features percent notifier 100
# notifier: on
```

To release a feature safely, increase the percent in steps: 10, 50, 100. To stop a bad release without a new deployment, set it to 0.

## Step 6: Use the dashboard

Open `http://localhost:8080/admin/ui` and paste the `ops` token.

| View | What it shows and does |
| --- | --- |
| Overview | Readiness, requests per second, the share of server errors, p95 latency, requests in flight, items that need attention, and sign-in results. |
| Features | Switch a feature, set a rollout (0, 10, 50 or 100 %), add or remove tenant switches. It also shows the circuit and the operations. |
| Operations | Each operation with its access level, scopes, guards, policy additions and request fields. |
| Access | Sign-ins for each provider, the scopes of your token, and the policy file with a reload button. |

The dashboard disables the actions that your token cannot do, and tells you the reason. Paste the `viewer` token to see this.

## All options

### Order of decisions

For an outside call, the kernel decides if the feature is on in this order:

1. If the tenant of the caller has a switch, the kernel uses it. A tenant switch is stronger than the global switch in both directions.
2. If not, the kernel uses the global switch.
3. If a rollout is set, the kernel checks if the user is in it. The same user always gets the same result: the kernel uses a hash of the feature name and the user. Anonymous callers go in a random group.

The global switch also applies to calls between features (chapter 7). Tenant switches and rollouts apply only to the first call from outside, because a call between features has no tenant and no user.

### Policy rules

```yaml
operations:                     # one entry for each feature.op
  wallet.balance:
    access: admin               # raise User to Admin
    requires: [wallet:read]     # added to the Requires of the operation
```

- A policy can only make rules stricter. `access` can raise an operation to `user` or `admin`, never lower it. `requires` adds scopes. It never removes the scopes of the feature.
- The kernel refuses scopes on a `Public` operation, because anonymous callers hold no scopes. It refuses all rules for an `Internal` operation.
- At startup, these mistakes stop the kernel: an unknown operation, a lower access level, an unknown field, a bad scope name. At a reload, the kernel keeps the old policy.
- A policy does not apply to calls between features. Operators are not exempt.

### The admin API

All routes need `Authorization: Bearer <admin token>` with the correct scope. `kernelctl` and the dashboard use these routes.

| Route | Scope | Purpose |
| --- | --- | --- |
| `GET /admin/features` | `read` | All features: state, version, rollout, tenant switches, circuit. |
| `PUT /admin/features/{name}` | `flags:write` | `{"enabled": false}`, `{"percent": 10}`, or both. `100` removes the rollout. |
| `PUT /admin/features/{name}/tenants/{tenant}` | `flags:write` | `{"enabled": true}`, `false`, or `null` to remove the switch. |
| `GET /admin/catalog` | `read` | All operations with access, scopes, headers, guards, policy additions and the example bodies. |
| `GET /admin/policy` | `read` | The policy in force: rules, file, SHA-256, load time. |
| `POST /admin/policy/reload` | `policy:write` | Reads the policy file again. |
| `GET /admin/metrics` | `metrics` | Counts of calls, as JSON. |
| `GET /metrics` | `metrics` | The same, in the Prometheus format. Chapter 11 uses it. |
| `GET /admin/whoami` | any valid token | The name and scopes of the token. |
| `GET /admin/ui` | none for the page | The dashboard. |

An unknown token gets 401. A known token without the scope gets 403.

### The audit log

By default, audit lines go to the log of the kernel with `audit=true`. To send them somewhere else, implement `kernel.AuditSink` (one method, `Record(ctx, kernel.AuditEvent)`) and give it to `kernel.WithAuditSink`. Each event has the time, the name of the token, the action, the feature, the outcome, the request ID, the address and details such as the old and new values. The ready-made kernel writes the events as JSON lines to the file in `KERNEL_AUDIT_LOG`.
