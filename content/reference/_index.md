---
title: "Reference"
weight: 3
type: docs
sidebar:
  open: true
---

This reference is a tutorial. You make one project, a small shop, from the start to the end. Each chapter adds one part of the kernel, and each chapter ends with something that you can run and test.

The shop uses the **default layout**: your features run in their own program, next to the ready-made `kernel`. You do not write a `main` for the kernel. You set the kernel with environment variables. If you must put the kernel in your own program, chapter 15 shows how. The [options page](/options/) compares the two ways.

A feature starts in one file. From chapter 3, the features of the shop are split into files: one file for the feature, one for the code that its operations share, and one for each operation. A feature with many operations and much logic stays easy to read and to change.

When the kernel has more than one option for a task, the steps use one option. For example, the shop keeps its data in Postgres. The section **All options** at the end of each chapter tells about the other options, for example MariaDB, SQLite and MongoDB.

## What you make

```
                     clients (curl, apps)        payment provider
                             |                          |
                             v  HTTP :8080              v  signed webhook
        +-----------------------------------------------------------+
        |                    kernel (ready-made)                    |
        |  sign-in, access levels, scopes, guards, limits, flags    |----- Postgres (data, outbox, flags)
        +-----------------------------------------------------------+----- Redis    (cache)
                             | Unix socket (gRPC)          ---------------- Kafka    (events)
        +-----------------------------------------------------------+
        |                   features process (yours)                |
        |   catalog     wallet     orders     notifier     payments |
        +-----------------------------------------------------------+
```

| Feature | What it does |
| --- | --- |
| `catalog` | Shows the products. Staff add products. |
| `wallet` | Keeps the balance of each user. Staff add money. Other features take money. |
| `orders` | Takes an order. It gets the price from `catalog` and charges `wallet`. |
| `notifier` | Tells a user about each order. It reacts to an event. |
| `payments` | Receives signed top-ups from a payment provider and adds the money to `wallet`. |

## Chapters

| Chapter | You add | You learn |
| --- | --- | --- |
| [1. Set up the project](set-up/) | A project that runs | `kernelctl`, the ready-made kernel, the features process, the admin API |
| [2. Write your first feature](first-feature/) | `catalog` with a fixed list | Operations, `sdk.JSON`, validation, errors, unit tests |
| [3. Keep data in the store](store/) | Staff add products | The store, transactions, the `Admin` access level |
| [4. Sign in callers and control access](sign-in/) | API keys for a user and for staff | Sign-in, access levels, scopes |
| [5. Keep data in Postgres](postgres/) | Postgres | Storage, schemas, SQL tables and migrations, durable switches |
| [6. Cache data in Redis](cache/) | Redis | Cache key spaces |
| [7. Make features call each other](calls/) | `wallet` and `orders` | Calls through the kernel, `Internal` operations, idempotency |
| [8. Send events through Kafka](events/) | `notifier` | Events, the outbox, at-least-once delivery |
| [9. Accept webhooks with guards](guards/) | `payments` | Guards, signatures, secrets |
| [10. Control the kernel while it runs](control/) | Admin tokens and a policy | Switches, rollouts, tenants, policy, dashboard, audit |
| [11. Prepare for production](production/) | Limits and tracing | Rate limits, circuit breakers, health, metrics, traces |
| [12. Run the two programs yourself](separate-process/) | A deployment | The socket, the order of starting, every setting of the kernel |
| [13. Test your features](testing/) | — | All the ways to test a feature |
| [14. Quick reference](quick-reference/) | — | The `sdk` types, status codes and settings on one page |
| [15. Put the kernel in your program](embedded/) | — | The embedded kernel: when to use it, and how |
| [16. Configure, log and measure](configure/) | A config file, logs and metrics | Layers of config, config for a feature, compiled config, log files, Prometheus |
| [17. Run work in the background](runners/) | `digest` | Runners, restarts, one instance at a time |
| [18. Long processes with workflows](workflows/) | `fulfil` | Workflows on Temporal, signals, timers, tests |

Do the chapters in sequence. Each chapter uses the result of the chapter before it.

## What you need

- Go 1.27 or later.
- Docker with Docker Compose, for Postgres, Redis and Kafka (from chapter 5).
- `curl`, `openssl`, `shasum` and `jq`. On Linux, you can use `sha256sum` in place of `shasum -a 256`.

## Words that this reference uses

| Word | Meaning |
| --- | --- |
| Kernel | The ready-made `kernel` program. It does sign-in, access checks, storage, cache, events and the admin API. |
| Features process | Your program (`cmd/features`). It runs your features and talks to the kernel over a Unix socket. |
| Feature | A Go package that the kernel loads, for example `catalog`. It has a name and declares its operations. It imports only the `sdk` module. |
| Operation | One thing that a caller can call, for example `catalog.get`. Each operation is `POST /v1/{feature}/{op}`. |
| Host | All that a feature can use: the store, the cache, the bus, the logger and calls to other features. A feature gets to nothing else. |
| Caller | Who calls: anonymous, an end user, an operator, or another feature. The sign-in sets the caller. |
| Access level | Who can call an operation: `Public`, `User`, `Admin` or `Internal`. |
| Scope | A named permission, for example `wallet:credit`. An operation can require scopes. |
| Guard | A check on the request itself, for example a signature. |

The kernel does the same checks, in the same order, on every call. Thus a feature does not do these checks itself:

| # | Check | Answer if it fails |
| --- | --- | --- |
| 1 | The feature exists. | 404 `unknown_feature` |
| 2 | The operation exists. An outside call to an `Internal` operation also gets this answer. | 404 `unknown_op` |
| 3 | The feature is on (for this tenant and user). | 503 `feature_disabled` |
| 4 | The access level lets the caller in. | 401 `unauthorized` or 403 `forbidden` |
| 5 | The caller holds each required scope. | 403 `missing_scope` |
| 6 | The body is not too large. | 413 `too_large` |
| 7 | Each guard passes. | 401 `guard_failed` |
| 8 | The circuit of the feature is closed. | 503 `circuit_open` |
| 9 | The handler runs, with a timeout. | The answer of the handler, 504 `timeout` or 500 `internal` |

Before check 1, the rate limiter can answer 429 `rate_limited`. Calls from one feature to another skip checks 4, 5 and 7.

The kernel does not read the bodies of requests and answers. Each feature validates its own input.
