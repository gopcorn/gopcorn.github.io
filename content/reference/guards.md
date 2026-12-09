---
title: "9. Accept webhooks with guards"
weight: 9
type: docs
---

In this chapter, a payment provider sends top-ups to the shop. The provider does not sign in, but it signs each request with a shared secret. A guard checks the signature before the handler runs. Then `payments` adds the money to the wallet.

## Guards

A guard checks the request itself: a signature, a key or the address of the sender.

- **A guard can only refuse.** If a guard fails, the answer is 401 `guard_failed`. The answer does not tell which check failed. The kernel logs the reason at debug level.
- **A guard does not sign a caller in.** The caller stays anonymous. Thus the operation is `Public`.
- **Guards run after the checks for access, scopes and body size.** A guard never reads a body that is too large.
- **Guards do not run for calls between features.** You cannot put guards on an `Internal` operation.

## Step 1: Write the payments feature

1. Make the feature:

   ```sh
   kernelctl new feature payments
   ```

2. Replace the contents of `features/payments/payments.go` with this code:

   ```go
   // Package payments receives top-ups from a payment provider. The provider
   // signs each request. The feature adds the money to the wallet of the user.
   package payments

   import (
   	"context"
   	"errors"

   	"github.com/gopcorn/kernel/sdk"
   )

   // Feature is what the kernel loads.
   type Feature struct{}

   func (Feature) Name() string    { return "payments" }
   func (Feature) Version() string { return "0.1.0" }

   // topup is what the payment provider sends.
   type topup struct {
   	Ref    string `json:"ref"` // the ID of the payment at the provider
   	User   string `json:"user"`
   	Amount int64  `json:"amount"`
   }

   func (t *topup) Validate() error {
   	if t.Ref == "" || t.User == "" || t.Amount <= 0 {
   		return errors.New("ref, user and a positive amount are required")
   	}
   	return nil
   }

   type creditReq struct {
   	User   string `json:"user"`
   	Amount int64  `json:"amount"`
   }

   func (Feature) Init(h sdk.Host) error {
   	h.Handle(sdk.Op{
   		Name:   "topup",
   		Access: sdk.Public, // the provider does not sign in...
   		Guards: []sdk.Guard{ // ...but it signs each request
   			sdk.HMACSHA256("X-Signature", "PAYMENTS_WEBHOOK_SECRET", sdk.HMACOptions{
   				Prefix:          "sha256=",
   				TimestampHeader: "X-Timestamp", // signed "<timestamp>.<body>"
   			}),
   		},
   		Request: topup{},
   		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in topup) (struct{}, error) {
   			// A provider can send the same payment again. Do it one time only.
   			if _, err := h.Store().Get(ctx, "ref:"+in.Ref); err == nil {
   				return struct{}{}, nil
   			} else if !errors.Is(err, sdk.ErrNotFound) {
   				return struct{}{}, err
   			}
   			// A call from another feature skips the access check of
   			// wallet.credit. The guard already checked the request.
   			if _, err := sdk.CallJSON[creditReq, struct{}](ctx, h, "wallet", "credit", "topup:"+in.Ref,
   				creditReq{User: in.User, Amount: in.Amount}); err != nil {
   				return struct{}{}, err
   			}
   			return struct{}{}, h.Store().Put(ctx, "ref:"+in.Ref, []byte(in.User))
   		}),
   	})
   	return nil
   }
   ```

`sdk.HMACSHA256` checks that `X-Signature` holds the HMAC-SHA256 of the request, made with the secret in the environment variable `PAYMENTS_WEBHOOK_SECRET`. With `TimestampHeader`, the signed message is `<timestamp>.<body>`. The guard refuses a timestamp that is more than 5 minutes from now. Thus a copied request cannot be sent again later.

## Step 2: Test the guard

`h.Do` does not run guards. `h.RunGuards` runs the guards of an operation as the kernel does. Replace the contents of `features/payments/payments_test.go` with this code:

```go
package payments

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"strconv"
	"testing"
	"time"

	"github.com/gopcorn/kernel/sdk"
	"github.com/gopcorn/kernel/sdk/sdktest"
)

const secret = "test-secret-0123456789"

func sign(ts string, body []byte) string {
	m := hmac.New(sha256.New, []byte(secret))
	m.Write([]byte(ts + "." + string(body)))
	return "sha256=" + hex.EncodeToString(m.Sum(nil))
}

func TestTopupGuard(t *testing.T) {
	t.Setenv("PAYMENTS_WEBHOOK_SECRET", secret)
	h := sdktest.New(t, Feature{})
	ctx := context.Background()
	body := []byte(`{"ref":"p1","user":"alice","amount":500}`)
	now := strconv.FormatInt(time.Now().Unix(), 10)

	good := sdk.GuardRequest{Body: body, Headers: sdk.Headers{"X-Signature": sign(now, body), "X-Timestamp": now}}
	if err := h.RunGuards(ctx, "topup", good); err != nil {
		t.Fatalf("a good signature was refused: %v", err)
	}
	old := strconv.FormatInt(time.Now().Add(-time.Hour).Unix(), 10)
	replay := sdk.GuardRequest{Body: body, Headers: sdk.Headers{"X-Signature": sign(old, body), "X-Timestamp": old}}
	if err := h.RunGuards(ctx, "topup", replay); err == nil {
		t.Fatal("an old request was accepted")
	}
	forged := sdk.GuardRequest{Body: []byte(`{"ref":"p1","user":"alice","amount":99999}`), Headers: good.Headers}
	if err := h.RunGuards(ctx, "topup", forged); err == nil {
		t.Fatal("a changed body was accepted")
	}
}
```

