---
title: "Guide 3: a project with services"
weight: 3
type: docs
---


In this guide, three features talk to each other only through the kernel. They use Postgres, Redis and Kafka, but they do not import any of them.

```
                    client
                      |
                      v  HTTP (:8080)
        +------------------------------+
        |            kernel            |---- Postgres (store, outbox)
        |  auth, limits, flags, audit  |---- Redis    (cache)
        +------------------------------+---- Kafka    (events)
            ^        ^        ^
            | Unix socket (gRPC)
        +------------------------------+
        |        features process      |
        |  wallet   orders   notifier  |
        +------------------------------+
```

The features process has no database passwords and no broker addresses. It asks the kernel to store, cache and publish. The kernel has the credentials. The kernel gives each feature its own scope: its own schema or database, and its own cache key prefix.

| Feature | What it does | What it uses |
| --- | --- | --- |
| `wallet` | Keeps the balances. `credit` is for staff. `debit` is `Internal`, so only other features can call it. | Store |
| `orders` | Takes an order. It charges the wallet, saves the order, puts the latest order of the user in the cache and publishes `order.placed`. | Store, cache (Redis), bus (Kafka), a call to `wallet` |
| `notifier` | Reacts to `order.placed`. No client calls it. | Bus, store |

**Before you start:** do Guide 2. This guide uses the sign-in files from Guide 2, Step 6.

## Step 1: Write the features

1. Make the notifier, and remove the tests that the earlier steps made. The new wallet replaces the wallet of Guide 2, so its old test does not apply:

   ```sh
   kernelctl new feature notifier
   rm features/notifier/notifier_test.go features/wallet/wallet_test.go
   ```

2. Make the files. Each feature has the layout of [Guide 1](/guides/one-feature/). It has a file for the feature. It has `model.go` for the types and the code that its operations share. It has one file for each operation. The imports use the path `github.com/gopcorn/examples/shop/features/...`.

The wallet has `wallet.go`, `model.go`, `credit.go` and `debit.go`. `credit` and `debit` both read a balance, so `model.go` has `loadBalance`. `DebitReq` and `DebitResp` start with a capital letter, because `orders` uses them as the contract of the call.

`features/wallet/wallet.go`:

```go
// Package wallet keeps balances. Its debit operation is Internal: only other
// features can call it. An outside caller cannot.
package wallet

import "github.com/gopcorn/kernel/sdk"

type Feature struct{}

func (Feature) Name() string { return "wallet" }

func (Feature) Init(h sdk.Host) error {
	h.Handle(creditOp(h))
	h.Handle(debitOp(h))
	return nil
}
```

`features/wallet/model.go`:

```go
package wallet

import (
	"context"
	"errors"

	"github.com/gopcorn/kernel/sdk"
)

type balance struct {
	Amount int64 `json:"amount"`
}

func balanceKey(user string) string { return "bal:" + user }

// loadBalance returns the balance of a user. A user without a balance has 0.
// "credit" and "debit" both need it. tx can be the store or a transaction.
func loadBalance(ctx context.Context, tx sdk.Tx, user string) (balance, error) {
	b, err := sdk.GetJSON[balance](ctx, tx, balanceKey(user))
	if errors.Is(err, sdk.ErrNotFound) {
		return balance{}, nil
	}
	return b, err
}
```

`features/wallet/credit.go`:

```go
package wallet

import (
	"context"

	"github.com/gopcorn/kernel/sdk"
)

type creditReq struct {
	User   string `json:"user"`
	Amount int64  `json:"amount"`
}

func creditOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:   "credit",
		Access: sdk.Admin, // staff add money to a wallet
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in creditReq) (balance, error) {
			var out balance
			err := h.Store().InTx(ctx, func(tx sdk.Tx) error {
				b, err := loadBalance(ctx, tx, in.User)
				if err != nil {
					return err
				}
				b.Amount += in.Amount
				out = b
				return sdk.PutJSON(ctx, tx, balanceKey(in.User), b)
			})
			return out, err
		}),
	}
}
```

`features/wallet/debit.go`:

```go
package wallet

import (
	"context"

	"github.com/gopcorn/kernel/sdk"
)

// DebitReq and DebitResp are exported: other features use them as the
// contract of the "debit" operation.
type DebitReq struct {
	User   string `json:"user"`
	Amount int64  `json:"amount"`
}

type DebitResp struct {
	Left int64 `json:"left"`
}

func debitOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:   "debit",
		Access: sdk.Internal,
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in DebitReq) (DebitResp, error) {
			var out DebitResp
			err := h.Store().InTx(ctx, func(tx sdk.Tx) error {
				b, err := loadBalance(ctx, tx, in.User)
				if err != nil {
					return err
				}
				if b.Amount < in.Amount {
					return sdk.Err(409, "insufficient_funds", "balance too low")
				}
				b.Amount -= in.Amount
				out = DebitResp{Left: b.Amount}
				return sdk.PutJSON(ctx, tx, balanceKey(in.User), b)
			})
			return out, err
		}),
	}
}
```

