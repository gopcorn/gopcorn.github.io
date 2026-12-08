---
title: "SDK and status codes"
weight: 11
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

## `sdk` essentials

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
	Guards   []Guard  // checks on the request itself: HMACSHA256, StaticKey, AllowIPs, Custom
	Request  any      // sample value, for the catalog
	Response any      // sample value, for the catalog
	Handle   Handler
}

type Handler func(ctx context.Context, req Request) Response
```

Helpers: `sdk.Scopes`, `sdk.ParseScopes`, `sdk.JSON`, `sdk.CallJSON`, `sdk.GetJSON`, `sdk.PutJSON`, `sdk.Err`, `sdk.Fail`, `sdk.Register`, `sdk.Provide`, `sdk.Require`, `sdk.ErrNotFound`.

## Status codes

| Status | Code | Cause |
| --- | --- | --- |
| 401 | `unauthorized` | The operation needs a signed-in caller. |
| 401 | `guard_failed` | A guard refused the request: a bad signature, key or address. |
| 403 | `forbidden` | The caller is signed in, but the access level does not let them in. Or the operation has no access level. |
| 403 | `missing_scope` | The access level lets the caller in, but a required scope is missing. |
| 404 | `unknown_feature` / `unknown_op` | The feature or operation does not exist. Or an outside caller called an `Internal` operation. |
| 413 | `too_large` | The body is larger than `WithMaxBody`. |
| 429 | `rate_limited` | The caller sent too many requests. |
| 500 | `internal` | The handler or a guard panicked. The details are in the log, not in the response. |
| 503 | `feature_disabled` / `overloaded` / `circuit_open` | The feature is switched off, or the kernel is above `WithMaxInFlight`, or the circuit of the feature is open. |
| 504 | `timeout` | The handler ran longer than `WithTimeout`. |

## Develop the kernel

```sh
make init                                        # makes go.work (git ignores it)
make vet test
make isolation MODPATH=github.com/gopcorn/kernel
```

The modules require each other at the version `v0.0.0`. That version works only inside a workspace. If Go tries to download `sdk@v0.0.0` when it builds a module with third-party dependencies, add replace lines to your local `go.work`:

```sh
for m in sdk kernel proto adapters conformance client; do
  go work edit -replace github.com/gopcorn/kernel/$m@v0.0.0=./$m
done
```

The Postgres integration tests need a database:

```sh
export TEST_DATABASE_URL=postgres://postgres:pw@localhost:5432/postgres
(cd adapters && go test -race -tags integration ./...)
```

Commit messages use Conventional Commits with the module as the scope, for example `feat(sdk): add Request type`. Never commit `go.work`, `go.work.sum` or a token.
