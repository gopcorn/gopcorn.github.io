---
title: "Versions"
weight: 4
type: docs
---


The kernel repository has several Go modules. Each module has its own version and releases. This table shows the newest release of each module.

| Module | Version | You use it to |
| --- | --- | --- |
| `sdk` | [v1.4.0](https://github.com/gopcorn/kernel/releases/tag/sdk/v1.4.0) | Write features. Features import only this module. |
| `kernel` | [v1.9.2](https://github.com/gopcorn/kernel/releases/tag/kernel/v1.9.2) | Build the kernel in your own program (the embedded kernel). The package `kernel/auth` reads sign-in configs. The release also has the ready-made `kernel` program for Linux. |
| `adapters` | [v1.4.0](https://github.com/gopcorn/kernel/releases/tag/adapters/v1.4.0) | Connect to storage, a cache, brokers and tracing. |
| `client` | [v1.3.0](https://github.com/gopcorn/kernel/releases/tag/client/v1.3.0) | Run your features in their own process, next to the ready-made kernel. |
| `conformance` | [v1.2.0](https://github.com/gopcorn/kernel/releases/tag/conformance/v1.2.0) | Test a kernel build. |
| `proto` | [v1.3.0](https://github.com/gopcorn/kernel/releases/tag/proto/v1.3.0) | Read and write the messages between the kernel and a features process. |
| `cmd/kernelctl` | [v1.8.0](https://github.com/gopcorn/kernel/releases/tag/cmd/kernelctl/v1.8.0) | Make projects and features, start the kernel and your features for development, and control a running kernel. |
| `cmd/kernel` | [v1.2.1](https://github.com/gopcorn/kernel/releases/tag/cmd/kernel/v1.2.1) | The source of the ready-made `kernel` program. You do not import it. See [The ready-made kernel](#the-ready-made-kernel). |

To install these versions, use the command for each module that you need:

```sh
go get github.com/gopcorn/kernel/sdk@v1.4.0
go get github.com/gopcorn/kernel/kernel@v1.9.2
go get github.com/gopcorn/kernel/adapters@v1.4.0
go get github.com/gopcorn/kernel/client@v1.3.0
go get github.com/gopcorn/kernel/conformance@v1.2.0
go get github.com/gopcorn/kernel/proto@v1.3.0
go install github.com/gopcorn/kernel/cmd/kernelctl@v1.8.0
```

To get the newest release at a later time, use `@latest` in place of the version.

## The ready-made kernel

The ready-made `kernel` program comes from the module `cmd/kernel`. You do not import this module. You install the program, and you set it with environment variables.

The release of the `kernel` module has the program as a file for Linux. The `cmd/kernel` release has no file. Download the file, or build the program from a checkout. See [Install the kernel program](/getting-started/#install-the-kernel-program).

Its version is the version of the `kernel` module that it was built with. A binary that you build yourself shows `dev` for `kernel -version`. The release binaries for Linux show their version number. See [Run the two programs yourself](/reference/separate-process/).

## Minimum versions

| You use | You need |
| --- | --- |
| Scopes, guards, the sign-in config (`kernel/auth`) and the policy file | `sdk` v0.1.3, `kernel` v0.1.2, `client` v0.1.3 and `kernelctl` v0.1.1, or later |
| `GET /admin/whoami` | `kernel` v0.1.3 or later |
| A first Kafka publish to a new topic without errors | `adapters` v0.1.2 or later |
| An `sdk.Err` from `Validate` that keeps its status | `sdk` v0.1.4 or later |
| Versions of features in a separate process | `client` v0.1.4 or later |
| Generated files that are `gofmt`-clean | `kernelctl` v0.1.2 or later |
| SQL, typed calls and traces in a features process, the default project layout, `kernelctl dev`, and the ready-made kernel with `-expect` set automatically | `sdk` v0.1.5, `proto` v0.1.3, `kernel` v0.1.4, `client` v0.1.5, `adapters` v0.1.3 and `kernelctl` v0.1.3, or later |
| Version 1.0.0 of every module. From here, only a major release breaks an API (see [Upgrade from 0.x](/upgrade/)) | all modules v1.0.0 or later |
| Signed callback URLs (`sdk.SignedURL`, `sdk.SignCallbackURL`, `Op.Callback`, `KERNEL_CALLBACK_REPLAY`), `sdk.Once`, `KERNEL_ENV=production` and its default limits, `KERNEL_RATE_LIMIT_ON_FAILURE`, the MariaDB outbox and derived feature passwords | `sdk` v1.1.0, `proto` v1.1.0, `kernel` v1.1.1, `client` v1.1.1, `adapters` v1.1.1 and `conformance` v1.1.1, or later |
| A config file with layers and a section for each feature (`Host.Config`). Config compiled into the binary (`kernelctl build`), and `--without` for `kernelctl build`. Configurable logs with rotation. Prometheus runtime and pool metrics. Runners (`sdk.Runner`, exclusive runners), and workflows on Temporal. Production checks for these settings | `sdk` v1.2.0, `proto` v1.2.0, `kernel` v1.2.0, `client` v1.2.0, `adapters` v1.2.0, `conformance` v1.2.0 and `kernelctl` v1.1.0, or later |
| TLS and a separate admin address. Socket sessions and the socket secret. The lockout of admin sign-ins. Events and storage views in the admin API. Shared rate limits. `NAME_FILE` secrets | `kernel` v0.1.5, `client` v0.1.6, `proto` v0.1.4, `adapters` v0.1.4 or later |
| `kernelctl workflows` and the admin workflow routes for an engine in a features process. The kernel holds the lock of an exclusive runner in a features process | `kernel` v1.3.0, `client` v1.3.0, `proto` v1.3.0 or later |
| `sdk.StatusError`, `sdk.StatusCode`, and an empty code in `sdk.Err` or `sdk.Fail` that is filled in from the status | `sdk` v1.3.0 or later |
| `kernelctl dev` restarts the features process when your code changes (`--no-watch` turns it off) | `kernelctl` v1.3.0 or later |
| `sdk.InSQL`. A feature with SQL migrations on the in-memory storage stops the kernel at startup | `sdk` v1.4.0 and `kernel` v1.4.0, or later |
| The [dashboard](/dashboard/) as a separate service: `GET /admin/stream`, the scope `actor:assert` and `on_behalf_of` in the audit log. The kernel no longer serves `/admin/ui` (see [Upgrade to 1.7](/upgrade-1-7/)) | `kernel` v1.7.0 or later |
| `GET /admin/logs`, the scope `log:read` and `KERNEL_LOG_BUFFER` (see [Logs](/operate/logging/#read-the-log-with-the-admin-api)) | `kernel` v1.8.0 or later |
| The ready-made kernel reads admin tokens only from the file in `KERNEL_ADMIN_TOKENS_FILE` (see [Admin tokens file](/operate/admin-api/#admin-tokens-file)). `kernelctl dev` makes a temporary tokens file | `kernel` v1.9.0 and `kernelctl` v1.7.0, or later |
| `kernelctl` sends the token in `KERNELCTL_TOKEN`. `kernelctl new project` makes `admin-tokens.example.json` | `kernelctl` v1.8.0 or later |

> **NOTE:** You cannot install `client` v0.1.1, because it requires an `sdk` version that was not published. Use v0.1.2 or later.

> **NOTE:** Do not use `kernel`, `client`, `adapters` or `conformance` v1.1.0. They were tagged while their `go.mod` files still required `sdk` v1.0.0, which lacks the callback API, so they do not build against it. Use v1.1.1 or later. Version v1.1.2 of each retracts v1.1.0, so `go get` and `go list -m -u` warn you about it.

> **NOTE:** Before version 1.0, a minor release can change the API. Read the change log of each module before you upgrade.

## Change logs

Each module has a change log in the kernel repository, for example [`kernel/CHANGELOG.md`](https://github.com/gopcorn/kernel/blob/main/kernel/CHANGELOG.md). All releases are on the [releases page](https://github.com/gopcorn/kernel/releases).