The orders feature has `orders.go`, `model.go`, `place.go` and `recent.go`. It calls the wallet with `sdk.CallJSON`. The call goes back through the kernel, so flags, timeouts, limits and the circuit breaker apply to it. The key `"debit:"+in.ID` goes to the wallet as the idempotency key of the call.

> **NOTE:** This wallet does not use the idempotency key. A real wallet must store the key with the debit and ignore repeats.

`features/orders/orders.go`:

```go
// Package orders takes an order. It charges the wallet, saves the order,
// keeps it in the cache and publishes it on the bus.
package orders

import (
	"time"

	"github.com/gopcorn/kernel/sdk"
)

type Feature struct{}

func (Feature) Name() string { return "orders" }

func (Feature) Init(h sdk.Host) error {
	h.Keys(sdk.KeySpace{Name: "recent", TTL: 10 * time.Minute}) // in Redis when the kernel has REDIS_URL

	h.Handle(placeOp(h))
	h.Handle(recentOp(h))
	return nil
}
```

`features/orders/model.go`:

```go
package orders

type PlaceReq struct {
	ID    string `json:"id"`
	Item  string `json:"item"`
	Price int64  `json:"price"`
}

type Order struct {
	ID    string `json:"id"`
	User  string `json:"user"`
	Item  string `json:"item"`
	Price int64  `json:"price"`
}
```

`features/orders/place.go`:

```go
package orders

import (
	"context"
	"encoding/json"

	"github.com/gopcorn/examples/shop/features/wallet"
	"github.com/gopcorn/kernel/sdk"
)

func placeOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:   "place",
		Access: sdk.User,
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in PlaceReq) (Order, error) {
			if in.ID == "" || in.Price <= 0 {
				return Order{}, sdk.Err(400, "bad_request", "id and a positive price are required")
			}
			// A call to another feature, through the kernel. Flags, timeouts,
			// limits and the circuit breaker apply to it.
			if _, err := sdk.CallJSON[wallet.DebitReq, wallet.DebitResp](ctx, h,
				"wallet", "debit", "debit:"+in.ID, wallet.DebitReq{User: r.Caller.Subject, Amount: in.Price}); err != nil {
				return Order{}, err
			}
			o := Order{ID: in.ID, User: r.Caller.Subject, Item: in.Item, Price: in.Price}
			if err := h.Store().InTx(ctx, func(tx sdk.Tx) error {
				return sdk.PutJSON(ctx, tx, "order:"+o.ID, o)
			}); err != nil {
				return Order{}, err
			}
			body, _ := json.Marshal(o)
			_ = h.Key("recent").Set(ctx, o.User, body)
			if err := h.Bus().Publish(ctx, sdk.Event{Topic: "order.placed", Payload: body}); err != nil {
				return Order{}, err
			}
			return o, nil
		}),
	}
}
```

`features/orders/recent.go`:

```go
package orders

import (
	"context"

	"github.com/gopcorn/kernel/sdk"
)

func recentOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:   "recent",
		Access: sdk.User,
		Handle: func(ctx context.Context, r sdk.Request) sdk.Response {
			v, ok, err := h.Key("recent").Get(ctx, r.Caller.Subject)
			if err != nil {
				return sdk.Fail(500, "internal", err.Error())
			}
			if !ok {
				return sdk.Fail(404, "not_found", "no recent order")
			}
			return sdk.Response{Status: 200, Body: v}
		},
	}
}
```

The notifier has `notifier.go` and `subscribe.go`. It has no operation, so it has no `model.go`.

`features/notifier/notifier.go`:

```go
// Package notifier reacts to events. It never calls another feature.
package notifier

import "github.com/gopcorn/kernel/sdk"

type Feature struct{}

func (Feature) Name() string { return "notifier" }

func (Feature) Init(h sdk.Host) error {
	h.Bus().Subscribe("order.placed", onOrderPlaced(h))
	return nil
}
```

`features/notifier/subscribe.go`:

```go
package notifier

import (
	"context"
	"encoding/json"

	"github.com/gopcorn/examples/shop/features/orders"
	"github.com/gopcorn/kernel/sdk"
)

// onOrderPlaced handles the event order.placed. Delivery is at least once.
// The order ID makes a second run do nothing.
func onOrderPlaced(h sdk.Host) sdk.EventHandler {
	return func(ctx context.Context, e sdk.Event) error {
		var o orders.Order
		if err := json.Unmarshal(e.Payload, &o); err != nil {
			return nil // a bad event can never succeed, so do not retry it
		}
		return h.Store().Put(ctx, "sent:"+o.ID, []byte(o.User))
	}
}
```

## Step 2: The features process

`kernelctl new feature` adds each feature to `cmd/features/main.go`. The file looks like this:

```go
package main

import (
	"context"
	"log"
	"os"
	"os/signal"
	"syscall"

	"github.com/gopcorn/examples/shop/features/notifier"
	"github.com/gopcorn/examples/shop/features/orders"
	"github.com/gopcorn/examples/shop/features/wallet"
	"github.com/gopcorn/kernel/client"
)

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	err := client.Run(ctx, client.Config{
		KernelSocket: os.Getenv("KERNEL_SOCKET"),
		OwnSocket:    os.Getenv("FEATURES_SOCKET"),
	},
		wallet.Feature{},
		orders.Feature{},
		notifier.Feature{},
	)
	if err != nil {
		log.Fatal(err)
	}
}
```

