---
title: "Modules and installation"
weight: 2
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

This repository has several Go modules. Each module has its own versions and releases:

| Module | Import path | You use it to |
| --- | --- | --- |
| `sdk` | `github.com/gopcorn/kernel/sdk` | Write features. **Features import only this module.** |
| `kernel` | `github.com/gopcorn/kernel/kernel` | Make a kernel in your own `main`. The package `kernel/auth` reads sign-in configs. |
| `adapters` | `github.com/gopcorn/kernel/adapters` | Connect to storage, a cache and brokers: Postgres, MariaDB, SQLite, MongoDB, Redis/Valkey, RabbitMQ, Kafka, NATS, Redis Streams, and OpenTelemetry tracing. |
| `cmd/kernelctl` | `github.com/gopcorn/kernel/cmd/kernelctl` | Make projects and features, check sign-in configs, and control a running kernel. |
| `client` | `github.com/gopcorn/kernel/client` | Run features in a separate process over a Unix socket. |
| `conformance` | `github.com/gopcorn/kernel/conformance` | Test a kernel build. All builds must pass this suite. |
| `conformance/testfeatures` | `github.com/gopcorn/kernel/conformance/testfeatures` | Small features for tests. |

Install the modules that you need at a released version:

```sh
go get github.com/gopcorn/kernel/sdk@latest        # in a feature repository
go get github.com/gopcorn/kernel/kernel@latest     # in the repository that builds the kernel
go get github.com/gopcorn/kernel/adapters@latest   # for Postgres, Redis, brokers and the other adapters
```

Current releases: `sdk` v0.1.3, `kernel` v0.1.3, `adapters` v0.1.2, `conformance` v0.1.2, `client` v0.1.3, `proto` v0.1.1 and `kernelctl` v0.1.1. To find newer releases, use `git tag`.

> **NOTE:** Scopes, guards, the sign-in config (`kernel/auth`) and the policy file need `sdk` v0.1.3, `kernel` v0.1.2, `client` v0.1.3 and `kernelctl` v0.1.1, or later. The dashboard and `GET /admin/whoami` need `kernel` v0.1.3 or later.

> **NOTE:** You cannot install `client` v0.1.1, because it requires an `sdk` version that was not published. Use v0.1.2 or later. Before version 1.0, a minor release can change the API.

Rules:

- `sdk` imports no other module from this repository. `kernel` imports only `sdk`. To check this, run `make isolation MODPATH=github.com/gopcorn/kernel`.
- Your feature module imports `sdk`. For typed calls, it also imports the small `api` module of the other feature. It never imports the `kernel` module.
