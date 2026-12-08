---
title: "Concepts"
weight: 1
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

| Term | Meaning |
| --- | --- |
| Feature | A Go value with `Name()` and `Init(h sdk.Host)`. It declares operations in `Init`. |
| Operation (`sdk.Op`) | One thing that a caller can call. It has a name, an access level and a handler. |
| Host (`sdk.Host`) | All that a feature can use: the store, cache, bus, logger and calls to other features. A feature cannot get to anything that is not on this list. |
| Access | `Public` (all callers), `User` (a signed-in user or an operator), `Admin` (an operator only), `Internal` (other features only). |
| Caller | Who calls: `Anonymous`, `EndUser`, `Operator` or `FromFeature`, with the subject, tenant and scopes. Sign-in sets the caller. |
| Scope | A named permission, for example `payments:refund`. A caller holds a set of scopes (`Caller.Scopes`). An operation can require some (`Op.Requires`). |
| Guard | A check on the request itself, for example a webhook signature. A guard can only refuse a request. |

Request bodies and response bodies are **opaque bytes**. The kernel does not read them. Each feature validates its own input.

## What happens on every call

`Dispatch` does these checks in a fixed order. The first check that fails gives the answer.

| # | Check | Status |
| --- | --- | --- |
| 1 | The feature exists | 404 `unknown_feature` |
| 2 | The operation exists. An `Internal` operation that an outside caller calls also gives 404. | 404 `unknown_op` |
| 3 | The feature is switched on | 503 `feature_disabled` |
| 4 | The access level lets the caller in. The policy file can raise the level. | 401 `unauthorized` / 403 `forbidden` |
| 4b | The caller holds each scope in `Requires` and in the policy file. Not checked for calls between features. | 403 `missing_scope` |
| 5 | The body is within the size limit | 413 `too_large` |
| 5b | The guards of the operation pass. Not checked for calls between features. | 401 `guard_failed` |
| 6 | The circuit of the feature is closed (only when circuit breakers are on) | 503 `circuit_open` |
| 7 | The handler runs with a timeout and panic recovery | 504 `timeout`, 500 `internal`, or the status of the handler |

Before step 1, for HTTP calls only, the rate limiter can answer 429 `rate_limited` (when it is on).

If a handler returns status `0`, the kernel sends `200`. If an operation has no `Access`, the kernel refuses all calls to it.
