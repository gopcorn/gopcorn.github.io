---
title: "Upgrade from 0.x"
weight: 5
type: docs
---

Version 1.0.0 is the first stable release. Before it, a minor release could change the API. This page lists each change from 0.x that can break your code or your set-up, and what to do. From 1.0.0, only a major release can break your code (see `COMPATIBILITY.md` in the kernel repository).

## Before you start

1. Upgrade the modules in this order: `sdk` and `proto`, then `client`, `kernel` and `adapters`, then `kernelctl`. Run `go get github.com/gopcorn/kernel/<module>@latest` in your project for each module that you use.
2. Upgrade the kernel and the client together. A kernel with sessions (kernel v0.1.5 and later) refuses a client older than v0.1.6. Use version 1.0.0 of every module. The message says to upgrade the client.
3. Run your tests. Run `kernelctl ops` against a test kernel and look at the access and scopes of each operation.

## Changes in your Go code

These changes are for programs that use the `kernel` package (the embedded kernel). If you only write features with the `sdk` package, you have nothing to change here.

| Before | After |
| --- | --- |
| `kernel.Rule` | `kernel.RateRule` |
| `kernel.RuleInfo` | `kernel.RateRuleInfo` |
| `kernel.WithAdminToken(t)` | `kernel.WithAdminTokens(kernel.AdminToken{Name: "admin", Token: t, Scopes: []string{"*"}})` |
| `k.TracingOn()`, `k.InjectTrace(ctx, h)`, `k.ExtractTrace(ctx, h)` | `k.Bridge().TracingOn()`, `k.Bridge().InjectTrace(ctx, h)`, `k.Bridge().ExtractTrace(ctx, h)` |
| `kernel.ForwardedRequest(ctx)` | `k.Bridge().ForwardedRequest(ctx)` |
| `auth.Provider` | No longer exported. Nothing took it as an argument. |

`Bridge` is for the ready-made kernel. Your own program does not need it, and it can change in a minor release.

`sdk.Host` is for features to call. Do not write your own type that implements it. A minor release can add methods to it. For tests, use `sdktest.Host`.

## Changes in how the kernel behaves

| Change | What to do |
| --- | --- |
| The kernel refuses a broker without an outbox. Events could be lost between the database commit and the broker. | Use Postgres with the outbox, or set `KERNEL_EVENTS=at-most-once` to accept the loss. |
| On MariaDB, the SQL of each feature runs with its own database user. A feature can no longer read the tables of another feature. | Nothing, if each feature uses only its own tables. To keep the old behaviour, set `KERNEL_MARIADB_SQL=shared`. This is not safe. |
| A features process gets a session when it says hello. Calls without it are refused. | Upgrade `client` to v0.1.6 or later. |
| The kernel blocks an address after 5 failed admin sign-ins in 5 minutes, for 15 minutes. | Set `KERNEL_ADMIN_LOCKOUT=off` or your own values if a proxy gives all callers one address. |
| Socket messages have a limit (16 MiB each, 8 MiB for a query result). | Page large query results with `LIMIT`. |
| A write in `InTx` over the socket does not wait for an answer. A failed write stops the commit. | Nothing, if your code checks the error of `Commit`. Do not read the error of a `Put` as the only signal. |
| The Postgres outbox table gets a `created_at` column. | Nothing. The kernel adds it at start. |
| The default admin token (`change-me-please-0123`) shows as a warning in `GET /admin/security`. | Set `KERNEL_ADMIN_TOKEN` to a long random value. |

## New settings that you can use

| Setting | Use |
| --- | --- |
| `KERNEL_TLS_CERT`, `KERNEL_TLS_KEY`, `KERNEL_TLS_CLIENT_CA` | HTTPS and a client certificate. `SIGHUP` reads them again. |
| `-admin-addr`, `KERNEL_ADMIN_ADDR` | Serve the admin API and metrics on their own address. |
| `KERNEL_SOCKET_TOKEN_FILE`, `KERNEL_SOCKET_UIDS` | A secret and a list of users for the socket. |
| `KERNEL_RATE_LIMIT_SCOPE=shared` | Rate limits shared by several kernels through Redis. |
| `NAME_FILE` for secrets | Read `DATABASE_URL`, `REDIS_URL`, `KERNEL_ADMIN_TOKEN` and others from a file. |
| `expires` in the tokens file | An admin token that ends on a date. |

See [Secure the kernel](/security/) for how to use them together.

## Check the upgrade

1. Start the kernel and your features process. The log of the kernel shows each feature that joins.
2. Read `GET /admin/security` (or the Security page of the [dashboard](/dashboard/)). It must show no warning that you did not expect.
3. Run the calls of your own tests through the kernel.
4. Restart the kernel while the features process runs. The features process joins again within a few seconds.
