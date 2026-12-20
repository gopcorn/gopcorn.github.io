---
title: "Getting started"
weight: 2
type: docs
---


This procedure takes about five minutes. It makes a project with one feature and runs it. The project uses the default layout. Your features run in their own process, next to the ready-made kernel.

1. Install the two programs:

   ```sh
   go install github.com/gopcorn/kernel/cmd/kernelctl@latest
   go install github.com/gopcorn/kernel/cmd/kernel@latest
   ```

   `kernelctl` makes and controls projects. `kernel` is the ready-made kernel. To find your version, run `kernelctl version`.

2. Make a project. The project has a feature with the name `hello`:

   ```sh
   kernelctl new project github.com/gopcorn/examples/shop
   cd shop
   ```

3. Add a second feature with the name `orders`. The command also adds the feature to `cmd/features/main.go`:

   ```sh
   kernelctl new feature orders
   ```

4. Start the kernel and your features together:

   ```sh
   kernelctl dev
   ```

   The command builds `cmd/features`, starts `kernel` and starts your features process. It stops both when you press Ctrl-C.

   While it runs, the command watches your `.go` and `.yaml` files, and your `go.mod`. When one changes, it builds `cmd/features` again and restarts only the features process. The kernel keeps running. A new operation or a new feature is available a moment later. If the build fails, the old features keep running and the error shows in the terminal.

   To turn the watch off, use `kernelctl dev --no-watch`. A change to `kernel.env` needs a restart of `kernelctl dev`.

   In development, the admin token is `change-me-please-0123`. The settings of the kernel come from `kernel.env`, if the file exists. See `kernel.env.example`.

5. In a second terminal, call the two features:

   ```sh
   curl -XPOST localhost:8080/v1/hello/say -d '{"name":"world"}'
   curl -XPOST localhost:8080/v1/orders/say -d '{"name":"Sam"}'
   ```

   Result: each call returns a JSON message. These operations are `Public`, so no sign-in is necessary.

6. Control the server while it runs:

   ```sh
   export KERNEL_ADMIN_TOKEN=change-me-please-0123
   kernelctl features                          # state, version, rollout and tenant switches
   kernelctl features off orders               # orders now answers 503 feature_disabled
   kernelctl features percent hello 10         # only 10% of users get hello
   kernelctl features tenant hello acme off    # hello is off for the tenant acme only
   kernelctl ops                               # each operation, its access level, scopes, guards and policy
   kernelctl auth check auth.yaml              # check a sign-in config before you deploy it
   kernelctl policy show                       # the policy file in force; "policy reload" reads it again
   ```

The admin API is at `http://localhost:8080/admin`. To watch one or more kernels in a browser, use the [dashboard](/dashboard/), which is a separate service.

To get a local database, cache and broker, run `make dev-up` in a checkout of the kernel repository. The command shows the environment variables to export. Put them in `kernel.env`.

## Without kernelctl dev

`kernelctl dev` is a convenience for development. It does what you do by hand in production:

```sh
kernel -socket /run/shop/kernel.sock &
KERNEL_SOCKET=/run/shop/kernel.sock FEATURES_SOCKET=/run/shop/features.sock ./features
```

You can start the two programs in any order. If the kernel restarts, the features process joins it again by itself. See [section 8](/reference/separate-process/).

## Install from a checkout

Use this procedure to work on the kernel itself, or to use changes that are not released yet. It gives you the `kernelctl` from the checkout and makes projects that use your local copy of the kernel.

1. Get the code and make the Go workspace:

   ```sh
   git clone https://github.com/gopcorn/kernel.git
   cd kernel
   make init
   ```

2. Install `kernelctl` from the checkout:

   ```sh
   go install ./cmd/kernelctl
   ```

3. Make projects with `--kernel-path`. Add `--embedded` to put the kernel in your program:

   ```sh
   kernelctl new project github.com/gopcorn/examples/shop ~/src/shop --kernel-path "$PWD"
   ```
