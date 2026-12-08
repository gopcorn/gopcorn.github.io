---
title: "11. Prepare for production"
weight: 11
type: docs
---

In this chapter, you add rate limits and tracing. Then you look at the other protections that the project server already has: timeouts, limits, circuit breakers, health checks, metrics and a graceful shutdown.

## Step 1: Add rate limits and tracing

1. In `cmd/server/main.go`, add the import:

   ```go
   "github.com/gopcorn/kernel/adapters/otel"
   ```

2. Add this code immediately before the line `k := kernel.New(opts...)`:

   ```go
   // Rate limits for calls over HTTP. Each caller can call each operation
   // 20 times each second, with bursts of 40. orders.place is slower.
   opts = append(opts, kernel.WithRateLimits(kernel.RateLimits{
   	Default: kernel.Rule{PerSecond: 20, Burst: 40},
   	Ops:     map[string]kernel.Rule{"orders.place": {PerSecond: 1, Burst: 5}},
   }))
   // Traces go to an OpenTelemetry collector, for example Jaeger.
   if endpoint := os.Getenv("OTEL_ENDPOINT"); endpoint != "" {
   	tracer, flush, err := otel.Setup(ctx, "shop", endpoint, true)
   	must(err)
   	defer flush(context.Background())
   	opts = append(opts, kernel.WithTracer(tracer))
   }
   ```

3. Update the module file:

   ```sh
   go mod tidy
   ```

## Step 2: Start Jaeger

Jaeger receives traces and shows them. Start it next to the other services:

```sh
docker run -d --name shop-jaeger -p 16686:16686 -p 4318:4318 jaegertracing/jaeger:2.11.0
```

## Step 3: Run it

1. Start the server with `OTEL_ENDPOINT`:

   ```sh
   export OTEL_ENDPOINT=localhost:4318
   go run ./cmd/server
   ```

2. Send 7 orders quickly:

   ```sh
   for i in 1 2 3 4 5 6 7; do
     curl -s -o /dev/null -w '%{http_code} ' -XPOST localhost:8080/v1/orders/place \
       -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: rl-$i-$RANDOM" -d '{"product":"book"}'
   done
   # 200 200 200 409 409 429 429
   ```

   Result: after a burst of 5 calls, the kernel answers 429 `rate_limited` with a `Retry-After` header. The handler does not run. (The 409 answers come from the wallet: the balance is too low.)

3. Read the metrics with the `ops` token:

   ```sh
   curl -s -H "Authorization: Bearer $OPS" localhost:8080/metrics | grep -E '^kernel_requests_total\{feature="orders"'
   ```

   ```text
   kernel_requests_total{feature="orders",op="place",status="200"} 3
   kernel_requests_total{feature="orders",op="place",status="409"} 2
   kernel_requests_total{feature="orders",op="place",status="429"} 3
   ```

4. Open Jaeger at `http://localhost:16686` and select the service `shop`. A trace of `orders.place` contains the child spans `catalog.get` and `wallet.debit`. Thus one trace follows a full request through all features.

## What the server already does

The project server from chapter 1 already sets these options:

| Protection | Option in `main.go` | What it does |
| --- | --- | --- |
| Timeout | `kernel.WithTimeout(5 * time.Second)` | A handler that runs longer gets 504 `timeout`. The kernel cancels its context. |
| Requests in flight | `kernel.WithMaxInFlight(500)` | Above 500 requests at the same time, the kernel answers 503 `overloaded` immediately, in place of a queue without end. |
| Circuit breakers | `kernel.WithCircuitBreaker(kernel.CircuitBreaker{})` | Each feature has a circuit. It opens when 10 or more of the last 20 calls ran and half or more failed with 5xx. For 30 seconds, calls get 503 `circuit_open` immediately. Then one test call goes through. Only 5xx answers count. One broken feature does not affect the others. |
| Panics | Always on | A panic in a handler gives 500 `internal`. The process continues. |
| Graceful shutdown | `k.Drain()` and `srv.Shutdown` | On SIGTERM, `/readyz` answers 503, then the running requests finish (15 seconds at most). |
| Readiness | `kernel.WithReadinessCheck` (chapters 5 and 6) | `GET /readyz` answers 503 during startup, during a drain, and when Postgres or Redis does not answer. |

## The complete server

This is `cmd/server/main.go` at the end of this chapter:

