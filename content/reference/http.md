---
title: "Call it over HTTP"
weight: 5
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

Each operation is `POST /v1/{feature}/{op}`:

```sh
curl -X POST localhost:8080/v1/hello/say \
  -H 'Content-Type: application/json' \
  -H "X-Api-Key: $ALICE_KEY" \
  -H 'Idempotency-Key: 7f3c...' \
  -d '{"name":"Sam"}'
```

- The sign-in header depends on your config. This example uses an API key. A `jwt` provider uses `Authorization: Bearer <token>`.
- The kernel gives the body and the `Idempotency-Key` header to the feature without changes.
- The response status and body are the same as the handler returned.
- To find related log lines, send `X-Request-ID` (64 characters or fewer). If you do not send one, the kernel makes one. The response always has it.
- Errors from the kernel and from `sdk.Err` are JSON: `{"error":{"code":"...","message":"..."}}`.
