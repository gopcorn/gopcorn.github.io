---
title: "Gopcorn Kernel Documentation"
---

The Gopcorn [kernel](https://github.com/gopcorn/kernel) is like the [kernel of an operating system](https://www.geeksforgeeks.org/operating-systems/kernel-in-operating-system/), but for cloud applications. It is between your features and the shared resources, for example databases, caches and message brokers.

A feature is a normal Go package, for example deposits, a wallet or withdrawals. Features do not call each other directly. They call each other through the kernel. Each feature declares its operations and the access level of each operation. The kernel does the same checks on every call: it checks that the feature is on, that the caller can use the operation, and that the request is not too large. The kernel does not read or validate the data that features send. Each feature validates its own input.

You can switch features on and off while the kernel runs, with an admin API, the `kernelctl` command or the dashboard.

## Start here

{{< cards >}}
  {{< card link="/getting-started/" title="Getting started" icon="play" subtitle="Make a project with one feature and run it in five minutes." >}}
  {{< card link="/guides/" title="Guides" icon="book-open" subtitle="Three guides, from one feature to a project with Postgres, Redis and Kafka." >}}
  {{< card link="/reference/" title="Reference" icon="code" subtitle="Each part of the kernel in detail: features, sign-in, storage, the admin API." >}}
  {{< card link="/versions/" title="Versions" icon="tag" subtitle="The current release of each module, and the minimum versions." >}}
{{< /cards >}}
