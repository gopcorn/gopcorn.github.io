---
title: "Ways to use the kernel"
weight: 1
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

You have two ways to run your features. The first way is the default. Use it unless you have a reason to use the second.

**Default: a features process and the ready-made kernel.** You write features. You do not write a `main` for the kernel.

```
   curl, apps
       |  HTTP :8080
       v
  +----------------------------+  Postgres, Redis, Kafka ...
  | kernel (ready-made binary) |-------------------------------
  +----------------------------+  (the kernel has the credentials)
       |  Unix socket
       v
  +----------------------------+
  | your features process      |  cmd/features: client.Run(...)
  +----------------------------+
```

**Embedded: the kernel in your program.** You write one program with `kernel.New`, and your features run inside it.

```
   curl, apps
       |  HTTP :8080
       v
  +----------------------------+  Postgres, Redis, Kafka ...
  | your program (cmd/server)  |-------------------------------
  |  kernel.New + your features|  (your program has the credentials)
  +----------------------------+
```

| | **Features process and ready-made kernel** (default) | **Embedded kernel** |
| --- | --- | --- |
| What you run | The `kernel` binary, and your own program (`cmd/features`) | One program (`cmd/server`) that builds the kernel with `kernel.New` |
| Who writes `main` for the kernel | Nobody. You set the kernel with environment variables. | You |
| Where the database password and the broker address are | In the kernel only. Your features cannot read them. | In your program |
| New kernel version | Replace the `kernel` binary. Your code does not change. | Update the module and build again |
| Typed calls (`sdk.Provide`, `sdk.Require`) | Between features in the same features process | Between all features |
| Your own code in the kernel (a sign-in method that is not in the config, a storage adapter) | Not possible | Possible |

The two ways use the same features. A feature imports only the `sdk`, so it runs in both ways without a change.

How to start:

| You want | Do this |
| --- | --- |
| A new project in five minutes | `kernelctl new project`. It makes the default layout. See the [Quick start](/getting-started/). |
| A new project with the kernel in your program | `kernelctl new project --embedded`. |
| To add the kernel to a project that you have | Install the `kernel` binary, then write `cmd/features/main.go`. See [section 8](/reference/separate-process/). |
| To try a single feature without a kernel | Test it with `sdktest`. See [section 10](/reference/testing/). |
