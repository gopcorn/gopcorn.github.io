---
title: "4. Sign in callers and control access"
weight: 4
type: docs
---

In this chapter, you give API keys to three callers. Then staff can add products, and the kernel refuses other callers.

| Caller | Kind | Scopes |
| --- | --- | --- |
| `alice` | End user | none |
| `staff-1` | Operator | `catalog:write` |
| `intern-1` | Operator | none |

## Access levels and scopes

Two fields of `sdk.Op` control who can call an operation:

- `Access` tells which kind of caller can use it:

  | Access | Who can call |
  | --- | --- |
  | `sdk.Public` | All callers, also anonymous callers. |
  | `sdk.User` | A signed-in end user or an operator. |
  | `sdk.Admin` | An operator only. |
  | `sdk.Internal` | Other features only. Chapter 7 uses it. |

- `Requires` lists scopes. The caller must hold **all** of them. A scope is a named permission, for example `catalog:write`. Operators are not exempt: an operator needs the scope too. You can use `Requires` only with `User` or `Admin`.

The sign-in decides who the caller is: anonymous, an end user or an operator, and which scopes the caller holds. A feature does not do sign-in. It reads the result in `r.Caller`.

## Step 1: Require a scope

In `features/catalog/add.go`, add `Requires` to the `add` operation. This is the only file of the feature that changes, because each operation has its own file:

```go
return sdk.Op{
	Name:     "add",
	Access:   sdk.Admin,                 // only an operator...
	Requires: []string{"catalog:write"}, // ...that holds this scope
```

In `features/catalog/catalog_test.go`, give the scope to the staff caller and add an operator without it:

```go
package catalog

import (
	"context"
	"strings"
	"testing"
	"time"

	"github.com/gopcorn/kernel/kernel"
	"github.com/gopcorn/kernel/sdk"
)

// start makes a kernel in memory with the catalog. It does the same checks
// as the real server: access levels, flags and timeouts.
func start(t *testing.T) *kernel.Kernel {
	t.Helper()
	k := kernel.New(kernel.WithTimeout(time.Second))
	if err := k.Use(Feature{}); err != nil {
		t.Fatal(err)
	}
	if err := k.Start(); err != nil {
		t.Fatal(err)
	}
	return k
}

func call(k *kernel.Kernel, op, body string, c sdk.Caller) sdk.Response {
	return k.Dispatch(context.Background(), sdk.Request{Feature: "catalog", Op: op, Body: []byte(body), Caller: c})
}

func TestAddThenGet(t *testing.T) {
	k := start(t)
	staff := sdk.Caller{Kind: sdk.Operator, Subject: "staff-1", Scopes: sdk.Scopes("catalog:write")}
	intern := sdk.Caller{Kind: sdk.Operator, Subject: "intern-1"} // no scopes
	anyone := sdk.Caller{}

	if r := call(k, "add", `{"id":"book","name":"A book","price":1200}`, staff); r.Status != 200 {
		t.Fatalf("add: %d %s", r.Status, r.Body)
	}
	if r := call(k, "add", `{"id":"book","name":"A book","price":1200}`, staff); r.Status != 409 {
		t.Fatalf("add twice: %d, want 409", r.Status)
	}
	if r := call(k, "get", `{"id":"book"}`, anyone); r.Status != 200 || !strings.Contains(string(r.Body), `"price":1200`) {
		t.Fatalf("get: %d %s", r.Status, r.Body)
	}
	if r := call(k, "add", `{"id":"pen","name":"A pen","price":150}`, anyone); r.Status != 401 {
		t.Fatalf("anonymous add: %d, want 401", r.Status)
	}
	if r := call(k, "add", `{"id":"pen","name":"A pen","price":150}`, intern); r.Status != 403 {
		t.Fatalf("add without the scope: %d, want 403", r.Status)
	}
}
```

Run the tests:

```sh
go test -race ./...
```

## Step 2: Make the keys

The kernel keeps only a SHA-256 hash of each key. The keys stay with the callers.

1. Make three random keys. Keep this terminal open. The next steps and chapters use these variables:

   ```sh
   ALICE_KEY=$(openssl rand -hex 24)
   STAFF_KEY=$(openssl rand -hex 24)
   INTERN_KEY=$(openssl rand -hex 24)
   ```

