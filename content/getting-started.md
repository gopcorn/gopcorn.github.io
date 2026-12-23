---
title: "Getting started"
weight: 2
type: docs
---


This procedure takes about five minutes. It makes a project with one feature and runs it. The project uses the default layout. Your features run in their own process, next to the ready-made kernel.

1. Install `kernelctl`. It makes and controls projects:

   ```sh
   go install github.com/gopcorn/kernel/cmd/kernelctl@latest
   ```

   To find your version, run `kernelctl version`.

2. Install the `kernel` program. It is the ready-made kernel. Follow [Install the kernel program](#install-the-kernel-program) below, then come back to this step.

3. Make a project. The project has a feature with the name `hello`:

   ```sh
   kernelctl new project github.com/gopcorn/examples/shop
   cd shop
   ```

4. Add a second feature with the name `orders`. The command also adds the feature to `cmd/features/main.go`:

   ```sh
   kernelctl new feature orders
   ```

5. Start the kernel and your features together:

   ```sh
   kernelctl dev
   ```

   The command builds `cmd/features`, starts `kernel` and starts your features process. It stops both when you press Ctrl-C.

   While it runs, the command watches your `.go` and `.yaml` files, and your `go.mod`. When one changes, it builds `cmd/features` again and restarts only the features process. The kernel keeps running. A new operation or a new feature is available a moment later. If the build fails, the old features keep running and the error shows in the terminal.

   To turn the watch off, use `kernelctl dev --no-watch`. A change to `kernel.env` needs a restart of `kernelctl dev`.

   In development, the admin token is `change-me-please-0123`. The settings of the kernel come from `kernel.env`, if the file exists. See `kernel.env.example`. For your own admin tokens, copy `admin-tokens.example.json` to `admin-tokens.json` and set `KERNEL_ADMIN_TOKENS_FILE`.

6. In a second terminal, call the two features:

   ```sh
   curl -XPOST localhost:8080/v1/hello/say -d '{"name":"world"}'
   curl -XPOST localhost:8080/v1/orders/say -d '{"name":"Sam"}'
   ```

   Result: each call returns a JSON message. These operations are `Public`, so no sign-in is necessary.

7. Control the server while it runs:

   ```sh
   export KERNELCTL_TOKEN=change-me-please-0123
   kernelctl features                          # state, version, rollout and tenant switches
   kernelctl features off orders               # orders now answers 503 feature_disabled
   kernelctl features percent hello 10         # only 10% of users get hello
   kernelctl features tenant hello acme off    # hello is off for the tenant acme only
   kernelctl ops                               # each operation, its access level, scopes, guards and policy
   kernelctl auth check auth.yaml              # check a sign-in config before you deploy it
   kernelctl policy show                       # the policy file in force; "policy reload" reads it again
   ```

`kernelctl dev` makes a temporary admin tokens file. It holds the development token `change-me-please-0123`. `kernelctl` sends the token in `KERNELCTL_TOKEN`. To use your own tokens, see [Admin tokens file](/operate/admin-api/#admin-tokens-file).

The admin API is at `http://localhost:8080/admin`. To watch one or more kernels in a browser, use the [dashboard](/dashboard/), which is a separate service.

To get a local database, cache and broker, run `make dev-up` in a checkout of the kernel repository. The command shows the environment variables to export. Put them in `kernel.env`.

## Install the kernel program

The release page has the `kernel` program as a file for Linux. For other systems, you build the program from a checkout. Do not use `go install` for the kernel: it can fetch an old version of the kernel code that does not build.

**On Linux**, use these commands. They download the file and check its checksum. Set `VERSION` to the newest `kernel/v...` tag on the [releases page](https://github.com/gopcorn/kernel/releases):

```sh
VERSION=v1.9.1
ARCH=$(uname -m | sed 's/x86_64/amd64/; s/aarch64/arm64/')
BASE=https://github.com/gopcorn/kernel/releases/download/kernel%2F$VERSION
curl -fsSLO $BASE/kernel-linux-$ARCH
curl -fsSLO $BASE/checksums.txt
sha256sum -c checksums.txt --ignore-missing
sudo install -m 0755 kernel-linux-$ARCH /usr/local/bin/kernel
kernel -version
```

Result: `kernel -version` shows the version number.

**On macOS and Windows**, build the program from a checkout. This procedure needs Go and Git:

```sh
git clone https://github.com/gopcorn/kernel.git
cd kernel
make init
(cd cmd/kernel && go build -o "$(go env GOPATH)/bin/kernel" .)
kernel -version
```

Result: `kernel -version` shows `dev`. A program that you build yourself has no version number. Make sure that `$(go env GOPATH)/bin` is on your `PATH`.

> **NOTE:** On Windows, use a Git Bash shell for these commands, and add `.exe` to the name of the output file.

## Without kernelctl dev

`kernelctl dev` is a convenience for development. It does what you do by hand in production:

```sh
kernel -socket /run/shop/kernel.sock &
KERNEL_SOCKET=/run/shop/kernel.sock FEATURES_SOCKET=/run/shop/features.sock ./features
```

You can start the two programs in any order. If the kernel restarts, the features process joins it again by itself. See [section 8](/reference/separate-process/).

## Run in Docker

Use this procedure to run the kernel and your features process in two containers. The two containers share a volume. The two sockets are in the volume. Docker Compose starts both containers.

> **CAUTION:** Give the two containers the same user ID. On Linux, the kernel accepts a features process only when it has the same user ID as the kernel. Docker Desktop on macOS and Windows also runs Linux, so the check applies there too.

The kernel has no official container image. You make one image for the kernel and one image for your features. Each image has one static binary and runs as a user that is not root. The kernel image uses the release binary. Do not use `go install` for the kernel image.

1. In the project directory, make the file `Dockerfile.kernel`:

   ```dockerfile
   FROM debian:12-slim AS fetch
   ARG KERNEL_VERSION=v1.9.1
   ARG TARGETARCH
   RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl && rm -rf /var/lib/apt/lists/*
   WORKDIR /dl
   RUN base="https://github.com/gopcorn/kernel/releases/download/kernel%2F${KERNEL_VERSION}" \
    && curl -fsSLO "$base/kernel-linux-${TARGETARCH}" \
    && curl -fsSLO "$base/checksums.txt" \
    && sha256sum -c checksums.txt --ignore-missing \
    && install -m 0755 "kernel-linux-${TARGETARCH}" /kernel \
    && mkdir /run/shop

   FROM gcr.io/distroless/static-debian12
   COPY --from=fetch --chown=10001:10001 /run/shop /run/shop
   COPY --from=fetch /kernel /kernel
   USER 10001:10001
   EXPOSE 8080
   ENTRYPOINT ["/kernel"]
   ```

   The file downloads the release binary and checks its checksum. The build stops if the checksum is wrong.

2. Make the file `Dockerfile.features`. It uses the same user ID and the same socket directory:

   ```dockerfile
   FROM golang:1.27 AS build
   WORKDIR /src
   COPY go.mod go.sum ./
   RUN go mod download
   COPY . .
   RUN CGO_ENABLED=0 go build -trimpath -o /out/features ./cmd/features
   RUN mkdir /run/shop

   FROM gcr.io/distroless/static-debian12
   COPY --from=build --chown=10001:10001 /run/shop /run/shop
   COPY --from=build /out/features /features
   USER 10001:10001
   ENTRYPOINT ["/features"]
   ```

3. Make the file `admin-tokens.json`. The kernel reads its admin tokens from this file:

   ```json
   [
     {"name": "dev", "token": "change-me-please-0123", "scopes": ["*"]}
   ]
   ```

   > **WARNING:** This token is for development only. Everyone knows it. In production, use your own random tokens. See [Admin tokens file](/operate/admin-api/#admin-tokens-file).

4. Make the file `compose.yaml`:

   ```yaml
   services:
     postgres:
       image: postgres:17
       environment:
         POSTGRES_USER: shop
         POSTGRES_PASSWORD: shop
         POSTGRES_DB: shop
       healthcheck:
         test: ["CMD", "pg_isready", "-U", "shop"]
         interval: 2s
         retries: 30

     kernel:
       build:
         context: .
         dockerfile: Dockerfile.kernel
       command: ["-addr", ":8080", "-socket", "/run/shop/kernel.sock", "-wait", "60s"]
       environment:
         KERNEL_ADMIN_TOKENS_FILE: /etc/shop/admin-tokens.json
         DATABASE_URL: postgres://shop:shop@postgres:5432/shop?sslmode=disable
         KERNEL_AUTH_CONFIG: /etc/shop/auth.yaml
       volumes:
         - socket:/run/shop
         - ./auth.yaml:/etc/shop/auth.yaml:ro
         - ./admin-tokens.json:/etc/shop/admin-tokens.json:ro
       ports: ["8080:8080"]
       depends_on:
         postgres: { condition: service_healthy }
       restart: unless-stopped
       read_only: true
       cap_drop: [ALL]
       security_opt: ["no-new-privileges:true"]

     features:
       build:
         context: .
         dockerfile: Dockerfile.features
       environment:
         KERNEL_SOCKET: /run/shop/kernel.sock
         FEATURES_SOCKET: /run/shop/features.sock
       volumes:
         - socket:/run/shop
       depends_on: [kernel]
       restart: unless-stopped
       read_only: true
       cap_drop: [ALL]
       security_opt: ["no-new-privileges:true"]

   volumes:
     socket:
   ```

5. Start the three services:

   ```sh
   docker compose up --build
   ```

6. In a second terminal, check the kernel and call a feature:

   ```sh
   curl localhost:8080/readyz
   curl -XPOST localhost:8080/v1/hello/say -d '{"name":"world"}'
   ```

   Result: `/readyz` answers 200 and the second command returns a JSON message.

How the setup works:

- Only the kernel publishes a port. The features container has no `ports` entry. A caller from outside can reach the features only through the kernel.
- Only the kernel has `DATABASE_URL` and the other secrets. The features container has the two socket paths and nothing else.
- Each image makes `/run/shop` with the user ID 10001. Docker copies the owner of the directory into a new named volume. So both containers can write to the volume.
- You can start the containers in any order. If the kernel restarts, the features process joins it again by itself. See [section 8](/reference/separate-process/).
- Do not use `curl` in a health check for the kernel. The image has no shell. Use `GET /readyz` from outside, or from your orchestrator.

### Change the setup

- **Other storage, cache or broker.** Add `REDIS_URL`, `KAFKA_BROKERS` or another setting to `environment` of the `kernel` service. Use the service name as the host name, for example `redis://redis:6379`. Do not use `localhost`: in a container it is the container itself. The shop example has a `compose.yaml` with Postgres, Redis and Kafka.
- **Files that the sign-in config names.** A file such as `keys_file` is a path next to `auth.yaml`. Mount it in the same directory, for example `./api-keys.yaml:/etc/shop/api-keys.yaml:ro`. If the kernel cannot open the file, it stops at startup.
- **Settings from a file.** Use `env_file: kernel.env` on the `kernel` service. A `kernel.env` that you made for `kernelctl dev` has `localhost` host names. Change them to service names first.
- **Secrets.** Do not put a secret in `compose.yaml`. Use `KERNEL_ADMIN_TOKENS_FILE` and `KERNEL_SOCKET_TOKEN_FILE` with Docker secrets. A secret is a file under `/run/secrets`.
- **A kernel version.** Set the version: `docker compose build --build-arg KERNEL_VERSION=v1.9.1 kernel`. Use a tag from the [releases page](https://github.com/gopcorn/kernel/releases). A kernel update is a new image. Your features image does not change.
- **A log file or an audit file.** The `kernel` service has a read-only file system. Add a volume for the directory of the file, for example `./data:/data`. The user ID 10001 must be able to write to it.
- **Another user ID.** Use any ID that is not 0. Change it in both Dockerfiles. If the two containers must have different IDs, set `KERNEL_SOCKET_UIDS` on the kernel to the ID of the features process.
- **More than one features process.** Add a service for each program. Give each its own `FEATURES_SOCKET` in the same volume. Add `-expect N` to the `command` of the kernel. See [section 8](/reference/separate-process/).

If the features container stops with an error about the user, the two user IDs are different. Make them the same. See [Secure the kernel](/security/).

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
