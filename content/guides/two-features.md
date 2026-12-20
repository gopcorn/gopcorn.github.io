---
title: "Guide 2: two features that call each other"
weight: 2
type: docs
---


In this guide, `orders` charges a `wallet` before it accepts an order. The orders feature does not import the code of the wallet. The two features share a small interface, and the kernel connects them. Then you add sign-in, so that each request comes from a known user.

```
POST /v1/orders/place  ->  kernel  ->  orders  --wallet.Debit-->  kernel  ->  wallet
```

**Before you start:**

- Install `kernelctl` v0.1.1 or later. This guide uses scopes and the sign-in config. See the [Quick start](/getting-started/).
- Make a project. This guide uses the module name `github.com/gopcorn/examples/shop`.
- Make sure that `openssl` and `shasum` are available. On Linux, you can use `sha256sum` in place of `shasum -a 256`.

## Step 1: Make the two features

1. Make the features and add them to `cmd/features/main.go`:

   ```sh
   kernelctl new feature wallet
   kernelctl new feature orders
   ```

2. Remove the example test of the orders feature. The test is for an operation that you replace:

   ```sh
   rm features/orders/orders_test.go
   ```

## Step 2: Write the contract

The contract is a small interface. Callers use the contract. They never use the wallet code directly.

Make the file `api/wallet.go`:

```go
// Package api is the contract between the wallet and its callers.
package api

import "context"

// Wallet is the service that the wallet feature provides.
type Wallet interface {
	// Debit takes amount from the balance of the user.
	// It fails if the balance is too low.
	Debit(ctx context.Context, userID string, amount int64) error
	// Balance returns the balance of the user.
	Balance(ctx context.Context, userID string) (int64, error)
}
```

> **NOTE:** In a large project, put the contract in its own Go module. Then callers depend on the contract only.

## Step 3: Write the wallet

The wallet does two things:

- It provides the `api.Wallet` service to other features (`Provide`).
- It has two HTTP operations (`Init`). Staff use `credit` to add money. A user uses `balance` to read their balance.

The wallet has six files. The layout is the same as in [Guide 1](/guides/one-feature/): `wallet.go` for the feature, `model.go` for the types, and one file for each operation. The service has two more: `store.go` holds the code that reads and writes the balances, and `guarded.go` holds the wrapper that checks the on/off switch. `Balance`, `Debit` and `credit` all read a balance, so `store.go` has one function for that, `load`.

Replace the contents of `features/wallet/wallet.go`:

```go
// Package wallet keeps one balance for each user.
package wallet

import (
	"github.com/gopcorn/examples/shop/api"
	"github.com/gopcorn/kernel/sdk"
)

type Feature struct{}

func (Feature) Name() string { return "wallet" }

// Provide publishes the api.Wallet service.
// The kernel calls Provide on all features before it calls Init.
func (Feature) Provide(h sdk.Host) error {
	sdk.Provide[api.Wallet](h, store{h}, func(get func() api.Wallet, gate sdk.Gate) api.Wallet {
		return guarded{get: get, gate: gate}
	})
	return nil
}

// Init declares the operations that clients call over HTTP.
func (Feature) Init(h sdk.Host) error {
	w := store{h}
	h.Handle(creditOp(w))
	h.Handle(balanceOp(w))
	return nil
}
```

Make `features/wallet/store.go`:

```go
package wallet

import (
	"context"
	"errors"

	"github.com/gopcorn/kernel/sdk"
)

// store keeps the balances in the store of the wallet feature. It is the
// api.Wallet service, and the operations use it too.
type store struct{ h sdk.Host }

type stored struct {
	Amount int64 `json:"amount"`
}

func balanceKey(userID string) string { return "bal:" + userID }

// load returns the balance of a user. A user without a balance has 0.
// All three methods need it. tx can be the store or a transaction.
func load(ctx context.Context, tx sdk.Tx, userID string) (stored, error) {
	b, err := sdk.GetJSON[stored](ctx, tx, balanceKey(userID))
	if errors.Is(err, sdk.ErrNotFound) {
		return stored{}, nil
	}
	return b, err
}

func (s store) Balance(ctx context.Context, userID string) (int64, error) {
	b, err := load(ctx, s.h.Store(), userID)
	return b.Amount, err
}

func (s store) Debit(ctx context.Context, userID string, amount int64) error {
	return s.h.Store().InTx(ctx, func(tx sdk.Tx) error {
		b, err := load(ctx, tx, userID)
		if err != nil {
			return err
		}
		if b.Amount < amount {
			return sdk.Err(409, "insufficient_funds", "the balance is too low")
		}
		b.Amount -= amount
		return sdk.PutJSON(ctx, tx, balanceKey(userID), b)
	})
}

func (s store) credit(ctx context.Context, userID string, amount int64) (int64, error) {
	var out int64
	err := s.h.Store().InTx(ctx, func(tx sdk.Tx) error {
		b, err := load(ctx, tx, userID)
		if err != nil {
			return err
		}
		b.Amount += amount
		out = b.Amount
		return sdk.PutJSON(ctx, tx, balanceKey(userID), b)
	})
	return out, err
}
```