```go
// cmd/server/main.go

// Command server runs the kernel with this project's features.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"log"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"github.com/gopcorn/kernel/adapters/broker"
	"github.com/gopcorn/kernel/adapters/kafka"
	"github.com/gopcorn/kernel/adapters/otel"
	"github.com/gopcorn/kernel/adapters/postgres"
	"github.com/gopcorn/kernel/adapters/redis"
	"github.com/gopcorn/kernel/kernel"
	"github.com/gopcorn/kernel/kernel/auth"

	"github.com/acme/shop/features/hello"
	"github.com/acme/shop/features/catalog"
	"github.com/acme/shop/features/wallet"
	"github.com/acme/shop/features/orders"
	"github.com/acme/shop/features/notifier"
	"github.com/acme/shop/features/payments"
	// kernelctl:imports
)

func main() {
	token := os.Getenv("KERNEL_ADMIN_TOKEN")
	if len(token) < 16 {
		log.Fatal("set KERNEL_ADMIN_TOKEN to a secret of at least 16 characters")
	}
	opts := []kernel.Option{
		kernel.WithAdminToken(token),
		kernel.WithTimeout(5 * time.Second),
		kernel.WithMaxInFlight(500),
		kernel.WithCircuitBreaker(kernel.CircuitBreaker{}),
	}
	// Sign-in comes from a config file (see auth.example.yaml), so adding an
	// identity provider, an API key or a gateway needs no code change here.
	if path := os.Getenv("KERNEL_AUTH_CONFIG"); path != "" {
		chain := loadSignIn(path)
		opts = append(opts, kernel.WithAuthenticate(chain.Authenticate), kernel.WithMetrics(chain),
			kernel.WithProtectedHeaders(chain.CredentialHeaders()...)) // no feature can read a key
	} else {
		log.Print("KERNEL_AUTH_CONFIG is not set: everyone is anonymous, so only Public operations work")
	}
	// More admin tokens, each with its own name and scopes.
	if path := os.Getenv("KERNEL_ADMIN_TOKENS_FILE"); path != "" {
		opts = append(opts, kernel.WithAdminTokens(loadAdminTokens(path)...))
	}
	// A policy file makes operations stricter without a code change.
	if path := os.Getenv("KERNEL_POLICY_FILE"); path != "" {
		opts = append(opts, kernel.WithPolicyFile(path))
	}
	if path := os.Getenv("KERNEL_FLAGS_FILE"); path != "" {
		opts = append(opts, kernel.WithFlagStore(kernel.NewFileFlags(path)))
	}
	// Postgres keeps the data of each feature in its own schema, and the
	// on/off switches in the table kernel.flags.
	ctx := context.Background()
	var outbox *postgres.Outbox
	if url := os.Getenv("DATABASE_URL"); url != "" {
		pool, err := postgres.Open(ctx, url, 10)
		must(err)
		defer pool.Close()
		store := postgres.New(pool)
		flags := postgres.NewFlags(store)
		must(flags.Setup(ctx))
		// The outbox keeps each event in Postgres, in the same transaction
		// as the data of the request, until it is delivered.
		must(store.SetupOutbox(ctx))
		outbox = postgres.NewOutbox(store, slog.Default())
		opts = append(opts,
			kernel.WithStorage(store),
			kernel.WithBus(outbox),
			kernel.WithFlagStore(flags),
			kernel.WithReadinessCheck("postgres", func(ctx context.Context) error { return pool.Ping(ctx) }),
		)
	}
	// Redis keeps the cache. Without it, the cache is in memory.
	if url := os.Getenv("REDIS_URL"); url != "" {
		rdb, err := redis.Open(url)
		must(err)
		defer rdb.Close()
		opts = append(opts,
			kernel.WithCache(redis.New(rdb)),
			kernel.WithReadinessCheck("redis", func(ctx context.Context) error { return rdb.Ping(ctx).Err() }),
		)
	}
	// Kafka carries the events. The outbox gives each event to Kafka, and
	// keeps it until Kafka confirms it.
	if outbox != nil {
		if brokers := os.Getenv("KAFKA_BROKERS"); brokers != "" {
			b, err := kafka.Open(ctx, strings.Split(brokers, ","), slog.Default())
			must(err)
			defer b.Close()
			bus := broker.NewBus(ctx, outbox, b, broker.Options{Group: "shop", Log: slog.Default()})
			outbox.SetSink(bus.Relay)
			opts = append(opts, kernel.WithBus(bus))
		}
		go outbox.Run(ctx, time.Second)
	}
	// Rate limits for calls over HTTP. Each caller can call each operation
	// 20 times each second, with bursts of 40. orders.place is slower.
	opts = append(opts, kernel.WithRateLimits(kernel.RateLimits{
		Default: kernel.Rule{PerSecond: 20, Burst: 40},
		Ops:     map[string]kernel.Rule{"orders.place": {PerSecond: 1, Burst: 5}},
	}))
	// Traces go to an OpenTelemetry collector, for example Jaeger.
	if endpoint := os.Getenv("OTEL_ENDPOINT"); endpoint != "" {
		tracer, flush, err := otel.Setup(ctx, "shop", endpoint, true)
		must(err)
		defer flush(context.Background())
		opts = append(opts, kernel.WithTracer(tracer))
	}
	k := kernel.New(opts...)

	must(k.Use(hello.Feature{}))
	must(k.Use(catalog.Feature{}))
	must(k.Use(wallet.Feature{}))
	must(k.Use(orders.Feature{}))
	must(k.Use(notifier.Feature{}))
	must(k.Use(payments.Feature{}))
	// kernelctl:features
	must(k.Start())

	addr := os.Getenv("ADDR")
	if addr == "" {
		addr = ":8080"
	}
	srv := k.Server(addr)
	go func() {
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Fatal(err)
		}
	}()
	log.Printf("listening on %s", addr)

	stop, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()
	<-stop.Done()
	k.Drain() // /readyz now says "not ready"; let running requests finish
	ctx, done := context.WithTimeout(context.Background(), 15*time.Second)
	defer done()
	_ = srv.Shutdown(ctx)
}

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

func must(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

// loadSignIn builds the sign-in chain from a config file. A mistake in it
// stops the server rather than letting callers in. SIGHUP re-reads API keys.
func loadSignIn(path string) *auth.Chain {
	cfg, err := auth.LoadFile(path)
	must(err)
	chain, err := auth.New(cfg)
	must(err)
	chain.Start(context.Background()) // fetches JWKS keys, then keeps them fresh
	log.Printf("sign-in providers: %v", chain.Names())
	hup := make(chan os.Signal, 1)
	signal.Notify(hup, syscall.SIGHUP)
	go func() {
		for range hup {
			if err := chain.Reload(); err != nil {
				log.Printf("sign-in reload failed, old keys kept: %v", err)
			}
		}
	}()
	return chain
}
```

