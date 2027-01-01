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
| `sdk.InSQL(ctx, store, fn)` | Run `fn` in a transaction that can run SQL. A storage without SQL gives 501 `no_sql`. In a features process, cast `uuid` and `jsonb` columns to text: [the data is wrong without a cast](/guides/sqlc-and-orm/#read-this-first-uuid-and-jsonb). |
| `sdk.StatusError(status, msg)` | An error from an HTTP status only. The code comes from the status text: `http.StatusNotFound` gives `not_found`. |
| `sdk.StatusCode(status)` | The code for an HTTP status, for example `too_many_requests`. |
| `sdk.Fail(status, code, msg)` | An error `Response`. An empty `code` comes from the status, as for `sdk.StatusError`. |
| `sdk.GetJSON[T](ctx, tx, key)`, `sdk.PutJSON(ctx, tx, key, v)` | JSON values in the store. |
| `sdk.ErrNotFound` | A missing key. |
| `sdk.CallJSON[Req, Resp](ctx, h, feature, op, key, in)` | A call to another feature. |
| `sdk.Provide[T]`, `sdk.Require[T]` | Typed services between features in the same process (the same features process, or the embedded kernel). |
| `sdk.Scopes(...)`, `sdk.ParseScopes(s)` | A set of scopes. |
| `sdk.Register(f)` | Registers a feature for `k.Start()`. |
| `sdk.Secret(name)` | The name of an environment variable that holds a secret. |

Optional methods of a feature: `Version() string` (shown in `kernelctl features`) and `Provide(h Host) error` (typed services).

## Layout of a feature

| File | What it holds |
| --- | --- |
| `<feature>.go` | `Feature`, `Name`, `Version` and `Init`. `Init` only calls `h.Handle(xxxOp(h))` for each operation. |
| `model.go` | Types, store keys and the functions that more than one operation uses, for example `loadBalance`. A function takes an `sdk.Tx`, so it works on the store and inside `InTx`. |
| `<operation>.go` | One operation: its request type, its `Validate` method and `func xxxOp(h sdk.Host) sdk.Op`. |
| `contracts.go` | Optional. The types of the requests and answers of other features that this feature calls. |
| `<feature>_test.go` | The tests of the feature. |

A feature with one or two small operations can stay in one file, as in chapter 2. Splitting from the start, as the guides do, costs little. Split it at the latest when a file is hard to read or when two operations repeat the same code. All the files are in one package, so no import changes when you move code.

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
| `KERNEL_ADMIN_TOKENS_FILE` | 1, 10 |
| `KERNEL_ENV` (`development` or `production`) | 11, 12 |
| `KERNEL_AUTH_CONFIG` | 4 |
| `DATABASE_URL`, `MARIADB_DSN`, `SQLITE_DIR`, `MONGODB_URI` | 5 |
| `REDIS_URL`, `VALKEY_URL` | 6 |
| `KAFKA_BROKERS`, `RABBITMQ_URL`, `NATS_URL`, `STREAMS_URL` | 8 |
| `PAYMENTS_WEBHOOK_SECRET` (any secret that a guard names) | 9 |
| `KERNEL_POLICY_FILE`, `KERNEL_AUDIT_LOG` | 10 |
| `KERNEL_ALERTS_FILE`, `KERNEL_ALERT_WEBHOOK` | [Admin API](/operate/admin-api/) |
| `KERNEL_RATE_LIMIT`, `KERNEL_RATE_LIMIT_OPS`, `KERNEL_TIMEOUT`, `KERNEL_MAX_IN_FLIGHT`, `OTEL_EXPORTER_OTLP_ENDPOINT` | 11 |
| `KERNEL_LOG_OUTPUT`, `KERNEL_LOG_FILE`, `KERNEL_LOG_BUFFER` | 16 |

## Kernel options (embedded kernel)

These are the options of `kernel.New` in an [embedded kernel](/reference/embedded/).

| Option | Chapter |
| --- | --- |
| `WithAdminTokens(tokens...)` | 1, 10 |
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
kernelctl dev [--kernel <path>] [--addr :8080] [--no-watch]   start the kernel and the features process; restart the features process when the code changes
kernelctl auth check [--no-env] <file>      check a sign-in config
kernelctl features                          list features, state, rollout and tenant switches
kernelctl features on|off <name>            switch a feature for all callers
kernelctl features percent <name> <0-100>   roll a feature out to a share of users
kernelctl features tenant <name> <tenant> on|off|clear
kernelctl ops [feature]                     operations with access, scopes, guards and policy
kernelctl policy show                       the policy in force
kernelctl policy reload                     read the policy file again
kernelctl config check|print|diff <file>    check, show or compare a kernel config file
kernelctl build --config <file> [--seal] [--without <names>]
                                            build the kernel with the config compiled in
kernelctl runners list                      state of every runner
kernelctl workflows list|show|signal|terminate   workflows of the kernel's own engine
kernelctl new feature|workflow ...          add a feature, or a workflow to a feature
kernelctl version
```

`kernelctl features`, `ops`, `policy`, `runners` and `workflows` send the token in `KERNELCTL_TOKEN` to the kernel at `KERNEL_URL` (default `http://127.0.0.1:8080`). `kernelctl dev` reads `kernel.env`.

## Config, runners and workflows

| You want | Use | Chapter |
| --- | --- | --- |
| Settings for a feature | `h.Config(&cfg)`, the file section `features.<name>`, and `sdk.SecretString` for secrets | [16](/reference/configure/) |
| Settings for the kernel in a file | `kernel.yaml` with the sections `log`, `metrics`, `runners`, `temporal` and `settings`. Use `-config` or `KERNEL_CONFIG` to name the file. | [16](/reference/configure/) |
| The file inside the program | `kernelctl build --config kernel.yaml` | [16](/reference/configure/) |
| A log file with rotation | `log.output: file`, `log.file.path`, `max_size_mb`, `max_backups`, `compress` | [16](/reference/configure/) |
| Metrics | `GET /metrics` with a token that has the scope `metrics` | [16](/reference/configure/) |
| Work that runs for the life of the process | A method `Run(ctx) error`, `sdk.Every`, `sdk.Fatal` and `sdk.Ready` | [17](/reference/runners/) |
| One instance of a runner for the cluster | `RunnerSpec{Exclusive: true}`. The kernel holds the lock. `client.Config.Locker` is optional. | [17](/reference/runners/) |
| A long process | `h.Workflow(sdk.Workflow{...})`, `w.Call`, `w.Sleep`, `w.WaitSignal` and `h.Workflows().Start` | [18](/reference/workflows/) |
| A workflow in a features process | `client.Config.Workflows = temporal.New(cfg, nil)` | [18](/reference/workflows/) |
| A smaller kernel | `kernelctl build --without kafka,mongodb,...` | [Config](/operate/config/) |

## Develop the kernel

```sh
git clone https://github.com/gopcorn/kernel.git && cd kernel
make init                                        # makes go.work
make vet test
make isolation MODPATH=github.com/gopcorn/kernel # sdk imports nothing, kernel imports only sdk
make dev-up                                      # Postgres and Valkey; PROFILES="kafka rabbitmq nats mariadb mongo" for more
```

Commit messages use Conventional Commits with the module as the scope, for example `feat(sdk): add Request type`.
