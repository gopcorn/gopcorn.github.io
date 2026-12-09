---
title: "14. Quick reference"
weight: 14
type: docs
---

The most used parts of the kernel on one page.

## The sdk

```go
type Feature interface {
	Name() string
	Init(h Host) error
}

type Host interface {
	Handle(op Op)
	Call(ctx context.Context, feature, op, key string, body []byte) (Response, error)
	Store() Store
	Cache() Cache
	Bus() Bus
	Log() *slog.Logger
	Schema(s Schema)
	Keys(spaces ...KeySpace)
	Key(space string) KeyHandle
}

type Op struct {
	Name     string
	Access   Access   // Public | User | Admin | Internal
	Requires []string // scopes the caller must hold; User or Admin only
	Headers  []string // request headers the handler may read
	Guards   []Guard  // HMACSHA256, StaticKey, AllowIPs, Custom
	Request  any      // example value, for the catalog
	Response any      // example value, for the catalog
	Handle   Handler
}

type Handler func(ctx context.Context, req Request) Response
```

| Helper | Use |
| --- | --- |
| `sdk.JSON(fn)` | A typed handler: decodes, calls `Validate()`, calls `fn`, encodes. |
| `sdk.Err(status, code, msg)` | An error with a status, from a handler. |
| `sdk.Fail(status, code, msg)` | An error `Response`. |
| `sdk.GetJSON[T](ctx, tx, key)`, `sdk.PutJSON(ctx, tx, key, v)` | JSON values in the store. |
| `sdk.ErrNotFound` | A missing key. |
| `sdk.CallJSON[Req, Resp](ctx, h, feature, op, key, in)` | A call to another feature. |
| `sdk.Provide[T]`, `sdk.Require[T]` | Typed services between features in the same process (the same features process, or the embedded kernel). |
| `sdk.Scopes(...)`, `sdk.ParseScopes(s)` | A set of scopes. |
| `sdk.Register(f)` | Registers a feature for `k.Start()`. |
| `sdk.Secret(name)` | The name of an environment variable that holds a secret. |

Optional methods of a feature: `Version() string` (shown in `kernelctl features`) and `Provide(h Host) error` (typed services).

## HTTP

- Each operation is `POST /v1/{feature}/{op}`. The kernel gives the body and the `Idempotency-Key` header to the feature without changes.
- Errors are JSON: `{"error":{"code":"...","message":"..."}}`.
- Send `X-Request-ID` to find the log lines of a request. Each response has it.

## Status codes

| Status | Code | Cause |
| --- | --- | --- |
| 400 | `bad_request` | The body is not valid JSON (`sdk.JSON`). |
| 401 | `unauthorized` | The operation needs a signed-in caller. |
| 401 | `guard_failed` | A guard refused the request. |
| 403 | `forbidden` | The access level does not let the caller in, or the operation has no access level. |
| 403 | `missing_scope` | A required scope is missing. The message names it. |
| 404 | `unknown_feature`, `unknown_op` | The feature or operation does not exist, or an outside caller called an `Internal` operation. |
| 413 | `too_large` | The body is larger than `KERNEL_MAX_BODY` (`WithMaxBody`). |
| 422 | `invalid_request` | `Validate()` returned an error (`sdk.JSON`). |
| 429 | `rate_limited` | Too many requests. See `Retry-After`. |
| 500 | `internal` | The handler failed or panicked. The details are in the log. |
| 503 | `feature_disabled` | The feature is off, for this tenant or user. |
| 503 | `overloaded` | More requests in flight than `KERNEL_MAX_IN_FLIGHT` (`WithMaxInFlight`). |
| 503 | `circuit_open` | The circuit of the feature is open. See `Retry-After`. |
| 504 | `timeout` | The handler ran longer than the timeout (`KERNEL_TIMEOUT`, `WithTimeout`). |

## Settings of the ready-made kernel

Chapter 12 lists every flag and environment variable of the `kernel` binary. The most used:

| Setting | Chapter |
| --- | --- |
| `KERNEL_ADMIN_TOKEN`, `KERNEL_ADMIN_TOKENS_FILE` | 1, 10 |
| `KERNEL_AUTH_CONFIG` | 4 |
| `DATABASE_URL`, `MARIADB_DSN`, `SQLITE_DIR`, `MONGODB_URI` | 5 |
| `REDIS_URL`, `VALKEY_URL` | 6 |
| `KAFKA_BROKERS`, `RABBITMQ_URL`, `NATS_URL`, `STREAMS_URL` | 8 |
| `PAYMENTS_WEBHOOK_SECRET` (any secret that a guard names) | 9 |
| `KERNEL_POLICY_FILE`, `KERNEL_AUDIT_LOG` | 10 |
| `KERNEL_RATE_LIMIT`, `KERNEL_RATE_LIMIT_OPS`, `KERNEL_TIMEOUT`, `KERNEL_MAX_IN_FLIGHT`, `OTEL_EXPORTER_OTLP_ENDPOINT` | 11 |

## Kernel options (embedded kernel)

These are the options of `kernel.New` in an [embedded kernel](/reference/embedded/).

| Option | Chapter |
| --- | --- |
| `WithAdminToken(t)`, `WithAdminTokens(tokens...)` | 1, 10 |
| `WithAuthenticate(f)`, `WithProtectedHeaders(h...)`, `WithMetrics(s...)` | 4 |
| `WithStorage(s)`, `WithFlagStore(s)`, `WithReadinessCheck(name, f)` | 5 |
| `WithCache(c)` | 6 |
| `WithBus(b)` | 8 |
| `WithPolicyFile(path)`, `WithAuditSink(s)` | 10 |
| `WithTimeout(d)`, `WithMaxBody(n)`, `WithMaxInFlight(n)`, `WithCircuitBreaker(c)`, `WithRateLimits(r)`, `WithTracer(t)`, `WithLogger(l)` | 11 |

## kernelctl

```text
kernelctl new project <module-path> [dir]   make a project (features process + ready-made kernel)
        --embedded                          put the kernel in your program (cmd/server)
kernelctl new feature <name>                add features/<name> and list it in cmd/features/main.go
kernelctl dev [--kernel <path>] [--addr :8080]   start the kernel and the features process
kernelctl auth check [--no-env] <file>      check a sign-in config
kernelctl features                          list features, state, rollout and tenant switches
kernelctl features on|off <name>            switch a feature for all callers
kernelctl features percent <name> <0-100>   roll a feature out to a share of users
kernelctl features tenant <name> <tenant> on|off|clear
kernelctl ops [feature]                     operations with access, scopes, guards and policy
kernelctl policy show                       the policy in force
kernelctl policy reload                     read the policy file again
kernelctl version
```

`kernelctl features`, `ops`, `policy` and `auth` read `KERNEL_ADMIN_TOKEN` and `KERNEL_URL` (default `http://127.0.0.1:8080`). `kernelctl dev` reads `kernel.env`.

## Develop the kernel

```sh
git clone https://github.com/gopcorn/kernel.git && cd kernel
make init                                        # makes go.work
make vet test
make isolation MODPATH=github.com/gopcorn/kernel # sdk imports nothing, kernel imports only sdk
make dev-up                                      # Postgres and Valkey; PROFILES="kafka rabbitmq nats mariadb mongo" for more
```

Commit messages use Conventional Commits with the module as the scope, for example `feat(sdk): add Request type`.