## Step 3: Run the kernel with your services

The ready-made kernel reads all of its settings from the environment. Postgres is the default for production. With Postgres, events go through the outbox. See [section 6](/reference/postgres/).

1. Start the services. To start them on your computer, run `make dev-up` in a checkout of the kernel repository. The command shows the variables to export. Or use your own services.

2. Copy `auth.yaml` and `api-keys.yaml` from Guide 2 into the project directory.

3. Put the settings in `kernel.env`. These values are for the services of `make dev-up PROFILES=kafka`. For your own services, use your own values:

   ```sh
   DATABASE_URL=postgres://postgres:dev@127.0.0.1:5432/postgres?sslmode=disable   # store, migrations, outbox
   VALKEY_URL=valkey://127.0.0.1:6379                                              # cache (or REDIS_URL)
   KAFKA_BROKERS=127.0.0.1:9092                                                    # events (or RABBITMQ_URL, NATS_URL)
   KERNEL_AUTH_CONFIG=auth.yaml                                                    # sign-in from Guide 2
   ```

4. Start the kernel and the features process:

   ```sh
   kernelctl dev
   ```

   Result: `GET /readyz` answers 200 after the three features connect. The kernel waits for all features of the features process. It needs no count.

In production, you start the two programs yourself. Start the kernel first:

```sh
./kernel -addr :8080 -socket /run/kernel/kernel.sock &
KERNEL_SOCKET=/run/kernel/kernel.sock FEATURES_SOCKET=/run/kernel/features.sock ./features
```

> **NOTE:** If the kernel restarts, the features process joins it again by itself, in a few seconds. You do not restart it.

## Step 4: Use it

Use the keys from Guide 2. The staff key is an operator, so it can call `wallet.credit`, which needs `Admin`.

```sh
# Staff add money to the wallet of Alice.
curl -XPOST localhost:8080/v1/wallet/credit -H "X-Api-Key: $STAFF_KEY" -d '{"user":"alice","amount":20}'

# Alice orders. The kernel charges her wallet, stores the order, caches it and publishes the event.
curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" \
     -d '{"id":"o1","item":"book","price":5}'
curl -XPOST localhost:8080/v1/orders/recent -H "X-Api-Key: $ALICE_KEY"

# An outside caller cannot call an Internal operation.
curl -XPOST localhost:8080/v1/wallet/debit -H "X-Api-Key: $ALICE_KEY" -d '{}'    # 404 unknown_op
```

An order with too little money returns `409 insufficient_funds` from the wallet.

## What the kernel guarantees

| Situation | What happens |
| --- | --- |
| The wallet is off | `place` fails with `503 feature_disabled` from the wallet. `place` saves nothing. |
| The wallet fails again and again | Its circuit opens (`503 circuit_open`), so orders stops its wait for the wallet. The circuit closes after the cooldown. |
| Kafka is down when an order arrives | The event waits in the Postgres outbox. It goes out when Kafka is available again. Without Postgres the kernel does not start with a broker, unless you set `KERNEL_EVENTS=at-most-once`. |
| `notifier` gets the same event two times | Delivery is at least once. Its handler writes a key from the order ID, so a second run changes nothing. |
| `notifier` fails on an event again and again | The kernel tries the event again, with a longer pause each time. Then it moves the event to `order.placed.dlq`. |
| A client sends too many `place` calls | Set `KERNEL_RATE_LIMIT_OPS=orders.place=5:10`. Callers above that limit get `429 rate_limited`. |

## Limits of a features process

> **WARNING:** In a features process, do not read a `uuid` or `jsonb` column without a cast. Your code gets wrong data, and there is no error. Cast the column to text in the query: `id::text`, `meta::text`. See [sqlc and an ORM](/guides/sqlc-and-orm/#read-this-first-uuid-and-jsonb).

- Features in different processes call each other with `sdk.CallJSON` or `h.Call`. Typed calls (`sdk.Provide` and `sdk.Require`) work between features in the same features process.
- SQL (`sdk.InSQL`) runs on the kernel, on the connection of the transaction. One query returns 10,000 rows or fewer. Use `LIMIT` for more.
- To call a third-party API, for example a payment provider, use your own HTTP client in the feature. Use the `ctx` of the handler for the timeout. Only the store, cache and bus go through the kernel.

## Watch and control it

```sh
export KERNELCTL_TOKEN=change-me-please-0123
kernelctl features                           # state of wallet, orders and notifier
kernelctl features percent orders 10         # give orders to 10% of users
kernelctl features tenant orders acme off    # switch orders off for one tenant
curl -H "Authorization: Bearer $KERNELCTL_TOKEN" localhost:8080/metrics   # Prometheus
curl localhost:8080/readyz                   # 200 after the features connect
```

Next:

- [Section 8](/reference/separate-process/) tells more about the socket.
- [Section 6](/reference/postgres/) tells about Postgres migrations and the brokers.
- [Operations](/reference/production/) tells about limits, metrics and tracing.
