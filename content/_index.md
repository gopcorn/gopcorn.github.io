---
title: "Gopcorn Kernel Documentation"
---

The Gopcorn [kernel](https://github.com/gopcorn/kernel) is like the [kernel of an operating system](https://www.geeksforgeeks.org/operating-systems/kernel-in-operating-system/), but for cloud applications. It is between your features and the shared resources, for example databases, caches and message brokers.

A feature is a normal Go package, for example deposits, a wallet or withdrawals. Features do not call each other directly. They call each other through the kernel. Each feature declares its operations and the access level of each operation.

The kernel does the same checks on every call. It checks that the feature is on. It checks that the caller can use the operation. It checks that the request is not too large. The kernel does not read or check the data that features send. Each feature checks its own input.

You can switch features on and off while the kernel runs. Use the admin API, the `kernelctl` command or the [dashboard](/dashboard/). The dashboard is a separate service that shows a whole fleet of kernels.

These docs are about **kernel v1.7**.

## Choose how to use it

You have two ways to run your features. The first way is the default.

| | Default: a features process and the ready-made kernel | Embedded: the kernel in your program |
| --- | --- | --- |
| You run | The `kernel` binary and your own program (`cmd/features`) | One program (`cmd/server`) with `kernel.New` |
| You write | Features only. You set the kernel with environment variables. | Features and the `main` of the kernel |
| Start with | `kernelctl new project` | `kernelctl new project --embedded` |
| Best for | Most projects. The kernel has the database password and the broker address, and your code does not. A kernel update is a new binary. | Your own sign-in code, your own storage adapter, or one binary to deploy |

[Compare the two ways](/options/) and see what to do for your case.

## Start here

{{< cards >}}
  {{< card link="/options/" title="Ways to use the kernel" icon="switch-horizontal" subtitle="Compare the default layout with the embedded kernel, and choose how to start." >}}
  {{< card link="/getting-started/" title="Getting started" icon="play" subtitle="Make a project with kernelctl and run it in five minutes." >}}
  {{< card link="/reference/" title="Tutorial" icon="code" subtitle="Build a shop, from one feature to features that talk to each other, with sign-in, Postgres, Redis and Kafka." >}}
  {{< card link="/guides/" title="Guides" icon="book-open" subtitle="Three short guides, from one feature to a project with services." >}}
  {{< card link="/operate/" title="Operate" icon="cog" subtitle="Config files, logs, metrics, runners, workflows, the admin API and the list of batteries." >}}
  {{< card link="/security/" title="Secure the kernel" icon="shield-check" subtitle="Protect the kernel: TLS, the admin routes, tokens, the socket and the database." >}}
  {{< card link="/versions/" title="Versions" icon="tag" subtitle="The current release of each module, and the minimum versions." >}}
{{< /cards >}}
