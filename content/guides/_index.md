---
title: "Guides"
weight: 2
type: docs
---


Each guide uses the result of the guide before it. Each guide ends with something that you can run. Each feature is split into files: one for the feature, one for the code that its operations share, and one for each operation. [Guide 1](/guides/one-feature/) explains the layout. The numbered sections after the guides are the reference.

| Guide | You make | You learn |
| --- | --- | --- |
| [1. One feature](/guides/one-feature/) | A hit counter | Operations, access levels, the store, a test |
| [2. Two features that call each other](/guides/two-features/) | Orders that charge a wallet | Typed calls, the on/off switch of a provider, sign-in with API keys, scopes |
| [3. A project with services](/guides/services/) | Orders, wallet and notifier on Postgres, Redis and Kafka | Separate processes, calls and events through the kernel, a production setup |
| [4. sqlc and an ORM](/guides/sqlc-and-orm/) | A query with sqlc, Bun and SQL by hand | The adapters, one transaction, the casts for `uuid` and `jsonb` |
