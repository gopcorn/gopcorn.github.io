---
title: "Run features in a separate process"
weight: 8
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

You can run the kernel and your features as two binaries. They talk over a Unix domain socket (gRPC, mode 0600). The kernel checks the peer credentials.

The features process:

```go
package main

import (
	"context"
	"os"
	"os/signal"
	"syscall"

	"github.com/gopcorn/kernel/client"
	"github.com/you/hello"
)

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	err := client.Run(ctx, client.Config{
		KernelSocket: "/run/kernel/kernel.sock",
		OwnSocket:    "/run/kernel/features.sock",
	}, hello.Feature{})
	if err != nil {
		os.Exit(1)
	}
}
```

The kernel process:

```sh
./kernel -addr :8080 -socket /run/kernel/kernel.sock -expect 1 -wait 30s
```

The kernel waits until `-expect` features connect, then it starts. A feature in a separate process can use all that an in-process feature can use. These are the differences:

- `Store`, `Keys`/`Key`, `Cache`, `Bus` and `Schema` go through the kernel. The kernel uses the scope of the feature: its own schema or database and its own key prefix. The data stays in the database of the kernel. The features process has no database credentials.
- `Store.InTx` is one transaction on the kernel for the time of the call. Each `Get`, `Put` or `Delete` call is a separate transaction. None of them join the request transaction of the kernel.
- `h.Store().(sdk.SQL)` is **not** available, because rows cannot go across the socket. A feature that needs its own SQL tables must run in the kernel process.
- `Subscribe` handlers run in the features process. The kernel sends the events to them over the socket. If a handler returns an error, the bus tries again.
- Declare `Keys`, `Schema` and `Subscribe` in `Init`. The feature sends them to the kernel when it connects, before the kernel starts.
- Sign-in, scopes, built-in guards and the policy file run in the kernel. `Custom` guards run in the features process.
- When the features process connects, the kernel tells it which checks it enforces. If an operation uses `Requires`, `Headers` or `Guards` and the kernel does not enforce them, the features process does not start. Upgrade the kernel.
- A call from one feature to another never carries the headers of the original HTTP request.

To try it with the example feature:

```sh
./kernel -socket /tmp/k.sock &
go run ./client/example -socket /tmp/k.sock -own /tmp/f.sock &
curl -X POST localhost:8080/v1/echo/say -d 'hi'
```

## Operations: limits, breakers, health, metrics, traces and audit

**Rate limiting.** `KERNEL_RATE_LIMIT` (or `kernel.WithRateLimits`) limits HTTP requests. It uses a token bucket for each caller and operation.

- The caller is the signed-in subject. When nobody is signed in, the caller is the remote address. Behind a proxy, that address is the address of the proxy. In that case, limit by user, or put the limiter in the proxy.
- Above the limit, the answer is `429 rate_limited` with `Retry-After`. The handler does not run.
- Calls between features have no limit.

**Circuit breakers.** Each feature has a circuit.

- The circuit opens when 10 or more of the last 20 calls ran and half or more of them failed with status 500 or higher.
- An open circuit stays open for 30 seconds. During that time, calls get `503 circuit_open` immediately, with `Retry-After`.
- Then the kernel lets one test call through. If it succeeds, the circuit closes. If it fails, the circuit opens again.
- Only 5xx answers count. A feature that returns 4xx never opens its circuit.
- Each feature has its own circuit. One broken feature does not affect other features. To change the settings, use `kernel.WithCircuitBreaker`.

**Health.**

- `GET /healthz` shows that the process serves requests. It checks nothing else.
- `GET /readyz` shows that the kernel is ready. It answers 503 during startup, during drain, and when a dependency check fails. The stock binary checks Postgres or MariaDB, and the cache. To add your own checks, use `kernel.WithReadinessCheck`.

**Graceful shutdown.** On SIGTERM, the stock binary calls `Drain`. Then `/readyz` answers 503. The binary waits for `KERNEL_DRAIN_DELAY`, then lets running requests finish, for 15 seconds at most.

**Metrics.** `GET /metrics` needs an admin token with the `metrics` scope. It uses the Prometheus text format:

- `kernel_requests_total{feature,op,status}`
- `kernel_request_duration_seconds` (histogram)
- `kernel_in_flight`
- `kernel_circuit_state{feature}`
- `kernel_auth_requests_total{provider,result}`, with a sign-in config

`GET /admin/metrics` gives the same data as JSON.

**Tracing.** Set `OTEL_EXPORTER_OTLP_ENDPOINT`. Then each operation call becomes an OpenTelemetry span `feature.op`.

- A call from one feature to another is a child span. Thus one trace follows a full request.
- An incoming `traceparent` header continues the trace of the caller.
- In code: `kernel.WithTracer(otel.New(tracerProvider, nil))` from `adapters/otel`.

**Admin tokens with scopes, and the audit log.** Put the tokens in a JSON file (`KERNEL_ADMIN_TOKENS_FILE`). Each token must have 16 characters or more:

```json
[
  {"name": "ops",    "token": "a-long-random-token-1", "scopes": ["read", "metrics", "flags:write"]},
  {"name": "viewer", "token": "a-long-random-token-2", "scopes": ["read"]},
  {"name": "echo-owner", "token": "a-long-random-token-3", "scopes": ["flags:write:echo"]}
]
```

| Admin scope | Lets the token |
| --- | --- |
| `*` | Do all admin actions. |
| `read` | List features, and read the catalog and the policy. |
| `metrics` | Read the metrics. |
| `flags:write` | Switch any feature on or off. |
| `flags:write:<feature>` | Switch one feature on or off. |
| `policy:write` | Reload the policy file. |

- An unknown token gets 401. A known token without the scope gets 403.
- The kernel writes each flag change, each policy reload and each refused admin request to the audit log. The log is `KERNEL_AUDIT_LOG`, or the normal log with `audit=true`.
- Each audit entry tells who did the action. It uses the name of the token, never the token.
- The entry also has the action, the feature, the old and new values, the request ID and the remote address.