```sh
go test -race ./...
```

## Step 3: Run it

A built-in guard runs in the kernel, so the kernel holds the secret. The features process does not need it.

1. Start the kernel and the features process without the secret:

   ```sh
   kernelctl dev
   ```

   Result: the kernel does not start. A missing secret is a mistake that the kernel finds at startup:

   ```text
   kernel: feature payments: init: operation topup: guard secret: environment variable PAYMENTS_WEBHOOK_SECRET is not set
   ```

2. Make a secret and add it to `kernel.env`. The secret must have 16 characters or more. Give the same secret to the payment provider:

   ```sh
   echo "PAYMENTS_WEBHOOK_SECRET=$(openssl rand -hex 24)" >> kernel.env
   kernelctl dev
   ```

3. In a second terminal, load the same secret, then send a signed top-up as the provider does:

   ```sh
   export $(grep '^PAYMENTS_WEBHOOK_SECRET=' kernel.env)

   BODY='{"ref":"pay-001","user":"alice","amount":2500}'
   TS=$(date +%s)
   SIG=$(printf '%s.%s' "$TS" "$BODY" | openssl dgst -sha256 -hmac "$PAYMENTS_WEBHOOK_SECRET" | sed 's/^.* //')

   curl -XPOST localhost:8080/v1/payments/topup -H "X-Timestamp: $TS" -H "X-Signature: sha256=$SIG" -d "$BODY"
   # 200 {}

   # The provider sends the same payment again: nothing changes.
   curl -XPOST localhost:8080/v1/payments/topup -H "X-Timestamp: $TS" -H "X-Signature: sha256=$SIG" -d "$BODY"
   # 200 {}

   # Somebody changes the amount: the signature does not agree.
   curl -XPOST localhost:8080/v1/payments/topup -H "X-Timestamp: $TS" -H "X-Signature: sha256=$SIG" -d '{"ref":"pay-001","user":"alice","amount":999999}'
   # 401 {"error":{"code":"guard_failed","message":"the request could not be verified"}}

   # No signature.
   curl -XPOST localhost:8080/v1/payments/topup -d "$BODY"
   # 401 {"error":{"code":"guard_failed","message":"the request could not be verified"}}
   ```

4. Look at the balance of Alice. It increased by 2500 one time only:

   ```sh
   curl -XPOST localhost:8080/v1/wallet/balance -H "X-Api-Key: $ALICE_KEY"
   ```

> **NOTE:** `payments` calls `wallet.credit`, an `Admin` operation with a required scope. A call from another feature skips the access level and the scopes. The guard of `payments` already checked the request.

## All options

### Built-in guards

| Guard | What it checks |
| --- | --- |
| `sdk.HMACSHA256(header, secret, opts)` | A signature of the body. `opts.Encoding` is `"hex"` (the default) or `"base64"`. `opts.Prefix` is removed first, for example `"sha256="`. `opts.TimestampHeader` and `opts.Window` (default 5 minutes, 1 second or more) refuse old requests. |
| `sdk.StaticKey(header, secret)` | A shared key in a header, compared in constant time. If the sender can sign, use a signature in its place. |
| `sdk.AllowIPs(cidrs...)` | The connection comes from one of the networks. It uses the address of the connection, never `X-Forwarded-For`. |
| `sdk.Custom(headers, func)` | Your own check. It sees the headers that it lists. |

All guards in `Guards` must pass.

### Secrets

- `sdk.Secret("PAYMENTS_WEBHOOK_SECRET")` is the name of an environment variable, not the secret. The process that runs the guard reads it.
- The secret must have 16 characters or more. If the variable is missing, the kernel does not start.
- **Change a secret without downtime.** Put the new value in `PAYMENTS_WEBHOOK_SECRET` and the old value in `PAYMENTS_WEBHOOK_SECRET_PREVIOUS`. The guard accepts both. Remove the old value when the sender uses the new one.

### Headers in a handler

A handler sees only the headers that its operation lists in `Headers`, with `r.Headers.Get(name)`. An operation can list 16 headers or fewer. These rules stop the kernel at startup:

- You cannot list `Authorization`, `Cookie` or `Proxy-Authorization`.
- You cannot list a header that the sign-in config uses, for example `X-Api-Key`.
- You cannot list the header of a `StaticKey` guard, because its value is the secret.

A built-in guard sees only the headers that it reads. A `Custom` guard sees the headers that it lists and the headers of the operation.

### Callbacks without a signature

Some providers do not sign their callbacks. For example, the M-Pesa Daraja API does not sign STK push results. Then do these two things:

1. Accept callbacks only from the addresses of the provider:

   ```go
   // MPESA_CALLBACK_CIDRS has the current ranges of Safaricom, with commas
   // between them. Keep them out of the code, because the list changes.
   cidrs := strings.Split(os.Getenv("MPESA_CALLBACK_CIDRS"), ",")
   h.Handle(sdk.Op{
   	Name:   "stk_callback",
   	Access: sdk.Public,
   	Guards: []sdk.Guard{sdk.AllowIPs(cidrs...)},
   	Handle: onSTKCallback,
   })
   ```

2. Before you give value to the customer, confirm the payment with the query API of the provider. Use the callback only as a signal.

> **CAUTION:** Behind a load balancer, the address of the connection is the address of the load balancer. Then `AllowIPs` refuses the provider. Put the allow-list in the load balancer in that case.

### Guards and a separate process

Built-in guards run in the kernel, not in your features process. Thus the secret is in the environment of the kernel (`kernel.env`), and the features process does not need it. A `Custom` guard runs in the features process.
