---
title: "15. Put the kernel in your program"
weight: 15
type: docs
---

The first 14 chapters used the ready-made kernel and a features process. This chapter shows the other way: the kernel is a Go package, and you build it in your own program, with your features inside.

## When to use it

Use the embedded kernel only when the settings of the ready-made kernel cannot give you what you need:

| You need | Why the ready-made kernel cannot do it |
| --- | --- |
| Your own sign-in code, for example a lookup in a legacy session table | The ready-made kernel has the sign-in providers of the config file only. In your own program, give `kernel.WithAuthenticate` a function. |
| A storage adapter, a cache or a broker that is not in the `adapters` module | The ready-made kernel has the adapters that the `adapters` module has. |
| Your own audit sink, tracer or readiness checks | The ready-made kernel has the settings in the [list](/reference/separate-process/#all-settings-of-the-ready-made-kernel). |
| One binary to deploy | The embedded kernel is one file. |
| Typed calls between features that must be in different packages of one program, with no socket | Typed calls also work in a features process. This is a weak reason. |

If none of these apply, stay with the default layout. A new kernel version is then a new binary, and your code does not change.

## What changes

The features do not change. A feature imports only the `sdk`, so the same feature runs in both layouts. These things change:

| | Default layout | Embedded kernel |
| --- | --- | --- |
| The program | `cmd/features`, with `client.Run` | `cmd/server`, with `kernel.New` |
| The list of features is in | The call to `client.Run` | `k.Use(feature)` calls |
| Settings | Environment variables of the `kernel` binary | Go options, for example `kernel.WithStorage` |
| Modules that you import | `sdk` and `client` | `sdk`, `kernel` and, for storage, `adapters` |
| The database password is in | The kernel only | Your program |

## Step 1: Make an embedded project

```sh
kernelctl new project --embedded github.com/gopcorn/examples/shop
cd shop
APP_ADMIN_TOKEN=change-me-please-0123 go run ./cmd/server
```

The program in `cmd/server` reads its own admin token from `APP_ADMIN_TOKEN`. To control it with `kernelctl`, set `KERNELCTL_TOKEN` to the same value.

`kernelctl new feature` works in this layout too. It adds `must(k.Use(catalog.Feature{}))` to `cmd/server/main.go`.

To move an existing project from the default layout to the embedded one, or the opposite, you change only the program in `cmd/`. Copy the list of features.

## Step 2: Set up the kernel in Go

This is `cmd/server/main.go` for the shop at the end of chapter 11. It does what the settings of the ready-made kernel did. It sets up Postgres, Redis, Kafka with the outbox, the admin tokens file, the policy file, rate limits and tracing.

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

	"github.com/gopcorn/examples/shop/features/hello"
	"github.com/gopcorn/examples/shop/features/catalog"
	"github.com/gopcorn/examples/shop/features/wallet"
	"github.com/gopcorn/examples/shop/features/orders"
	"github.com/gopcorn/examples/shop/features/notifier"
	"github.com/gopcorn/examples/shop/features/payments"
	// kernelctl:imports
)

func main() {
	token := os.Getenv("APP_ADMIN_TOKEN")
	if len(token) < 16 {
		log.Fatal("set APP_ADMIN_TOKEN to a secret of at least 16 characters")
	}
	opts := []kernel.Option{
		kernel.WithAdminTokens(kernel.AdminToken{Name: "admin", Token: token, Scopes: []string{"*"}}),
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
		Default: kernel.RateRule{PerSecond: 20, Burst: 40},
		Ops:     map[string]kernel.RateRule{"orders.place": {PerSecond: 1, Burst: 5}},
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

Important points in this code:

- `kernel.New(opts...)` makes the kernel. Each `kernel.With...` option is one of the settings that you made with environment variables. The [quick reference](/reference/quick-reference/#kernel-options) lists them with their chapters.
- `k.Use(feature)` loads a feature. Load all features before `k.Start()`. `k.Start()` calls `Provide` and `Init` on each feature and seals the kernel.
- `k.Server(addr)` gives an `http.Server`. `k.Drain()` makes `/readyz` answer 503 before the shutdown.
- Only this file imports the `kernel` and `adapters` modules. The features do not.

## Step 3: Use what the embedded kernel can do

- **Your own sign-in.** `kernel.WithAuthenticate(func(r *http.Request) sdk.Caller)` replaces the config. If you cannot verify the request, return `sdk.Caller{}` (anonymous). You can also use the `kernel/auth` package to read a config file and add your own check next to it.
- **Typed calls between all features** of the program (chapter 7).
- **SQL and transactions.** On Postgres, the kernel opens one transaction for each request and shares it with all features that the request calls. This is a difference from a features process, where `InTx` is one transaction for the time of the call.
- **Registration.** A feature package can call `sdk.Register(Feature{})` in `init`. Then a blank import in your `main` is enough, and `k.Start()` loads the registered features in name order.

## Use both

You can copy `cmd/kernel` from the kernel repository as the base of your own program. It is the ready-made kernel with all settings. Add `k.Use` calls for features that must run inside it, for example a feature that needs your own authenticator. The same program still accepts a features process on its socket.
