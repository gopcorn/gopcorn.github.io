---
title: "7. Make features call each other"
weight: 7
type: docs
---

In this chapter, you add two features. `wallet` keeps the balance of each user. `orders` takes an order: it gets the price from `catalog` and takes the money from `wallet`.

```
POST /v1/orders/place -> kernel -> orders --catalog.get--> kernel -> catalog
                                         --wallet.debit--> kernel -> wallet
```

`orders` does not import `catalog` or `wallet`. It calls them through the kernel, with JSON. Thus each feature can change, be switched off or move to another process without a change to the others.

## Step 1: Make the two features

```sh
kernelctl new feature wallet
kernelctl new feature orders
rm features/wallet/wallet_test.go features/orders/orders_test.go
```

## Step 2: Write the wallet

The wallet has three operations, one for each access level that is not `Public`:

| Operation | Access | Who calls it |
| --- | --- | --- |
| `balance` | `User` | A user reads their own balance. |
| `credit` | `Admin` and the scope `wallet:credit` | Staff add money. |
| `debit` | `Internal` | Only other features. An outside caller gets 404, as if the operation does not exist. |

Each feature has `<feature>.go` for the wiring, `model.go` for the shared code, and one file for each operation, as in chapter 3. The three operations of the wallet all read and write a balance, so `model.go` has `loadBalance` and `saveBalance`. You write that code one time.

Replace the contents of `features/wallet/wallet.go`:

```go
// Package wallet keeps one balance for each user, in cents.
package wallet

import "github.com/gopcorn/kernel/sdk"

// Feature is what the kernel loads.
type Feature struct{}

func (Feature) Name() string    { return "wallet" }
func (Feature) Version() string { return "0.1.0" }

func (Feature) Init(h sdk.Host) error {
	h.Handle(balanceOp(h))
	h.Handle(creditOp(h))
	h.Handle(debitOp(h))
	return nil
}
```

Make `features/wallet/model.go`:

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

func balanceKey(user string) string { return "balance:" + user }

// loadBalance returns the balance of a user. A user without a balance has 0.
// All three operations need this, so it is written one time. tx can be the
// store or a transaction.
func loadBalance(ctx context.Context, tx sdk.Tx, user string) (balance, error) {
	b, err := sdk.GetJSON[balance](ctx, tx, balanceKey(user))
	if errors.Is(err, sdk.ErrNotFound) {
		return balance{}, nil
	}
	return b, err
}

// saveBalance writes the balance of a user.
func saveBalance(ctx context.Context, tx sdk.Tx, user string, b balance) error {
	return sdk.PutJSON(ctx, tx, balanceKey(user), b)
}
```

Make `features/wallet/balance.go`:

```go
package wallet

import (
	"context"

	"github.com/gopcorn/kernel/sdk"
)

// balanceOp: a signed-in user reads their own balance.
func balanceOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:     "balance",
		Access:   sdk.User,
		Response: balance{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, _ struct{}) (balance, error) {
			return loadBalance(ctx, h.Store(), r.Caller.Subject)
		}),
	}
}
```

Make `features/wallet/credit.go`:

```go
package wallet

import (
	"context"
	"errors"

	"github.com/gopcorn/kernel/sdk"
)

type creditReq struct {
	User   string `json:"user"`
	Amount int64  `json:"amount"`
}

func (r *creditReq) Validate() error {
	if r.User == "" || r.Amount <= 0 {
		return errors.New("user and a positive amount are required")
	}
	return nil
}

// creditOp: staff add money to the wallet of a user.
func creditOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:     "credit",
		Access:   sdk.Admin,
		Requires: []string{"wallet:credit"},
		Request:  creditReq{},
		Response: balance{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in creditReq) (balance, error) {
			var out balance
			err := h.Store().InTx(ctx, func(tx sdk.Tx) error {
				b, err := loadBalance(ctx, tx, in.User)
				if err != nil {
					return err
				}
				b.Amount += in.Amount
				out = b
				return saveBalance(ctx, tx, in.User, b)
			})
			return out, err
		}),
	}
}
```

Make `features/wallet/debit.go`:

```go
package wallet

import (
	"context"
	"errors"

	"github.com/gopcorn/kernel/sdk"
)

type debitReq struct {
	User   string `json:"user"`
	Amount int64  `json:"amount"`
}

func debitKey(key string) string { return "debit:" + key }

