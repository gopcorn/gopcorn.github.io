---
title: "1. Set up the project"
weight: 1
type: docs
---

In this chapter, you install the two programs that you need, make the project and run it.

You use two programs at run time:

- **The kernel** is a ready-made program. You do not write it. It listens on port 8080, does sign-in and access checks, and keeps the data. You set it with environment variables.
- **The features process** is your program. It runs your features. It talks to the kernel over a Unix socket.

```
curl  --HTTP-->  kernel  --Unix socket-->  features process (your code)
```

## Step 1: Install the programs

1. Install `kernelctl`. It makes projects and features. It also controls a kernel while it runs:

   ```sh
   go install github.com/gopcorn/kernel/cmd/kernelctl@latest
   ```

2. Install the ready-made kernel. Follow [Install the kernel program](/getting-started/#install-the-kernel-program).

3. Make sure that both work:

   ```sh
   kernelctl version
   kernel -version
   ```

   `kernel -version` shows a version number for a release binary. It shows `dev` for a kernel that you build yourself.

## Step 2: Make the project

1. Make a project with the module name `github.com/gopcorn/examples/shop`:

   ```sh
   kernelctl new project github.com/gopcorn/examples/shop
   cd shop
   ```

   Result: the command makes these files:

   | File | What it is |
   | --- | --- |
   | `cmd/features/main.go` | The features process. It lists your features and connects them to the kernel. Only this file imports the `client` module. |
   | `features/hello/hello.go` | An example feature. |
   | `features/hello/hello_test.go` | A test of the example feature. |
   | `kernel.env.example` | The settings of the kernel, as an example. The next chapters use it. |
   | `auth.example.yaml` | An example sign-in config. Chapter 4 uses sign-in. |
   | `admin-tokens.example.json` | An example file of admin tokens. Chapter 10 uses it. |
   | `go.mod` | The module. It requires the newest `sdk` and `client`. |

2. Run the tests:

   ```sh
   go test ./...
   ```

## Step 3: Run the kernel and the features

1. Start both programs:

   ```sh
   kernelctl dev
   ```

   The command builds `cmd/features`, starts the kernel, and starts your features process. It stops both when you press Ctrl+C. In development, the admin token is `change-me-please-0123`. The admin token protects the admin API.

   Result: the log of the kernel shows `listening`. The log of your features shows `feature joined the kernel`. It also shows that you did not set up a sign-in. That is correct for now: all callers are anonymous.

2. In a second terminal, call the example operation:

   ```sh
   curl -XPOST localhost:8080/v1/hello/say -d '{"name":"world"}'
   ```

   Result: a JSON message.

3. Look at the features and their operations:

   ```sh
   export KERNELCTL_TOKEN=change-me-please-0123
   kernelctl features
   kernelctl ops
   ```

4. The admin API is at `http://localhost:8080/admin`. Use `kernelctl`, or run the [dashboard](/dashboard/) and point it at this kernel.

5. Stop the programs with Ctrl+C in the first terminal.

> **NOTE:** `kernelctl` sends its requests to `http://127.0.0.1:8080`. To control a kernel at another address, set `KERNEL_URL`, for example `KERNEL_URL=https://shop.example.com`.

## Step 4: Know where the settings go

The kernel reads its settings from environment variables. `kernelctl dev` also reads the file `kernel.env` in the project directory, if it exists. A variable that you set in your shell wins over the file. You use the file in the next chapters, for example:

```sh
DATABASE_URL=postgres://shop:shop@localhost:5432/shop?sslmode=disable
REDIS_URL=redis://localhost:6379
```

`kernel.env` can contain secrets. Do not commit it. The project `.gitignore` already lists it.

## All options

**Install from a checkout of the kernel.** To use changes that are not released, get the code, make the Go workspace and make projects with `--kernel-path`:

```sh
git clone https://github.com/gopcorn/kernel.git
cd kernel
make init
go install ./cmd/kernelctl ./cmd/kernel
kernelctl new project github.com/gopcorn/examples/shop ~/src/shop --kernel-path "$PWD"
```

**The project directory.** `kernelctl new project <module> [directory]` makes the project in the directory that you give. Without a directory, it uses the last part of the module name.

**The listen address.** The kernel listens on `:8080`. To change it, use `kernelctl dev --addr :9000`. For the kernel alone, use `kernel -addr :9000` or the variable `KERNEL_ADDR`.

**Another kernel binary.** `kernelctl dev` uses the first `kernel` on your `PATH`. To use another file, run `kernelctl dev --kernel ./kernel`.

**Changes while it runs.** `kernelctl dev` watches your `.go` and `.yaml` files and `go.mod`. After a change, it builds `cmd/features` again and restarts only the features process. New operations and new features appear without a restart of the kernel. If the build fails, the old version keeps running.

To turn the watch off, use `kernelctl dev --no-watch`. A change to `kernel.env` needs a restart of `kernelctl dev`.

**Without kernelctl dev.** `kernelctl dev` only starts the two programs with the correct sockets. Chapter 12 shows how to start them yourself, as you do in production.

**The kernel in your own program.** To change the build of the kernel, use `kernelctl new project --embedded`. Chapter 15 tells when and how.