2. Write the keys file, `api-keys.yaml`. It contains the hashes, not the keys:

   ```sh
   hash() { printf %s "$1" | shasum -a 256 | cut -d' ' -f1; }
   cat > api-keys.yaml <<EOF
   keys:
     - name: alice
       sha256: $(hash "$ALICE_KEY")
       subject: alice
     - name: staff
       sha256: $(hash "$STAFF_KEY")
       subject: staff-1
       operator: true
       scopes: [catalog:write]
     - name: intern
       sha256: $(hash "$INTERN_KEY")
       subject: intern-1
       operator: true
   EOF
   ```

3. Write the sign-in config, `auth.yaml`:

   ```yaml
   providers:
     - name: keys
       api_key:
         keys_file: api-keys.yaml
   ```

4. Check the config:

   ```sh
   kernelctl auth check auth.yaml
   ```

   Result:

   ```text
   auth.yaml is valid: 1 provider(s), tried in this order

   NAME  TYPE     DETAIL
   keys  api_key  header X-Api-Key, keys in api-keys.yaml
   ```

> **WARNING:** Do not commit the keys. Commit `api-keys.yaml` only to a private repository. It contains hashes only, but it shows the names and permissions of the callers.

## Step 3: Run it

1. Give the sign-in config to the kernel. Make the file `kernel.env` in the project directory:

   ```sh
   KERNEL_AUTH_CONFIG=auth.yaml
   ```

2. Start the kernel and the features process. Stop `kernelctl dev` first if it runs:

   ```sh
   kernelctl dev
   ```

   Result: the log of the kernel shows `sign-in providers` and the name `keys`.

3. In the terminal that has the keys, add products. Each comment shows the answer:

   ```sh
   # No key: the caller is anonymous.
   curl -XPOST localhost:8080/v1/catalog/add -d '{"id":"book","name":"A book","price":1200}'
   # 401 {"error":{"code":"unauthorized","message":"sign in first"}}

   # Alice is an end user, not an operator.
   curl -XPOST localhost:8080/v1/catalog/add -H "X-Api-Key: $ALICE_KEY" -d '{"id":"book","name":"A book","price":1200}'
   # 403 {"error":{"code":"forbidden","message":"you may not call this operation"}}

   # The intern is an operator without the scope.
   curl -XPOST localhost:8080/v1/catalog/add -H "X-Api-Key: $INTERN_KEY" -d '{"id":"book","name":"A book","price":1200}'
   # 403 {"error":{"code":"missing_scope","message":"this operation needs the scope catalog:write"}}

   # Staff have the scope.
   curl -XPOST localhost:8080/v1/catalog/add -H "X-Api-Key: $STAFF_KEY" -d '{"id":"book","name":"A book","price":1200}'
   # 200 {"id":"book","name":"A book","price":1200}
   curl -XPOST localhost:8080/v1/catalog/add -H "X-Api-Key: $STAFF_KEY" -d '{"id":"pen","name":"A pen","price":150}'
   # 200 {"id":"pen","name":"A pen","price":150}

   # A wrong key is the same as no key.
   curl -XPOST localhost:8080/v1/catalog/add -H "X-Api-Key: wrong-key" -d '{"id":"cup","name":"A cup","price":300}'
   # 401 {"error":{"code":"unauthorized","message":"sign in first"}}

   curl -XPOST localhost:8080/v1/catalog/list
   # 200 {"products":[{"id":"book","name":"A book","price":1200},{"id":"pen","name":"A pen","price":150}]}
   ```

4. Look at the access columns:

   ```sh
   KERNEL_ADMIN_TOKEN=change-me-please-0123 kernelctl ops catalog
   ```

   ```text
   FEATURE  OPERATION  ACCESS  REQUIRES       GUARDS  POLICY
   catalog  add        admin   catalog:write  -       -
   catalog  get        public  -              -       -
   catalog  list       public  -              -       -
   ```

**Change the keys without a restart.** Edit `api-keys.yaml`, then send `SIGHUP` to the kernel process, for example `kill -HUP $(pgrep -x kernel)`. If the new file has an error, the kernel keeps the old keys and logs the error. Chapter 10 does this.

## All options

### The caller

`r.Caller` is an `sdk.Caller`:

| Field | Meaning |
| --- | --- |
| `Kind` | `sdk.Anonymous`, `sdk.EndUser`, `sdk.Operator` or `sdk.FromFeature` (a call from another feature). |
| `Subject` | The ID of the user or operator. Empty when anonymous. |
| `Tenant` | The customer organisation of the caller, or empty. Chapter 10 uses it. |
| `Scopes` | An `sdk.ScopeSet`. Use `Has`, `HasAll` or `Missing` for your own rules in a handler. |
| `Feature` | The calling feature, when `Kind` is `FromFeature`. |

### Scope names

