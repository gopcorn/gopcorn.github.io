---
title: "Write a feature"
weight: 3
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

A minimal feature:

```go
package hello

import (
	"context"

	"github.com/gopcorn/kernel/sdk"
)

type Feature struct{}

func (Feature) Name() string { return "hello" }

type sayReq struct {
	Name string `json:"name"`
}
type sayResp struct {
	Message string `json:"message"`
}

func (Feature) Init(h sdk.Host) error {
	h.Handle(sdk.Op{
		Name:     "say",
		Access:   sdk.Public,
		Request:  sayReq{},  // for the catalog only
		Response: sayResp{}, // for the catalog only
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in sayReq) (sayResp, error) {
			if in.Name == "" {
				return sayResp{}, sdk.Err(400, "bad_request", "name is required")
			}
			return sayResp{Message: "hello " + in.Name}, nil
		}),
	})
	return nil
}
```

Rules:

- `Name()` must be unique and not empty.
- The kernel calls `Init` one time, at startup. Call `h.Handle` for each operation in `Init`.
- Always set `Access`. If you do not set it, all callers get 403.
- `Requires` is optional. It lists scopes that the caller must also hold. See [Scopes](/reference/write-a-feature/#scopes).
- `sdk.JSON` changes a typed function into a `Handler`. It decodes the body into your request type, calls your function and encodes the response.
- To return an error with a status, return `sdk.Err(status, code, msg)`. For full control, write a `Handler` that returns `sdk.Response{Status: ..., Body: ...}`. `sdk.Fail(status, code, msg)` makes an error response.
- `sdk.Request` gives you `Feature`, `Op`, `Key`, `Body`, `Caller` and `Headers`. `Key` is the idempotency key from the `Idempotency-Key` header. `Headers` holds only the headers that the operation lists. See [Guards](/reference/write-a-feature/#guards-webhooks-and-callbacks).
- Your handler gets a context. The kernel cancels it when the timeout ends. Give it to all calls that can block, because Go cannot stop a function from outside.

## Scopes

`Access` tells which kind of caller can use an operation. `Requires` adds a second rule: the caller must hold named permissions, called scopes.

```go
h.Handle(sdk.Op{
	Name:     "refund",
	Access:   sdk.User,                      // signed in...
	Requires: []string{"payments:refund"},   // ...and holds this scope
	Handle:   refund,
})
```

- The caller must hold **all** of the scopes in the list. If one is missing, the answer is 403 `missing_scope`. The answer names the scope.
- The sign-in sets `Caller.Scopes`. With a sign-in config, the scopes come from one of these:
  - the `scope` claim of a JWT (a string with spaces, or a list)
  - the entry of an API key in the keys file
  - the scopes header of a gateway
- Operators are not exempt. An operator needs the scope too.
- The kernel does not check scopes for a call from another feature (`FromFeature`). It does not check `Access` for those calls either. The feature that calls already checked its own caller.
- You can use `Requires` only with `sdk.User` or `sdk.Admin`. On `Public` or `Internal`, the kernel does not start. A scope name that is not valid also stops the start.
- Use the name format `feature:action`, for example `payments:refund`. A name has 1 to 128 characters. It can contain letters, digits and `_ . : - /`.
- `Caller.Scopes` is an `sdk.ScopeSet`. Make one with `sdk.Scopes("a:b", "c:d")` or `sdk.ParseScopes("a:b c:d")`. To make your own rule in a handler, use `Has`, `HasAll` or `Missing`.
- The catalog, `kernelctl ops` and the admin page show the scopes of each operation.

## Guards: webhooks and callbacks

Some requests do not come from a signed-in caller. For example: a callback from a payment provider, or a signed webhook. A guard checks such a request before the handler runs.

```go
h.Handle(sdk.Op{
	Name:    "event",
	Access:  sdk.Public,
	Headers: []string{"X-Event-Type"}, // the only header that the handler sees
	Guards: []sdk.Guard{sdk.HMACSHA256("X-Signature", "WEBHOOK_SECRET", sdk.HMACOptions{
		Prefix:          "sha256=",
		TimestampHeader: "X-Timestamp", // signed "<timestamp>.<body>"; older than 5 minutes is refused
	})},
	Handle: onEvent,
})
```

How guards work:

- **A guard can only refuse.** All guards in `Guards` must pass. If one fails, the answer is 401 `guard_failed`. The answer does not tell which check failed. The kernel logs the reason at debug level.
- **A guard does not sign a caller in.** On a `User` operation, the kernel checks `Access` and `Requires` first.
- **Order.** Guards run after the checks for access, scopes and body size. Thus a guard never reads a body that is too large. Guards do not run for calls between features. You cannot put guards on an `Internal` operation.
- **Headers.** A handler sees only the headers that its operation lists in `Headers`. It reads them with `r.Headers.Get(name)`. An operation can list 16 headers or fewer.
- **Headers that you cannot read.** These rules stop the kernel at startup if an operation breaks them:
  - You cannot list `Authorization`, `Cookie` or `Proxy-Authorization`, because they contain sign-in credentials.
  - You cannot list a header that the sign-in config uses, for example the `api_key` header or the `trusted_header` headers.
  - You cannot list the header of a `StaticKey` guard, because its value is the secret. A `Custom` guard cannot read it either.
- **What each guard sees.** A built-in guard sees only the headers that it reads. A `Custom` guard sees the headers that it lists and the headers of the operation. No guard sees the headers of another guard.

Built-in guards:

| Guard | What it checks |
| --- | --- |
| `sdk.HMACSHA256(header, secret, opts)` | A signature of the body, hex (default) or base64. It can remove a `Prefix`. With a timestamp header, it refuses old requests, so a copied request cannot be sent again later. The `Window` must be 1 second or more. |
| `sdk.StaticKey(header, secret)` | A shared key, compared in constant time. If the sender can sign, use a signature instead. |
| `sdk.AllowIPs(cidrs...)` | The connection comes from one of the networks. It uses the address of the connection, never `X-Forwarded-For`. |
| `sdk.Custom(headers, func)` | Your own check. It sees the headers that it lists. |

Secrets:

- `sdk.Secret("WEBHOOK_SECRET")` is the name of an environment variable. The process that runs the guard reads it.
- The secret must have 16 characters or more. If the variable is missing, the kernel does not start.
- To change a secret without downtime, put the new value in `WEBHOOK_SECRET`. Put the old value in `WEBHOOK_SECRET_PREVIOUS`. The guard accepts both values until you remove the old one.

Other points:

- **Features in a separate process.** Built-in guards go to the kernel as data and run there. The secret is in the environment of the kernel, so the features process does not need it. A `Custom` guard runs in the features process, before the handler. The kernel sends to the features process only the headers of the operation and of its `Custom` guards. Headers that only a built-in guard reads stay in the kernel.
- **Tests.** `sdktest.Host.RunGuards(ctx, op, sdk.GuardRequest{...})` runs the guards of an operation as the kernel does.
- `kernelctl ops`, the catalog and the admin page show the guards of each operation. They never show the secrets.

**M-Pesa callbacks.** The Safaricom Daraja API does not sign its callbacks (STK push results and C2B confirmations). Thus there is no signature to check. Do these two things:

1. Accept callbacks only from the IP addresses that Safaricom publishes.
2. Before you give value to the customer, confirm the payment with the Daraja query API. Use the callback only as a signal.

```go
// MPESA_CALLBACK_CIDRS holds the current callback ranges of Safaricom, with
// commas between them. Get them from the Daraja documentation. Keep them out
// of the code, because the list changes.
cidrs := strings.Split(os.Getenv("MPESA_CALLBACK_CIDRS"), ",")

h.Handle(sdk.Op{
	Name:   "stk_callback",
	Access: sdk.Public,
	Guards: []sdk.Guard{sdk.AllowIPs(cidrs...)},
	Handle: onSTKCallback, // record it, then confirm it with the STK query API before you credit
})
```

> **CAUTION:** Behind a load balancer, the address of the connection is the address of the load balancer. Then `AllowIPs` refuses Safaricom. In that case, put the allow-list in the load balancer. Always confirm the payment before you credit the customer.

## Register a feature

You can load features in two ways:

- In the `main` of the kernel, call `k.Use(feature)` for each feature.
- Or let each package register itself. Then the kernel loads all linked features at once.

To register a feature, add this code to its package:

```go
func init() { sdk.Register(Feature{}) }
```

`k.Start()` loads all features that `sdk.Register` received, in name order. To link the package, add a blank import in your `main`:

```go
import _ "github.com/you/hello"
```

`sdk.Register` panics if the name is empty or if two features have the same name.
