---
title: "12. Run features in a separate process"
weight: 12
type: docs
---

Until now, the features and the kernel were one program, `cmd/server`. In this chapter, you run them as two programs:

- The **ready-made kernel** (`cmd/kernel` from the kernel repository). You do not write it. You set it with environment variables.
- A **features process** that you write. It has your features and nothing else.

```
            HTTP :8080
                |
   +------------------------+
   |   kernel (ready-made)  |---- Postgres, Redis, Kafka
   +------------------------+
                | Unix socket (gRPC)
   +------------------------+
   |   features process     |
   |  catalog wallet orders |
   |  notifier payments     |
   +------------------------+
```

Why do this:

- The features process has no database password and no broker address. It asks the kernel to store, cache and publish. A bug in a feature cannot get to the credentials.
- You can deploy new features without a new kernel, and the opposite.

The data stays where it was: the kernel uses the same schemas in Postgres.

## Step 1: Get the kernel binary

- **On Linux**, download `kernel-linux-amd64` or `kernel-linux-arm64` and `checksums.txt` from the newest `kernel/v...` release on the [releases page](https://github.com/gopcorn/kernel/releases). Check the file with `sha256sum -c checksums.txt --ignore-missing`.

- **On other systems**, build it from the source of a release. Outside the project directory, do these steps:

  ```sh
  git clone --depth 1 --branch kernel/v0.1.3 https://github.com/gopcorn/kernel.git kernel-src
  cd kernel-src
  make init
  for m in sdk kernel proto adapters conformance client; do
    go work edit -replace github.com/gopcorn/kernel/$m@v0.0.0=./$m
  done
  go build -ldflags "-X main.version=v0.1.3" -o kernel ./cmd/kernel
  ./kernel -version
  ```

  Put the `kernel` file in a directory on your `PATH`, or use its full path in Step 4.

## Step 2: Write the features process

1. Get the `client` module:

   ```sh
   go get github.com/gopcorn/kernel/client@latest
   ```

2. Make the file `cmd/features/main.go`:

   ```go
   // Command features runs the features of the shop in their own process.
   // The kernel runs in another process. They talk over a Unix socket.
   package main

   import (
   	"context"
   	"log"
   	"os"
   	"os/signal"
   	"syscall"

   	"github.com/gopcorn/kernel/client"

   	"github.com/acme/shop/features/catalog"
   	"github.com/acme/shop/features/notifier"
   	"github.com/acme/shop/features/orders"
   	"github.com/acme/shop/features/payments"
   	"github.com/acme/shop/features/wallet"
   )

   func main() {
   	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
   	defer stop()
   	err := client.Run(ctx, client.Config{
   		KernelSocket: os.Getenv("KERNEL_SOCKET"),   // the socket of the kernel
   		OwnSocket:    os.Getenv("FEATURES_SOCKET"), // where the kernel calls the features
   	}, catalog.Feature{}, wallet.Feature{}, orders.Feature{}, notifier.Feature{}, payments.Feature{})
   	if err != nil {
   		log.Fatal(err)
   	}
   }
   ```

3. Update the module file and build it:

   ```sh
   go mod tidy
   go build -o features ./cmd/features
   ```

The feature code does not change. Each feature uses only the `sdk`, so it works in the kernel process and in a features process.

## Step 3: Make a directory for the sockets

The kernel and the features process talk over two Unix sockets. The kernel makes them with mode 0600 and checks the user of the other process.

```sh
mkdir -p /tmp/shop
```

> **NOTE:** A socket path can have approximately 100 characters at most. Use a short directory.

## Step 4: Start the kernel

The ready-made kernel reads all settings from the environment. These variables give it the same setup as `cmd/server` in chapter 11:

```sh
export KERNEL_ADMIN_TOKEN=change-me-please-0123
export KERNEL_ADMIN_TOKENS_FILE=$PWD/admin-tokens.json
export KERNEL_AUTH_CONFIG=$PWD/auth.yaml
export KERNEL_POLICY_FILE=$PWD/policy.yaml
export DATABASE_URL='postgres://shop:shop@localhost:5432/shop?sslmode=disable'
export REDIS_URL=redis://localhost:6379
export KAFKA_BROKERS=localhost:9092
export KERNEL_EVENT_GROUP=shop
export KERNEL_RATE_LIMIT=20:40
export KERNEL_RATE_LIMIT_OPS='orders.place=1:5'
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_SERVICE_NAME=shop
export PAYMENTS_WEBHOOK_SECRET=...   # the same secret as in chapter 9

kernel -addr :8080 -socket /tmp/shop/kernel.sock -expect 5 -wait 30s
```

`-expect 5` is the number of features that must connect. The kernel waits up to `-wait` for them. Then it starts. The secret of the payment guard is in the environment of the kernel, because built-in guards run in the kernel.

## Step 5: Start the features process

In a second terminal, in the project directory:

```sh
KERNEL_SOCKET=/tmp/shop/kernel.sock FEATURES_SOCKET=/tmp/shop/features.sock ./features
```

Result: the kernel logs `feature joined the kernel` for each feature. Then `GET /readyz` answers 200.

The features process does not need `DATABASE_URL`, `REDIS_URL`, `KAFKA_BROKERS` or `PAYMENTS_WEBHOOK_SECRET`.

## Step 6: Use it

The shop works as before. Use the keys and the secret from the earlier chapters:

```sh
curl -XPOST localhost:8080/v1/catalog/list
# 200 {"products":[{"id":"book","name":"A book","price":1200}]}

curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: sep-0002" -d '{"product":"book"}'
# 200 {"id":"sep-0002","user":"alice","product":"book","price":1200}

curl -XPOST localhost:8080/v1/notifier/inbox -H "X-Api-Key: $ALICE_KEY"
# after some seconds, the inbox has the message for sep-0002

curl -XPOST localhost:8080/v1/wallet/debit -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: x" -d '{}'
# 404 {"error":{"code":"unknown_op","message":"debit"}}
```

> **CAUTION:** If the kernel restarts, restart the features process after it.

## All options

### What changes in a separate process

- The features process sends the version of each feature to the kernel, so `kernelctl features` and the dashboard show it. This needs `client` v0.1.4 or later and a kernel binary newer than the one in the `kernel/v0.1.3` release. With older versions, the version column shows `-`.
- `Store`, key spaces, `Bus` and `Schema` go through the kernel. The kernel uses the scope of the feature: its own schema and its own key prefix.
- `InTx` is one transaction on the kernel for the time of the call. Each `Get`, `Put` or `Delete` outside `InTx` is a separate transaction.
- **SQL is not available**, because rows cannot go across the socket. A feature with its own SQL tables (chapter 5) must run in the kernel process. Load it with `k.Use` in your own `main`.
- **Typed calls are not available.** `sdk.Provide` and `sdk.Require` work only in one process. Use `CallJSON`, as the shop does.
- `Subscribe` handlers run in the features process. The kernel sends the events over the socket.
- Declare key spaces, the schema and subscriptions in `Init`. The features process sends them to the kernel when it connects.
- Sign-in, scopes, built-in guards and the policy run in the kernel. `Custom` guards run in the features process.
- If an operation uses `Requires`, `Headers` or `Guards` and the kernel does not support them, the features process does not start. Then upgrade the kernel.

### All settings of the ready-made kernel

| Flag or variable | Meaning |
| --- | --- |
| `-addr` | The listen address. The default is `:8080`. |
| `-socket` | The Unix socket for a features process. |
| `-expect`, `-wait` | How many features must connect, and how long to wait. |
| `-version` | Shows the version, then stops. |
| `KERNEL_ADMIN_TOKEN` | The admin token with all scopes. |
| `KERNEL_ADMIN_TOKENS_FILE` | A JSON file of admin tokens with scopes (chapter 10). |
| `KERNEL_AUDIT_LOG` | Writes the audit events to this file, as JSON lines. |
| `KERNEL_AUTH_CONFIG` | The sign-in config (chapter 4). |
| `KERNEL_JWT_SECRET`, `KERNEL_JWT_ISSUER`, `KERNEL_USER_TOKEN` | Older sign-in settings. Do not use them with `KERNEL_AUTH_CONFIG`. |
| `KERNEL_POLICY_FILE` | The policy file (chapter 10). |
| `KERNEL_FLAGS_FILE` | Keeps the switches in this JSON file, in place of the database. For one kernel process only. |
| `DATABASE_URL` | Postgres storage, the outbox and the switches. |
| `MARIADB_DSN` | MariaDB or MySQL storage, for example `user:pass@tcp(127.0.0.1:3306)/`. |
| `SQLITE_DIR` | SQLite storage: one file for each feature in this directory. |
| `MONGODB_URI` | MongoDB storage, for example `mongodb://host:27017/?replicaSet=rs0`. |
| `REDIS_URL` or `VALKEY_URL` | The cache. |
| `KAFKA_BROKERS` | Events through Kafka: `host1:9092,host2:9092`. |
| `RABBITMQ_URL` | Events through RabbitMQ, for example `amqp://user:pass@host:5672/`. |
| `NATS_URL` | Events through NATS JetStream, for example `nats://host:4222`. |
| `STREAMS_URL` | Events through Redis or Valkey Streams. |
| `KERNEL_EVENT_GROUP` | The consumer group. The default is `kernel`. |
| `KERNEL_RATE_LIMIT` | A limit for each operation and caller: `50:100` is 50 each second with bursts of 100. |
| `KERNEL_RATE_LIMIT_OPS` | Limits for named operations: `orders.place=1:5;wallet.credit=2:4`. |
| `KERNEL_CIRCUIT_BREAKER` | On by default. `off` turns the breakers off. |
| `KERNEL_BREAKER_COOLDOWN` | How long a circuit stays open. The default is `30s`. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Sends traces to this OTLP/HTTP collector, for example `http://localhost:4318`. |
| `OTEL_SERVICE_NAME` | The service name in the traces. The default is `kernel`. |
| `KERNEL_DRAIN_DELAY` | At shutdown, `/readyz` answers 503 for this time before the server closes. The default is `5s`. |

Set only one storage and only one broker. The kernel refuses to start with two.

### The ready-made kernel with features inside

You can also use the ready-made kernel without a socket. Then it has no features of its own. To have features in the kernel process and the settings from the environment, copy `cmd/kernel` into your project and add `k.Use` for your features.
