---
title: "Run the kernel"
weight: 4
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

You can write your own `main`. This example reads the sign-in config from `KERNEL_AUTH_CONFIG`:

```go
package main

import (
	"context"
	"errors"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/gopcorn/kernel/kernel"
	"github.com/gopcorn/kernel/kernel/auth"

	_ "github.com/you/hello" // this package calls sdk.Register
)

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	// Sign-in comes from a config file. See "Sign-in" below.
	cfg, err := auth.LoadFile(os.Getenv("KERNEL_AUTH_CONFIG"))
	if err != nil {
		log.Fatal(err)
	}
	signIn, err := auth.New(cfg)
	if err != nil {
		log.Fatal(err)
	}
	signIn.Start(ctx) // gets the JWKS keys, then keeps them up to date

	k := kernel.New(
		kernel.WithAdminToken(os.Getenv("KERNEL_ADMIN_TOKEN")),
		kernel.WithAuthenticate(signIn.Authenticate),
		kernel.WithMetrics(signIn),
		kernel.WithProtectedHeaders(signIn.CredentialHeaders()...), // no feature can read a key
		kernel.WithTimeout(5*time.Second),
		kernel.WithMaxBody(1<<20),
		kernel.WithMaxInFlight(500),
	)
	if err := k.Start(); err != nil { // loads the features from sdk.Register
		log.Fatal(err)
	}
	srv := k.Server(":8080")
	go func() {
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Fatal(err)
		}
	}()

	<-ctx.Done()
	k.Drain() // /readyz now answers 503
	shutdown, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	_ = srv.Shutdown(shutdown)
}
```

Notes:

- `k.Use(f)` loads one feature. Call it before `Start`. After `Start`, the kernel is sealed and `Use` returns an error.
- `k.Handler()` returns an `http.Handler`. Use it to put the kernel inside your own server, in place of `k.Server`.
- Without `WithAdminToken`, the admin API refuses all callers.
- Without `WithAuthenticate`, all callers are anonymous.
- You can also write your own `func(*http.Request) sdk.Caller` and give it to `WithAuthenticate`. Make sure that it returns `sdk.Caller{}` (anonymous) for a request that it cannot verify.

## Options