// debitOp: only other features can call it. An outside caller gets 404.
// The idempotency key makes a repeated debit do nothing.
func debitOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:     "debit",
		Access:   sdk.Internal,
		Request:  debitReq{},
		Response: balance{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in debitReq) (balance, error) {
			if r.Key == "" {
				return balance{}, sdk.Err(422, "invalid_request", "a debit needs an idempotency key")
			}
			var out balance
			err := h.Store().InTx(ctx, func(tx sdk.Tx) error {
				// Did a debit with this key happen before? Then return its result.
				done, err := sdk.GetJSON[balance](ctx, tx, debitKey(r.Key))
				if err == nil {
					out = done
					return nil
				}
				if !errors.Is(err, sdk.ErrNotFound) {
					return err
				}
				b, err := loadBalance(ctx, tx, in.User)
				if err != nil {
					return err
				}
				if b.Amount < in.Amount {
					return sdk.Err(409, "insufficient_funds", "the balance is too low")
				}
				b.Amount -= in.Amount
				out = b
				if err := saveBalance(ctx, tx, in.User, b); err != nil {
					return err
				}
				return sdk.PutJSON(ctx, tx, debitKey(r.Key), b)
			})
			return out, err
		}),
	}
}
```

**Idempotency.** A network can fail after the wallet took the money and before the caller got the answer. Then the caller sends the debit again. `r.Key` is the idempotency key of the call. The wallet stores the result of each debit under its key. A second debit with the same key returns the first result and takes no money.

## Step 3: Write the orders feature

`orders` has two operations and a few types that belong to other features. Thus it has `orders.go`, `model.go`, `contracts.go` and one file for each operation. The types of the other features have their own file, `contracts.go`, so you see in one place what `orders` expects from them.

Replace the contents of `features/orders/orders.go`:

```go
// Package orders takes orders. It gets the price from the catalog and
// charges the wallet. It does not import either feature: it sends JSON
// through the kernel.
package orders

import "github.com/gopcorn/kernel/sdk"

// Feature is what the kernel loads.
type Feature struct{}

func (Feature) Name() string    { return "orders" }
func (Feature) Version() string { return "0.1.0" }

func (Feature) Init(h sdk.Host) error {
	h.Handle(placeOp(h))
	h.Handle(mineOp(h))
	return nil
}
```

Make `features/orders/model.go`:

```go
package orders

import (
	"context"
	"errors"

	"github.com/gopcorn/kernel/sdk"
)

// Order is one order. Its ID is the idempotency key of the request.
type Order struct {
	ID      string `json:"id"`
	User    string `json:"user"`
	Product string `json:"product"`
	Price   int64  `json:"price"`
}

func orderKey(id string) string  { return "order:" + id }
func userKey(user string) string { return "user:" + user }

// userOrderIDs returns the IDs of the orders of a user, oldest first. A user
// without orders gives an empty list. "place" and "mine" both need it.
func userOrderIDs(ctx context.Context, tx sdk.Tx, user string) ([]string, error) {
	ids, err := sdk.GetJSON[[]string](ctx, tx, userKey(user))
	if errors.Is(err, sdk.ErrNotFound) {
		return nil, nil
	}
	return ids, err
}
```

Make `features/orders/contracts.go`:

```go
package orders

// These types have the same JSON as the requests and answers of the other
// features. They are the only thing that orders knows about them. They are
// the contract between the features, so they have their own file.

type product struct {
	Price int64 `json:"price"`
}

type productReq struct {
	ID string `json:"id"`
}

type debitReq struct {
	User   string `json:"user"`
	Amount int64  `json:"amount"`
}
```

Make `features/orders/place.go`:

```go
package orders

import (
	"context"
	"errors"

	"github.com/gopcorn/kernel/sdk"
)

type placeReq struct {
	Product string `json:"product"`
}

func (r *placeReq) Validate() error {
	if r.Product == "" {
		return errors.New("product is required")
	}
	return nil
}

func placeOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:     "place",
		Access:   sdk.User,
		Request:  placeReq{},
		Response: Order{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in placeReq) (Order, error) {
			if r.Key == "" {
				return Order{}, sdk.Err(422, "invalid_request", "send an Idempotency-Key header")
			}
			user := r.Caller.Subject

			// The same key again? Then return the first order. Do not charge again.
			if o, err := sdk.GetJSON[Order](ctx, h.Store(), orderKey(r.Key)); err == nil {
				if o.User != user {
					return Order{}, sdk.Err(409, "key_in_use", "use a new Idempotency-Key")
				}
				return o, nil
			}

			// 1. Get the price from the catalog.
			p, err := sdk.CallJSON[productReq, product](ctx, h, "catalog", "get", "", productReq{ID: in.Product})
			if err != nil {
				return Order{}, err
			}
			// 2. Charge the wallet. The key makes a repeated debit do nothing.
			if _, err := sdk.CallJSON[debitReq, struct{}](ctx, h, "wallet", "debit", "order:"+r.Key,
				debitReq{User: user, Amount: p.Price}); err != nil {
				return Order{}, err
			}
			// 3. Save the order, and add it to the list of the user.
			o := Order{ID: r.Key, User: user, Product: in.Product, Price: p.Price}
			err = h.Store().InTx(ctx, func(tx sdk.Tx) error {
				ids, err := userOrderIDs(ctx, tx, user)
				if err != nil {
					return err
				}
				if err := sdk.PutJSON(ctx, tx, orderKey(o.ID), o); err != nil {
					return err
				}
				return sdk.PutJSON(ctx, tx, userKey(user), append(ids, o.ID))
			})
			return o, err
		}),
	}
}
```

Make `features/orders/mine.go`:

```go
package orders