## All options

### Health

- `GET /healthz` answers 200 when the process serves requests. It checks nothing else. Use it as a liveness probe.
- `GET /readyz` answers 200 `{"status":"ready"}` when the kernel is ready. Use it as a readiness probe. Add your own checks with `kernel.WithReadinessCheck(name, func)`.

### Metrics

`GET /metrics` needs an admin token with the scope `metrics`. It has these metrics in the Prometheus format:

| Metric | Meaning |
| --- | --- |
| `kernel_requests_total{feature,op,status}` | Calls, by answer status. |
| `kernel_request_duration_seconds` | A histogram of the handler time. |
| `kernel_in_flight` | Requests that run now. |
| `kernel_circuit_state{feature}` | 0 closed, 1 open, 2 half open. |
| `kernel_auth_requests_total{provider,result}` | Sign-in results (chapter 4). |

### Rate limits

- The caller is the signed-in subject. When nobody is signed in, it is the address of the connection. Behind a proxy, that is the address of the proxy. Then limit by user, or put the limiter in the proxy.
- `RateLimits.PerTenant` is one limit for each tenant, across all operations. All users of the tenant share it. `RateLimits.Tenants` has exceptions for named tenants.
- Calls between features have no limit.

### Circuit breaker settings

`kernel.CircuitBreaker` has `Window` (default 20), `MinRequests` (default 10), `FailureRatio` (default 0.5) and `Cooldown` (default 30 s). To turn breakers off, remove the option.

### Tracing

- An incoming `traceparent` header continues the trace of the caller.
- `otel.Setup(ctx, service, endpoint, insecure)` sends traces over OTLP/HTTP to `host:port`. Use `insecure` only on a private network.
- To use your own tracer provider, use `otel.New(tracerProvider, propagator)`.

### Other options

| Option | Default | Purpose |
| --- | --- | --- |
| `kernel.WithMaxBody(n)` | 1 MiB | The largest request body. A larger body gets 413 `too_large`. |
| `kernel.WithLogger(l)` | `slog.Default()` | The logger. Each line has the request ID. For JSON logs, use `slog.New(slog.NewJSONHandler(os.Stdout, nil))`. |
| `kernel.WithMetrics(sources...)` | none | More lines for `/metrics`. |

### Request IDs

Send `X-Request-ID` (64 characters or fewer) to find the log lines of a request. If you do not send one, the kernel makes one. Each response has it.