Make `features/wallet/guarded.go`:

```go
package wallet

import (
	"context"

	"github.com/gopcorn/examples/shop/api"
	"github.com/gopcorn/kernel/sdk"
)

// guarded checks the on/off switch of the wallet before each call.
// If the wallet is switched off, the call fails with a clear error.
// You choose which methods check the switch: a method that does not use
// one of the sdk.Gated functions passes straight through.
type guarded struct {
	get  func() api.Wallet
	gate sdk.Gate
}

func (g guarded) Balance(ctx context.Context, userID string) (int64, error) {
	return sdk.Gated1(g.gate, g.get, api.Wallet.Balance, ctx, userID)
}

func (g guarded) Debit(ctx context.Context, userID string, amount int64) error {
	return sdk.GatedErr2(g.gate, g.get, api.Wallet.Debit, ctx, userID, amount)
}
```

Make `features/wallet/model.go`:

```go
package wallet

// balanceResp is the answer of "credit" and "balance".
type balanceResp struct {
	Amount int64 `json:"amount"`
}
```

Make `features/wallet/credit.go`:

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

// creditOp adds money to the wallet of a user.
// Only an operator with the scope wallet:credit can call it.
func creditOp(w store) sdk.Op {
	return sdk.Op{
		Name:     "credit",
		Access:   sdk.Admin,
		Requires: []string{"wallet:credit"},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in creditReq) (balanceResp, error) {
			if in.User == "" || in.Amount <= 0 {
				return balanceResp{}, sdk.Err(400, "bad_request", "user and a positive amount are required")
			}
			n, err := w.credit(ctx, in.User, in.Amount)
			return balanceResp{Amount: n}, err
		}),
	}
}
```

Make `features/wallet/balance.go`:

```go
package wallet

import (
	"context"

	"github.com/gopcorn/kernel/sdk"
)

// balanceOp returns the balance of the user who calls it.
func balanceOp(w store) sdk.Op {
	return sdk.Op{
		Name:   "balance",
		Access: sdk.User,
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, _ struct{}) (balanceResp, error) {
			n, err := w.Balance(ctx, r.Caller.Subject)
			return balanceResp{Amount: n}, err
		}),
	}
}
```

## Step 4: Write the orders feature

The orders feature gets the wallet service in `Init`. Each call to the service checks the on/off switch of the wallet.

The orders feature has two files: `orders.go` for the feature and `place.go` for the operation. `Init` gets the wallet service and gives it to `placeOp`.

Replace the contents of `features/orders/orders.go`:

```go
// Package orders takes orders. It charges the wallet before it accepts one.
package orders

import (
	"github.com/gopcorn/examples/shop/api"
	"github.com/gopcorn/kernel/sdk"
)

type Feature struct{}

func (Feature) Name() string { return "orders" }

func (Feature) Init(h sdk.Host) error {
	// Require gets the wallet service. If no feature provides it,
	// the kernel does not start.
	wallet := sdk.Require[api.Wallet](h)

	h.Handle(placeOp(wallet))
	return nil
}
```

Make `features/orders/place.go`:

```go
package orders

import (
	"context"

	"github.com/gopcorn/examples/shop/api"
	"github.com/gopcorn/kernel/sdk"
)

type placeReq struct {
	Item  string `json:"item"`
	Price int64  `json:"price"`
}

type placeResp struct {
	OK bool `json:"ok"`
}