import (
	"context"

	"github.com/gopcorn/kernel/sdk"
)

type listResp struct {
	Orders []Order `json:"orders"`
}

func mineOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:     "mine",
		Access:   sdk.User,
		Response: listResp{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, _ struct{}) (listResp, error) {
			out := listResp{Orders: []Order{}}
			ids, err := userOrderIDs(ctx, h.Store(), r.Caller.Subject)
			if err != nil {
				return out, err
			}
			for _, id := range ids {
				o, err := sdk.GetJSON[Order](ctx, h.Store(), orderKey(id))
				if err != nil {
					return out, err
				}
				out.Orders = append(out.Orders, o)
			}
			return out, nil
		}),
	}
}
```

Important points in this code:

- `sdk.CallJSON[Req, Resp](ctx, h, feature, op, key, in)` calls another feature through the kernel. The kernel does its checks again: the switch of the feature, the timeout, the circuit breaker. It skips the access level and the scopes, because `orders` checked its own caller.
- An error from the called feature comes back with its status. For example, `409 insufficient_funds` from the wallet goes to the caller of `place` without a change.
- The client sends an `Idempotency-Key` header. `orders` uses it as the order ID. If the client sends the same order again, it gets the first order. The wallet does not take the money again.
- `orders` declares its own small types (`product`, `debitReq`) with the same JSON as the other features. These types are the contract between the features. They are in `contracts.go`.

## Step 4: Test the features together

Make the directory `shoptest` and the file `shoptest/shop_test.go`:

```go
// Package shoptest tests the features of the shop together, in one kernel.
package shoptest

import (
	"context"
	"testing"
	"time"

	"github.com/gopcorn/examples/shop/features/catalog"
	"github.com/gopcorn/examples/shop/features/orders"
	"github.com/gopcorn/examples/shop/features/wallet"
	"github.com/gopcorn/kernel/kernel"
	"github.com/gopcorn/kernel/sdk"
)

var (
	alice = sdk.Caller{Kind: sdk.EndUser, Subject: "alice"}
	staff = sdk.Caller{Kind: sdk.Operator, Subject: "staff-1", Scopes: sdk.Scopes("catalog:write", "wallet:credit")}
)

func TestOrderCharges(t *testing.T) {
	k := kernel.New(kernel.WithTimeout(time.Second))
	for _, f := range []sdk.Feature{catalog.Feature{}, wallet.Feature{}, orders.Feature{}} {
		if err := k.Use(f); err != nil {
			t.Fatal(err)
		}
	}
	if err := k.Start(); err != nil {
		t.Fatal(err)
	}
	call := func(feature, op, key, body string, c sdk.Caller) int {
		r := k.Dispatch(context.Background(), sdk.Request{Feature: feature, Op: op, Key: key, Body: []byte(body), Caller: c})
		return r.Status
	}

	must := func(got, want int, what string) {
		t.Helper()
		if got != want {
			t.Fatalf("%s: got %d, want %d", what, got, want)
		}
	}
	must(call("catalog", "add", "", `{"id":"book","name":"A book","price":1200}`, staff), 200, "add a product")
	must(call("orders", "place", "k1", `{"product":"book"}`, alice), 409, "order with an empty wallet")
	must(call("wallet", "credit", "", `{"user":"alice","amount":2000}`, staff), 200, "credit")
	must(call("orders", "place", "k2", `{"product":"book"}`, alice), 200, "order")
	must(call("orders", "place", "k2", `{"product":"book"}`, alice), 200, "the same order again")
	must(call("wallet", "debit", "x", `{"user":"alice","amount":1}`, alice), 404, "an outside call to an Internal op")

	r := k.Dispatch(context.Background(), sdk.Request{Feature: "wallet", Op: "balance", Caller: alice})
	if string(r.Body) != `{"amount":800}` {
		t.Fatalf("balance: %s, want 800: the repeated order must not charge again", r.Body)
	}
}
```

```sh
go test -race ./...
```

## Step 5: Give staff the new scope

Staff need the scope `wallet:credit`. In `api-keys.yaml`, change the scopes of `staff`:

```yaml
    scopes: [catalog:write, wallet:credit]