Use the format `feature:action`, for example `payments:refund`. A name has 1 to 128 characters: letters, digits and `_ . : - /`. A name that is not valid stops the kernel at startup. To make a set in a test, use `sdk.Scopes("a:b", "c:d")` or `sdk.ParseScopes("a:b c:d")`.

### Sign-in providers

The sign-in config has a list of providers. The kernel tries them in sequence. **The first provider that recognises the credential decides, and its answer is final.** If it refuses the credential, the caller is anonymous. The next provider does not try. Thus a forged token cannot get through a weaker check. A request without a credential is anonymous. That is not an error: `Public` operations still work.

An example with all four provider types:

```yaml
providers:
  - name: idp                     # tokens from your identity provider
    jwt:
      algorithm: RS256            # HS256, RS256 or ES256
      jwks_url: https://login.example.com/.well-known/jwks.json
      issuer: https://login.example.com
      audience: shop              # optional
      claims: {subject: sub, tenant: tenant, scopes: scope, role: role}   # the defaults
      operator_role: operator     # this role makes the caller an operator
  - name: partners                # API keys
    api_key:
      header: X-Api-Key           # the default
      keys_file: api-keys.yaml    # relative to this file
  - name: gateway                 # a gateway that signed the user in before
    trusted_header:
      header: X-Authenticated-User
      tenant_header: X-Authenticated-Tenant   # optional
      scopes_header: X-Authenticated-Scopes   # optional, names with spaces between them
      from_cidrs: [10.0.0.0/8]
  - name: legacy                  # one shared token; use API keys in its place
    bearer_token:
      token_env: KERNEL_USER_TOKEN
```

| Provider | Recognises | Notes |
| --- | --- | --- |
| `jwt` | A JWT in `Authorization: Bearer`. With `issuer`, only JWTs from that issuer. | HS256 reads its secret from the variable in `secret_env` (32 bytes or more). RS256 and ES256 get keys from `jwks_url` (https, except on localhost) at startup and each `jwks_refresh` (default 1h). An unknown key ID starts a refresh, not more than one each `jwks_min_refresh` (default 5m). A token must have `exp` and `kid`. The kernel never uses keys that a token names itself. Each `jwt` provider needs its own `issuer`. |
| `api_key` | The header, when it is present. | The keys file has SHA-256 hashes. Each entry has `name`, `sha256`, `subject`, and optional `tenant`, `scopes` and `operator`. `SIGHUP` reads the file again. |
| `trusted_header` | The header, when it is present. | The headers count only on connections from `from_cidrs`. The kernel uses the address of the connection, never `X-Forwarded-For`. It removes the headers from all other requests. The caller is always an end user. |
| `bearer_token` | A bearer token that is not a JWT. | The token must have 16 characters or more. Only one `bearer_token` provider is possible. |

> **WARNING:** Use `trusted_header` only if no client can get to the kernel without the gateway.

To check a config on a computer that does not have the secrets, use `kernelctl auth check --no-env auth.yaml`.

The kernel reads the config strictly. An unknown field, a missing or short secret, or a bad keys file stops the kernel at startup.

Cost of each request on one laptop core: HS256 approximately 1.2 µs, RS256 approximately 29 µs, ES256 approximately 56 µs, an API key or gateway header approximately 0.1 µs.

### Headers that features cannot read

The ready-made kernel protects the credential headers of your sign-in config. Then no operation can read the API key header or the gateway headers. `Authorization`, `Cookie` and `Proxy-Authorization` are always protected.

### Your own sign-in function

If you put the kernel in your own program (chapter 15), you can give the kernel your own function in place of a config:

```go
kernel.WithAuthenticate(func(r *http.Request) sdk.Caller {
	// Verify the request. If you cannot verify it, return sdk.Caller{} (anonymous).
	return sdk.Caller{Kind: sdk.EndUser, Subject: "u1", Scopes: sdk.Scopes("orders:place")}
})
```

### Metrics and logs

- At startup, the kernel logs the names of the providers. It never logs secrets.
- It logs each refused credential at debug level, with the provider and the reason, never the credential.
- `GET /metrics` counts results in `kernel_auth_requests_total{provider,result}`. `result` is `accepted`, `rejected` or `none`. Set an alert for a fast increase in `rejected`.

### Older settings

The ready-made kernel (chapter 12) also accepts `KERNEL_JWT_SECRET` and `KERNEL_JWT_ISSUER` (an HS256 `jwt` provider), and `KERNEL_USER_TOKEN` (a `bearer_token` provider). Use `KERNEL_AUTH_CONFIG` or these variables, not both.
