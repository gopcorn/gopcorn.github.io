---
title: "1. Set up the project"
weight: 1
type: docs
---

In this chapter, you install `kernelctl`, make the project and run it.

## Step 1: Install kernelctl

`kernelctl` makes projects and features. It also controls a kernel while it runs.

1. Install it:

   ```sh
   go install github.com/gopcorn/kernel/cmd/kernelctl@latest
   ```

2. Make sure that it is v0.1.1 or later:

   ```sh
   kernelctl version
   ```

## Step 2: Make the project

1. Make a project with the module name `github.com/acme/shop`:

   ```sh
   kernelctl new project github.com/acme/shop
   cd shop
   ```

   Result: the command makes these files:

   | File | What it is |
   | --- | --- |
   | `cmd/server/main.go` | The server. It makes a kernel, loads the features and listens on port 8080. Only this file imports the `kernel` module. |
   | `features/hello/hello.go` | An example feature. |
   | `features/hello/hello_test.go` | A test of the example feature. |
   | `auth.example.yaml` | An example sign-in config. Chapter 4 uses sign-in. |
   | `go.mod` | The module. It requires the newest `sdk` and `kernel`. |

2. Run the tests:

   ```sh
   go test ./...
   ```

## Step 3: Run the server

1. Start the server. The admin token protects the admin API. It must have 16 characters or more:

   ```sh
   KERNEL_ADMIN_TOKEN=change-me-please-0123 go run ./cmd/server
   ```

   Result: the log shows `listening on :8080`. It also shows that `KERNEL_AUTH_CONFIG` is not set. That is correct for now: all callers are anonymous.

2. In a second terminal, call the example operation:

   ```sh
   curl -XPOST localhost:8080/v1/hello/say -d '{"name":"world"}'
   ```

   Result: a JSON message.

3. Look at the features and their operations:

   ```sh
   export KERNEL_ADMIN_TOKEN=change-me-please-0123
   kernelctl features
   kernelctl ops
   ```

4. Open the dashboard at `http://localhost:8080/admin/ui`. Paste the admin token to sign in.

5. Stop the server with Ctrl+C.

> **NOTE:** `kernelctl` sends its requests to `http://127.0.0.1:8080`. To control a kernel at another address, set `KERNEL_URL`, for example `KERNEL_URL=https://shop.example.com`.

## All options

**Install from a checkout of the kernel.** To use changes that are not released, get the code, make the Go workspace and make projects with `--kernel-path`:

```sh
git clone https://github.com/gopcorn/kernel.git
cd kernel
make init
go install ./cmd/kernelctl
kernelctl new project github.com/acme/shop ~/src/shop --kernel-path "$PWD"
```

**The project directory.** `kernelctl new project <module> [directory]` makes the project in the directory that you give. Without a directory, it uses the last part of the module name.

**The listen address.** The server listens on `:8080`. To change it, set `ADDR`, for example `ADDR=:9000`.

**Your own main.** `cmd/server/main.go` is normal Go code. You change it in the next chapters. You can also write a `main` from the start. The only necessary parts are `kernel.New`, `k.Use` for each feature, `k.Start` and an HTTP server for `k.Handler()`.