```

## Step 6: Run it

1. Start the kernel and the features process. If `kernelctl dev` runs, send `SIGHUP` to the kernel instead (`kill -HUP $(pgrep -x kernel)`): it reads the keys file again.

   ```sh
   kernelctl dev
   ```

2. Add money, then order:

   ```sh
   curl -XPOST localhost:8080/v1/wallet/credit -H "X-Api-Key: $STAFF_KEY" -d '{"user":"alice","amount":5000}'
   # 200 {"amount":5000}

   # No Idempotency-Key header:
   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -d '{"product":"book"}'
   # 422 {"error":{"code":"invalid_request","message":"send an Idempotency-Key header"}}

   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: order-0001" -d '{"product":"book"}'
   # 200 {"id":"order-0001","user":"alice","product":"book","price":1200}

   # The same order again: the same answer, and no second charge.
   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: order-0001" -d '{"product":"book"}'
   # 200 {"id":"order-0001","user":"alice","product":"book","price":1200}

   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: order-0002" -d '{"product":"car"}'
   # 404 {"error":{"code":"not_found","message":"no product with this id"}}

   curl -XPOST localhost:8080/v1/wallet/balance -H "X-Api-Key: $ALICE_KEY"
   # 200 {"amount":3800}

   curl -XPOST localhost:8080/v1/orders/mine -H "X-Api-Key: $ALICE_KEY"
   # 200 {"orders":[{"id":"order-0001","user":"alice","product":"book","price":1200}]}

   # Alice cannot call the Internal operation.
   curl -XPOST localhost:8080/v1/wallet/debit -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: x" -d '{"user":"alice","amount":1}'
   # 404 {"error":{"code":"unknown_op","message":"debit"}}
   ```

3. Switch the wallet off and order:

   ```sh
   kernelctl features off wallet
   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: order-0009" -d '{"product":"book"}'
   # 503 {"error":{"code":"feature_disabled","message":"wallet"}}
   kernelctl features on wallet
   ```

   Result: no order and no charge. The answer names the feature that is off.

## All options

### Typed calls in one process

`CallJSON` works everywhere: between features in the same features process, and between features in different processes. When the features are in the same features process (as in this shop), a feature can also give a Go interface to other features. Then the caller uses normal Go method calls.

1. Put the interface in a small package that both features import, for example `api/wallet.go`:

   ```go
   package api

   import "context"

   type Wallet interface {
   	Debit(ctx context.Context, userID string, amount int64) error
   	Balance(ctx context.Context, userID string) (int64, error)
   }
   ```

2. The wallet implements `Provide`. The features process calls `Provide` on all features before it calls `Init` on any feature:

   ```go
   func (Feature) Provide(h sdk.Host) error {
   	sdk.Provide[api.Wallet](h, store{h}, func(get func() api.Wallet, gate sdk.Gate) api.Wallet {
   		return guarded{get: get, gate: gate} // each method calls sdk.Gated... : gate() first, then the method
   	})
   	return nil
   }
   ```

   Each method of `guarded` is one line that uses a `Gated` function of the sdk, for example `return sdk.Gated1(g.gate, g.get, api.Wallet.Balance, ctx, userID)`. Use `GatedErr` for a method that returns only an error. The number in the name is the number of arguments after `ctx` (0 to 3). A method that does not use one of them is not guarded, so you decide which methods check the switch.

   `gate()` returns an error when the wallet is switched off. Thus a typed call respects the switch too. The features process asks the kernel whether the wallet is on, and keeps a positive answer for one second.

3. Another feature gets the service in `Init`:

   ```go
   wallet := sdk.Require[api.Wallet](h)
   err := wallet.Debit(ctx, r.Caller.Subject, 1200)
   ```

- If no feature in the features process provides the service, the features process does not start. A feature in another process cannot provide it: use `CallJSON` for that.
- If two features require each other, the features process does not start.
- Typed calls do not go through `Dispatch`. Thus there is no timeout, circuit breaker or trace for each call.

[Guide 2](/guides/two-features/) shows a full example.

### Untyped calls

`h.Call(ctx, feature, op, key, body)` sends raw bytes and returns an `sdk.Response` and an error. `CallJSON` uses it.

### What a called feature sees

The called feature gets `r.Caller` with `Kind: sdk.FromFeature` and `Feature` set to the name of the calling feature. It does not get the subject, the tenant or the scopes of the first caller. Thus send the data that the called feature needs in the body, as `orders` sends the user to `wallet.debit`. A call from one feature to another never carries the headers of the HTTP request.

### Calls to outside services

To call a third-party API, for example a payment provider, use your own HTTP client in the feature. Give it the `ctx` of the handler, so that the timeout of the kernel applies.