func placeOp(wallet api.Wallet) sdk.Op {
	return sdk.Op{
		Name:   "place",
		Access: sdk.User,
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in placeReq) (placeResp, error) {
			if in.Item == "" || in.Price <= 0 {
				return placeResp{}, sdk.Err(400, "bad_request", "item and a positive price are required")
			}
			// Charge the user who signed in.
			if err := wallet.Debit(ctx, r.Caller.Subject, in.Price); err != nil {
				return placeResp{}, err
			}
			return placeResp{OK: true}, nil
		}),
	}
}
```

`r.Caller.Subject` is the user who signed in. The kernel sets it from the sign-in config that you make in Step 6.

The kernel does these checks for you:

- If `orders` requires a wallet and no feature provides one, `Start` fails. You find the problem when the server starts, not on the first order.
- If two features require each other, `Start` fails.
- If you switch the wallet off, `place` returns the error from the gate. If you switch orders off, the wallet is not affected.
- An error from the wallet, for example `409 insufficient_funds`, goes back to the caller of `place` with its status.

## Step 5: Test the two features together

1. Replace the contents of `features/wallet/wallet_test.go` with this code. The test sets the caller directly, so it needs no sign-in config:

   ```go
   package wallet_test

   import (
   	"context"
   	"testing"
   	"time"

   	"github.com/gopcorn/examples/shop/features/orders"
   	"github.com/gopcorn/examples/shop/features/wallet"
   	"github.com/gopcorn/kernel/kernel"
   	"github.com/gopcorn/kernel/sdk"
   )

   func TestOrderCharges(t *testing.T) {
   	k := kernel.New(kernel.WithTimeout(time.Second))
   	for _, f := range []sdk.Feature{wallet.Feature{}, orders.Feature{}} {
   		if err := k.Use(f); err != nil {
   			t.Fatal(err)
   		}
   	}
   	if err := k.Start(); err != nil {
   		t.Fatal(err)
   	}
   	call := func(feature, op, body string, c sdk.Caller) int {
   		r := k.Dispatch(context.Background(), sdk.Request{Feature: feature, Op: op, Body: []byte(body), Caller: c})
   		return r.Status
   	}
   	alice := sdk.Caller{Kind: sdk.EndUser, Subject: "alice"}
   	staff := sdk.Caller{Kind: sdk.Operator, Subject: "staff-1", Scopes: sdk.Scopes("wallet:credit")}

   	if got := call("orders", "place", `{"item":"book","price":5}`, alice); got != 409 {
   		t.Fatalf("an empty wallet must refuse the order: got %d", got)
   	}
   	if got := call("wallet", "credit", `{"user":"alice","amount":20}`, staff); got != 200 {
   		t.Fatalf("staff credit: got %d", got)
   	}
   	if got := call("orders", "place", `{"item":"book","price":5}`, alice); got != 200 {
   		t.Fatalf("order after credit: got %d", got)
   	}
   	if got := call("wallet", "credit", `{"user":"alice","amount":20}`, alice); got != 403 {
   		t.Fatalf("a user must not credit: got %d", got)
   	}
   }
   ```

2. Update the module file and run the tests:

   ```sh
   go mod tidy
   go test -race ./...
   ```

   Result: all tests pass.

## Step 6: Set up sign-in

Without sign-in, all callers are anonymous. Then `place`, `credit` and `balance` answer 401. In this step, you give two API keys to two callers:

| Caller | Kind | Scopes | Can call |
| --- | --- | --- | --- |
| `alice` | End user | none | `orders.place`, `wallet.balance` |
| `staff-1` | Operator | `wallet:credit` | `wallet.credit` and the operations above |

The kernel keeps only a SHA-256 hash of each key. The keys stay with the callers.

1. Make two random keys. Keep this terminal open, because the next steps use these variables:

   ```sh
   ALICE_KEY=$(openssl rand -hex 24)
   STAFF_KEY=$(openssl rand -hex 24)
   ```

2. Write the keys file, `api-keys.yaml`. The file contains the hashes, not the keys:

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
       scopes: [wallet:credit]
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

   Result: the command shows `auth.yaml is valid: 1 provider(s)`.

> **WARNING:** Do not commit the keys. Commit `api-keys.yaml` only if your repository is private. The file contains hashes only, but it shows the names and permissions of the callers.

## Step 7: Run it and call it

1. Start the kernel with the sign-in config. Stop `kernelctl dev` first if it runs:

   ```sh
   KERNEL_AUTH_CONFIG=$PWD/auth.yaml kernelctl dev
   ```

   Result: the log shows `sign-in providers: [keys]`.

2. In the terminal that has the keys, call the operations. Each comment shows the answer:

   ```sh
   # No key: the caller is anonymous.
   curl -XPOST localhost:8080/v1/orders/place -d '{"item":"book","price":5}'
   # 401 {"error":{"code":"unauthorized","message":"sign in first"}}

   # Alice orders, but her wallet is empty.
   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -d '{"item":"book","price":5}'
   # 409 {"error":{"code":"insufficient_funds","message":"the balance is too low"}}

   # Staff add 20 to the wallet of Alice.
   curl -XPOST localhost:8080/v1/wallet/credit -H "X-Api-Key: $STAFF_KEY" -d '{"user":"alice","amount":20}'
   # 200 {"amount":20}

   # Alice orders again, then reads her balance.
   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -d '{"item":"book","price":5}'
   # 200 {"ok":true}
   curl -XPOST localhost:8080/v1/wallet/balance -H "X-Api-Key: $ALICE_KEY"
   # 200 {"amount":15}

   # Alice tries to add money. She is not an operator.
   curl -XPOST localhost:8080/v1/wallet/credit -H "X-Api-Key: $ALICE_KEY" -d '{"user":"alice","amount":100}'
   # 403 {"error":{"code":"forbidden","message":"you may not call this operation"}}
   ```

3. Change the keys without a restart. Edit `api-keys.yaml`, then send `SIGHUP` to the kernel process. If the new file has an error, the server keeps the old keys and logs the error.

> **NOTE:** API keys are good for this guide and for machine clients. For people who sign in through a login page, use a `jwt` provider with your identity provider. See [Sign-in](/reference/sign-in/).

The two features run in one features process, so typed calls work between them. If you put a feature in another process, call it with `sdk.CallJSON` or `h.Call`. Guide 3 shows how.