| Option | Default | Purpose |
| --- | --- | --- |
| `WithTimeout(d)` | 10s | The maximum time for one handler. |
| `WithMaxBody(n)` | 1 MiB | The largest request body, in bytes. |
| `WithLogger(l)` | `slog.Default()` | The logger. Each line has the request ID. |
| `WithFlagStore(s)` | in memory | Where the on/off switches are kept. To keep them after a restart, implement `kernel.FlagStore` (`Load`, `Save`). |
| `WithAdminToken(t)` | none | The bearer token for `/admin`. |
| `WithAuthenticate(f)` | anonymous | Finds the `Caller` for each HTTP request. |
| `WithPolicyFile(path)` | none | A policy file that makes operations stricter. See [Policy file](/reference/admin-api/#policy-file). |
| `WithProtectedHeaders(h...)` | `Authorization`, `Cookie`, `Proxy-Authorization` | Headers that no operation can read. Give it `auth.Chain.CredentialHeaders()`, so that no feature can read an API key or a gateway identity. |
| `WithMaxInFlight(n)` | no limit | Above `n` HTTP requests at the same time, the kernel answers 503 immediately. |
| `WithStorage(s)` | in memory | The database. See [section 6](/reference/storage/). |
| `WithBus(b)` | in memory | The event bus. |
| `WithCache(c)` | in memory | The cache. |
| `WithMetrics(s...)` | none | More sources for `GET /metrics`, for example an `auth.Chain`. |

## The ready-made binary

`cmd/kernel` is a ready-made `main`. It sets all of the options above from the environment.

1. Build it:

   ```sh
   go build -ldflags "-X main.version=v0.1.0" -o kernel ./cmd/kernel
   ```

2. Run it:

   ```sh
   KERNEL_ADMIN_TOKEN=change-me-please-0123 \
   KERNEL_AUTH_CONFIG=auth.yaml \
   DATABASE_URL=postgres://user:pass@localhost:5432/db \
   REDIS_URL=redis://localhost:6379 \
   ./kernel -addr :8080
   ```

| Flag or variable | Meaning |
| --- | --- |
| `-addr` | The listen address. The default is `:8080`. |
| `-socket` | The Unix socket for a separate features process. See [section 8](/reference/separate-process/). |
| `-expect`, `-wait` | How many features must connect on the socket, and how long to wait for them. |
| `-version` | Shows the version, then stops. |
| `KERNEL_ADMIN_TOKEN` | The admin bearer token. |
| `KERNEL_AUTH_CONFIG` | The sign-in config file. See [Sign-in](/reference/run-the-kernel/#sign-in). Use this variable or the three older variables that follow. Do not use both. |
| `KERNEL_JWT_SECRET` | Older. Turns on HS256 JWT sign-in. The secret must have 32 bytes or more. A token must have `sub` and `exp`. `"role":"operator"` makes the caller an operator. Other tokens make an end user. `tenant` sets `Caller.Tenant`. `scope` (a string with spaces, or a list) sets `Caller.Scopes`. A token with another `alg`, a bad signature, or no `exp` or an old `exp` gives an anonymous caller. |
| `KERNEL_JWT_ISSUER` | Older. If set, the `iss` of the token must be the same. |
| `KERNEL_USER_TOKEN` | Older. One shared token that means "an end user". Use JWT or API keys instead. |
| `KERNEL_FLAGS_FILE` | Keeps the feature flags in this JSON file, so they stay after a restart. For one kernel process only. |
| `KERNEL_POLICY_FILE` | A policy file that makes operations stricter. See [Policy file](/reference/admin-api/#policy-file). |
| `MARIADB_DSN` | Uses MariaDB or MySQL storage in place of Postgres, for example `user:pass@tcp(127.0.0.1:3306)/`. Set only one of `DATABASE_URL` and `MARIADB_DSN`. It has the same key-value store, a database for each feature, migrations and request transactions. It has no role for each feature and no durable outbox. |
| `REDIS_URL` / `VALKEY_URL` | The cache. The kernel accepts `redis://`, `rediss://`, `valkey://` and `valkeys://` URLs. Valkey uses the same adapter. Set only one. |
| `KERNEL_ADMIN_TOKENS_FILE` | A JSON file of admin tokens with scopes. See [Operations](/reference/separate-process/#operations-limits-breakers-health-metrics-traces-and-audit). `KERNEL_ADMIN_TOKEN` still works and has all scopes. |
| `KERNEL_AUDIT_LOG` | Adds admin actions (flag changes, policy reloads, refused attempts) to this file as JSON lines. |
| `KERNEL_RATE_LIMIT` | A limit for each operation and caller. `50:100` means 50 requests each second, with bursts of 100. |
| `KERNEL_RATE_LIMIT_OPS` | Limits for specified operations: `echo.say=5:10;wallet.pay=1:2`. |
| `KERNEL_CIRCUIT_BREAKER` | Circuit breakers are on by default. `off` turns them off. `KERNEL_BREAKER_COOLDOWN` (default `30s`) sets how long a circuit stays open. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Sends traces to an OTLP/HTTP collector, for example `http://localhost:4318`. `OTEL_SERVICE_NAME` sets the service name (default `kernel`). |
| `KERNEL_DRAIN_DELAY` | At shutdown, `/readyz` answers 503 for this time before the server closes. The default is `5s`. |
| `SQLITE_DIR` | Uses SQLite storage: one file for each feature in this directory. Good for tests, laptops and small edge installations. Set only one storage. |
| `MONGODB_URI` | Uses MongoDB storage (key-value only; `InTx` needs a replica set), for example `mongodb://host:27017/?replicaSet=rs0`. Set only one storage. |
| `NATS_URL` | Sends events through NATS JetStream, for example `nats://host:4222`. The server must run with `-js`. Set only one broker. |
| `STREAMS_URL` | Sends events through Redis or Valkey Streams (`redis://` or `valkey://`). Set only one broker. |
| `RABBITMQ_URL` | Sends events through RabbitMQ, for example `amqp://user:pass@host:5672/`. Set only one broker. |
| `KAFKA_BROKERS` | Sends events through Kafka or Redpanda: `host1:9092,host2:9092`. Set only one broker. |
| `KERNEL_EVENT_GROUP` | The consumer group for broker events. The default is `kernel`. Kernels in one group share the work. A different group gets its own copy of each event. |
| `DATABASE_URL` | Uses Postgres storage and the outbox. The feature flags are then in Postgres (`kernel.flags`), unless you set `KERNEL_FLAGS_FILE`. |

## Sign-in

The stock binary reads its sign-in rules from the YAML file in `KERNEL_AUTH_CONFIG`. A project from `kernelctl new project` does the same. To add an identity provider, an API key or a gateway, change the file. You do not change code.

To check a file before you deploy it:

```sh
kernelctl auth check auth.yaml           # as the kernel does at startup, with the secrets
kernelctl auth check --no-env auth.yaml  # on a computer that does not have the secrets
```

An example with all provider types:

```yaml
providers:                      # the kernel tries them in this order
  - name: idp                   # shows in logs and metrics
    jwt:
      algorithm: RS256          # HS256, RS256 or ES256; a token with another algorithm is refused
      jwks_url: https://login.example.com/.well-known/jwks.json
      issuer: https://login.example.com
      audience: shop            # optional: must be in the aud of the token
      claims: {subject: sub, tenant: tenant, scopes: scope, role: role}   # these are the defaults
      operator_role: operator   # a role (string or list) that makes the caller an operator
  - name: partners
    api_key:
      header: X-Api-Key         # the default
      keys_file: api-keys.yaml  # relative to this file
  - name: gateway
    trusted_header:
      header: X-Authenticated-User
      tenant_header: X-Authenticated-Tenant   # optional
      scopes_header: X-Authenticated-Scopes   # optional, names with spaces between them
      from_cidrs: [10.0.0.0/8]
  - name: legacy
    bearer_token:
      token_env: KERNEL_USER_TOKEN   # one shared token; use API keys instead
```

How the kernel decides:

- **The first provider that recognises the credential decides. Its answer is final.** If that provider refuses the credential, the caller is anonymous. The next provider never tries it. Thus a forged token cannot get through a weaker check.
- A provider recognises a request by the shape of its credential:
  - `jwt`: a JWT. If the provider has an `issuer`, only JWTs from that issuer.
  - `api_key` and `trusted_header`: a header that is present.
  - `bearer_token`: a bearer token that is not a JWT.
- **No credential means anonymous.** It is not an error. `Public` operations still work. Other operations answer 401.
- **The kernel reads the file strictly.** These problems stop the kernel at startup:
  - an unknown field, or a field under the wrong provider
  - a missing secret, or a secret that is too short
  - a bad keys file

The provider types:

- **`jwt`**
  - HS256 reads its secret from the environment variable in `secret_env`. The secret must have 32 bytes or more. The secret is never in the file.
  - RS256 and ES256 get public keys from `jwks_url`. The URL must use https, except on localhost.
  - The kernel gets the keys at startup and again after each `jwks_refresh` (default 1h). It does this in the background.
  - A token with an unknown key id is refused. It also starts a refresh, but not more than one in each `jwks_min_refresh` (default 5m). Thus the kernel finds new keys quickly, but bad tokens cannot overload the identity provider.
  - A token must name its key id (`kid`). The kernel never uses keys that a token names itself (`jku`, `jwk`, `x5u`).
  - A token must have `exp`. The kernel checks `nbf` if it is present, and `iss` if you set `issuer`.
  - If you have more than one `jwt` provider, each one needs its own `issuer`.
- **`api_key`**
  - The keys file contains SHA-256 hashes. It never contains the keys:

    ```yaml
    keys:
      - name: acme-prod                 # shows in logs; it is not secret
        sha256: 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08
        subject: partner:acme
        tenant: acme                    # optional
        scopes: [catalog:read]          # optional
        operator: false                 # optional
    ```

  - To make a hash, run `printf %s "$KEY" | shasum -a 256`. [Guide 2, Step 6](/guides/two-features/#step-6-set-up-sign-in) shows the full procedure.
  - To add or remove keys without a restart, edit the file, then send `SIGHUP` to the kernel. If the new file has an error, the kernel keeps the old keys and logs the error.
- **`trusted_header`**
  - Use it for a gateway that signed the user in before.
  - The headers count only on connections from `from_cidrs`. The kernel uses the address of the connection. It never reads `X-Forwarded-For`.
  - The kernel removes these headers from all other requests.
  - The caller is always an end user, never an operator.

  > **WARNING:** If a client can get to the kernel without the gateway, do not use `trusted_header`. Use a `jwt` provider with a token that the gateway signs.

- **`bearer_token`**
  - One shared token, sent as `Authorization: Bearer`. The token must have 16 characters or more.
  - It is only for tokens that are not JWTs.
  - You can have only one `bearer_token` provider. A second one would never get a request.

The older variables still work when `KERNEL_AUTH_CONFIG` is not set:

- `KERNEL_JWT_SECRET` and `KERNEL_JWT_ISSUER` become a `jwt` provider with the name `jwt`.
- `KERNEL_USER_TOKEN` becomes a `bearer_token` provider with the name `user-token`.
- If you set the file and an older variable, the kernel does not start.

Logs and metrics:

- At startup, the kernel logs the names of the providers. It never logs secrets.
- The kernel logs each refused credential at debug level, with the provider and the reason. It never logs the credential.
- `GET /metrics` counts the results in `kernel_auth_requests_total{provider,result}`. `result` is `accepted`, `rejected`, or `none` (no provider recognised the request).
- Set an alert for a fast increase in `rejected`.

Cost of each request, measured on one core of a laptop:

| Provider | Time |
| --- | --- |
| HS256 | approximately 1.2 µs |
| RS256 | approximately 29 µs |
| ES256 | approximately 56 µs |
| API key or gateway header | approximately 0.1 µs |
| No credential | approximately 0.06 µs |

To use the sign-in config in your own `main`, see the example at the start of this section.
