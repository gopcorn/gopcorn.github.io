---
title: "Test your feature"
weight: 10
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

## Unit test with the in-memory host

`sdk/sdktest` gives a fake host. It uses the memory adapters. Thus you can test a feature without a kernel or a database.

To test through the real checks, make a kernel in the test:

```go
k := kernel.New(kernel.WithTimeout(time.Second))
if err := k.Use(hello.Feature{}); err != nil { t.Fatal(err) }
if err := k.Start(); err != nil { t.Fatal(err) }

res := k.Dispatch(context.Background(), sdk.Request{
	Feature: "hello", Op: "say", Body: []byte(`{"name":"Sam"}`),
	Caller: sdk.Caller{Kind: sdk.EndUser, Subject: "u1"},
})
// res.Status == 200
```

- To test scopes, set `Scopes` on the caller, for example `sdk.Caller{Kind: sdk.EndUser, Subject: "u1", Scopes: sdk.Scopes("payments:refund")}`.
- To test guards, use `sdktest.Host.RunGuards`. `Dispatch` without HTTP has no headers, so guards refuse those calls.
- Always run tests with `-race`.

## Conformance suite

`conformance.Run` checks that a kernel gives the documented statuses over HTTP. Run it on your own build:

```go
func TestConformance(t *testing.T) {
	conformance.Run(t, func(t *testing.T, features ...sdk.Feature) http.Handler {
		k := kernel.New(
			kernel.WithTimeout(conformance.Timeout),
			kernel.WithMaxBody(conformance.MaxBody),
			kernel.WithAdminToken(conformance.AdminToken),
			kernel.WithAuthenticate(conformance.Authenticate),
		)
		for _, f := range features {
			if err := k.Use(f); err != nil { t.Fatal(err) }
		}
		if err := k.Start(); err != nil { t.Fatal(err) }
		return k.Handler()
	})
}
```

A kernel that supports policy files must also pass `conformance.RunPolicy`. Its factory gets the path of the policy file. It returns the error from `Start`, because some tests expect the kernel to refuse a policy.
