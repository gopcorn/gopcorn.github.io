---
title: "Calls between features"
weight: 7
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

## Untyped call

```go
res, err := h.Call(ctx, "wallet", "balance", "", body)
```

- The call goes back through `Dispatch`. Thus flags, timeouts and recovery apply.
- A caller of kind `FromFeature` can use `Internal` operations.
- `sdk.CallJSON[Req, Resp](ctx, h, feature, op, key, in)` is the typed JSON version.

## Typed call (recommended)

A feature that gives a service does these steps:

1. It defines a small interface in its own `api` module.
2. It implements `sdk.Provides`.
3. It publishes the interface with `sdk.Provide`.

```go
// wallet/api (its own module)
type Wallet interface {
	Balance(ctx context.Context, userID string) (int64, error)
}

// in the wallet feature
func (Feature) Provide(h sdk.Host) error {
	sdk.Provide[api.Wallet](h, store{h}, func(get func() api.Wallet, gate sdk.Gate) api.Wallet {
		return guarded{get: get, gate: gate} // calls gate() first, then get().Balance(...)
	})
	return nil
}
```

Another feature gets the service in `Init`:

```go
wallet := sdk.Require[api.Wallet](h)
bal, err := wallet.Balance(ctx, "u1")
```

- The kernel calls `Provide` on all features before it calls `Init` on any feature.
- The value from `Require` checks the flag of the provider on each call. If the provider is switched off, the call returns a clear error. It does not run.
- The kernel refuses dependency loops between features at startup.

[Guide 2](/guides/two-features/) shows a full example.
