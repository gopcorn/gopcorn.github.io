---
title: "Getting started"
weight: 1
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

This procedure takes approximately five minutes. It makes a project with one feature and runs it.

1. Install the CLI:

   ```sh
   go install github.com/gopcorn/kernel/cmd/kernelctl@latest
   ```

   > **NOTE:** Scopes, guards, the sign-in config and the policy file need `kernelctl` v0.1.1 or later. To find your version, run `kernelctl version`.

2. Make a project. The project has a feature with the name `hello`:

   ```sh
   kernelctl new project github.com/acme/shop
   cd shop
   ```

3. Add a second feature with the name `orders`. The command also adds the feature to `cmd/server/main.go`:

   ```sh
   kernelctl new feature orders
   ```

4. Start the server:

   ```sh
   KERNEL_ADMIN_TOKEN=change-me-please-0123 go run ./cmd/server
   ```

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

The dashboard is at `http://localhost:8080/admin/ui`. Paste the admin token to sign in.

To get a local database, cache and broker, run `make dev-up` in a checkout of the kernel repository. The command shows the environment variables to export.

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

3. Make projects with `--kernel-path`:

   ```sh
   kernelctl new project github.com/acme/shop ~/src/shop --kernel-path "$PWD"
   ```
