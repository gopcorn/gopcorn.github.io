---
title: "13. Test your features"
weight: 13
type: docs
---

The earlier chapters used three kinds of test. This chapter puts them together and adds the conformance suite.

| Test | Use it for | Chapter |
| --- | --- | --- |
| `sdktest` | One feature on its own: fast, no kernel, no database. | 2 and 9 |
| `kernel.Dispatch` | Access levels, scopes, switches and calls between features, with the real checks. | 3 and 7 |
| HTTP and a real database | The full setup: sign-in, Postgres, Redis, Kafka. | 4 to 12 |
| `conformance.Run` | Your own build of the kernel. | This chapter |

Always run the tests with `-race`:

```sh
go test -race ./...
```

## Test one feature with sdktest

`sdktest.New(t, feature)` makes a fake host with a store, a cache and a bus in memory. It calls `Init`.

| Method | What it does |
| --- | --- |
| `h.Do(ctx, op, caller, body)` | Calls an operation directly. It skips the access level, the scopes, the switches and the guards. |
| `h.RunGuards(ctx, op, sdk.GuardRequest{...})` | Runs the guards of an operation as the kernel does. Set secrets with `t.Setenv`. |
| `h.Stub(feature, op, handler)` | Pretends that another feature has this operation. Then `CallJSON` from your feature gets the answer of the stub. |
| `h.Calls` | The calls that your feature made to other features. |
| `h.Migrations` | The migrations that your feature gave. `sdktest` does not run them. |

An example with a stub. It tests `payments` without the wallet. Make the file `features/payments/topup_test.go`:

```go
package payments

import (
	"context"
	"testing"

	"github.com/gopcorn/kernel/sdk"
	"github.com/gopcorn/kernel/sdk/sdktest"
)

// TestTopupCreditsOneTime tests payments without the wallet. A stub plays
// the wallet, and h.Calls records each call that payments made.
func TestTopupCreditsOneTime(t *testing.T) {
	t.Setenv("PAYMENTS_WEBHOOK_SECRET", "test-secret-0123456789")
	h := sdktest.New(t, Feature{})
	h.Stub("wallet", "credit", func(ctx context.Context, r sdk.Request) sdk.Response {
		return sdk.Response{Status: 200, Body: []byte(`{"amount":500}`)}
	})
	ctx := context.Background()
	body := []byte(`{"ref":"p1","user":"alice","amount":500}`)

	for i := 0; i < 2; i++ { // the provider sends the same payment two times
		if res := h.Do(ctx, "topup", sdk.Caller{}, body); res.Status != 200 {
			t.Fatalf("topup %d: %d %s", i, res.Status, res.Body)
		}
	}
	if len(h.Calls) != 1 {
		t.Fatalf("got %d calls to the wallet, want 1", len(h.Calls))
	}
	if c := h.Calls[0]; c.Feature != "wallet" || c.Op != "credit" || c.Key != "topup:p1" {
		t.Fatalf("unexpected call %+v", c)
	}
}
```

## Test the checks with Dispatch

Make a kernel in the test, load the features and call `k.Dispatch`. `Dispatch` does all checks except the HTTP ones (sign-in, rate limits, guards). Set the caller directly:

```go
k := kernel.New(kernel.WithTimeout(time.Second))
for _, f := range []sdk.Feature{catalog.Feature{}, wallet.Feature{}, orders.Feature{}} {
	if err := k.Use(f); err != nil {
		t.Fatal(err)
	}
}
if err := k.Start(); err != nil {
	t.Fatal(err)
}
res := k.Dispatch(ctx, sdk.Request{
	Feature: "orders", Op: "place", Key: "k1", Body: []byte(`{"product":"book"}`),
	Caller:  sdk.Caller{Kind: sdk.EndUser, Subject: "alice", Scopes: sdk.Scopes("orders:place")},
})
```

`Dispatch` without HTTP has no headers. So guards refuse those calls. Test guards with `sdktest` and `RunGuards`.

`shoptest/shop_test.go` from chapter 7 is a full example.

## Test a kernel build with the conformance suite

If you build your own kernel, the conformance suite checks that it gives the documented answers over HTTP. An example is a kernel with your own storage or sign-in. First, add the module:

```sh
go get github.com/gopcorn/kernel/conformance@latest
```

```go
func TestConformance(t *testing.T) {
	conformance.Run(t, func(t *testing.T, features ...sdk.Feature) http.Handler {
		k := kernel.New(
			kernel.WithTimeout(conformance.Timeout),
			kernel.WithMaxBody(conformance.MaxBody),
			kernel.WithAdminTokens(kernel.AdminToken{Name: "admin", Token: conformance.AdminToken, Scopes: []string{"*"}}),
			kernel.WithAuthenticate(conformance.Authenticate),
		)
		for _, f := range features {
			if err := k.Use(f); err != nil {
				t.Fatal(err)
			}
		}
		if err := k.Start(); err != nil {
			t.Fatal(err)
		}
		return k.Handler()
	})
}
```

A kernel that supports policy files must also pass `conformance.RunPolicy`. Its factory gets the path of the policy file. It returns the error from `Start`, because some tests expect the kernel to refuse a policy.

## Test storage adapters

`conformance/adaptertest` has the contract tests that all storage, cache and broker adapters pass. If you write an adapter, run these tests on it with a real server.
