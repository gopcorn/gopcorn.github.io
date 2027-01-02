---
title: "12. Run the two programs yourself"
weight: 12
type: docs
---

Until now, `kernelctl dev` started the kernel and your features process. In production, you start them yourself. This chapter shows the steps, the order, and every setting of the kernel.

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

Why this layout is the default:

- The features process has no database password and no broker address. It asks the kernel to store, cache and publish. A bug in a feature cannot get to the credentials.
- You can deploy new features without a new kernel, and the opposite.
- A kernel update is a new binary. Your code does not change.

## Step 1: Get the kernel binary

- **On Linux**, download `kernel-linux-amd64` or `kernel-linux-arm64` and `checksums.txt` from the newest `kernel/v...` release on the [releases page](https://github.com/gopcorn/kernel/releases). Check the file with `sha256sum -c checksums.txt --ignore-missing`. This binary shows its version with `kernel -version`.

- **On other systems**, build the program from a checkout. The commands are in [Install the kernel program](/getting-started/#install-the-kernel-program). Put the `kernel` file in a directory on your `PATH`, or use its full path in Step 4. A kernel that you build this way shows `dev` as its version.

## Step 2: Build the features process

```sh
go build -o features ./cmd/features
```

The result is one file. It has your features and the `client` module. It does not have the kernel.

## Step 3: Make a directory for the sockets

The kernel and the features process talk over two Unix sockets. The kernel makes them with mode 0600 and checks the user of the other process.

```sh
mkdir -p /tmp/shop
```

> **NOTE:** A socket path can have at most about 100 characters. Use a short directory. In production, use a directory that only the user of the programs can write to, for example `/run/shop`.

## Step 4: Start the kernel

The kernel reads all settings from the environment. These variables give it the same setup as the earlier chapters:

```sh
export KERNEL_ADMIN_TOKENS_FILE=$PWD/admin-tokens.json
export KERNEL_AUTH_CONFIG=$PWD/auth.yaml
export KERNEL_POLICY_FILE=$PWD/policy.yaml
export DATABASE_URL='postgres://shop:shop@localhost:5432/shop?sslmode=disable'
export REDIS_URL=redis://localhost:6379
export KAFKA_BROKERS=localhost:9092
export KERNEL_RATE_LIMIT=20:40
export KERNEL_RATE_LIMIT_OPS='orders.place=1:5'
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_SERVICE_NAME=shop
export PAYMENTS_WEBHOOK_SECRET=...   # the same secret as in chapter 9

kernel -addr :8080 -socket /tmp/shop/kernel.sock -wait 30s
```

The kernel waits for all features of your features process. It needs no count. Then it starts. The secret of the payment guard is in the environment of the kernel, because built-in guards run in the kernel.

## Step 5: Start the features process

In a second terminal, in the project directory:

```sh
KERNEL_SOCKET=/tmp/shop/kernel.sock FEATURES_SOCKET=/tmp/shop/features.sock ./features
```

Result: the log shows `feature joined the kernel` for each feature. Then `GET /readyz` answers 200.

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

> **CAUTION:** If the kernel restarts, restart the features process after it. The kernel accepts the features only before it starts.

## All options

### What changes in a separate process

> **WARNING:** In a features process, do not read a `uuid` or `jsonb` column without a cast. Your code gets wrong data, and there is no error. Cast the column to text in the query: `id::text`, `meta::text`. See [sqlc and an ORM](/guides/sqlc-and-orm/#read-this-first-uuid-and-jsonb).

- `Store`, key spaces, `Bus` and `Schema` go through the kernel. The kernel uses the scope of the feature: its own schema and its own key prefix.
- `InTx` is one transaction on the kernel for the time of the call. Each `Get`, `Put` or `Delete` outside `InTx` is a separate transaction.
- **SQL works.** Use `sdk.InSQL`, as in chapter 5. The statements run on the kernel, on the connection of the transaction. A `Query` returns 10,000 rows or fewer.
- **Typed calls** (`sdk.Provide`, `sdk.Require`) work between features in the same features process. To call a feature in another process, use `CallJSON`.
- `Subscribe` handlers run in the features process. The kernel sends the events over the socket.
- Declare key spaces, the schema and subscriptions in `Init`. The features process sends them to the kernel when it connects.
- Sign-in, scopes, built-in guards and the policy run in the kernel. `Custom` guards run in the features process.
- If an operation uses `Requires`, `Headers` or `Guards` and the kernel does not support them, the features process does not start. Then upgrade the kernel.
- A call from one feature to another never carries the headers of the HTTP request.
- A trace continues across the socket.

### More than one features process

You can split the features into more than one program, for example to deploy `payments` alone. Each program has its own `OwnSocket`. Tell the kernel how many features to wait for in total:

```sh
kernel -socket /tmp/shop/kernel.sock -expect 5
```

Features in different programs call each other with `CallJSON` or `h.Call`.

### All settings of the ready-made kernel

| Flag or variable | Meaning |
| --- | --- |
| `-addr`, `KERNEL_ADDR` | The listen address. The default is `:8080`. |
| `-socket`, `KERNEL_SOCKET` | The Unix socket for a features process. |
| `-expect`, `-wait` | How many features must connect, and how long to wait. The default for `-expect` is 0: the kernel waits for all features of the first features process. Use `-expect N` with more than one features process. |
| `-version` | Shows the version, then stops. |
| `KERNEL_ENV` | The mode of the kernel. Empty or `development` is the default. `production` refuses to start with a weak setup (chapter 11). The mode also selects the source of `GET /admin/logs`: a buffer in memory in development, the log file in production (kernel 1.8.0 and later). The kernel refuses any other value. |
| `KERNEL_LOG_BUFFER` | The number of log lines that the kernel keeps in memory for `GET /admin/logs`. The default is 2000. `0` turns the buffer off. Production ignores it (kernel 1.8.0 and later). |
| `KERNEL_LOG_OUTPUT`, `KERNEL_LOG_FILE` | Where the log goes: `stderr` (the default), `stdout`, `file` or `both`, and the path of the file. In production, `GET /admin/logs` needs `file` or `both`. See [Operate: Logs](/operate/logging/). |
| `KERNEL_ADMIN_TOKENS_FILE` | A JSON file of admin tokens with scopes and an expiry. See [Admin tokens file](/operate/admin-api/#admin-tokens-file). |
| `KERNEL_AUDIT_LOG` | Writes the audit events to this file, as JSON lines. |
| `KERNEL_AUTH_CONFIG` | The sign-in config (chapter 4). |
| `KERNEL_JWT_SECRET`, `KERNEL_JWT_ISSUER`, `KERNEL_USER_TOKEN` | Older sign-in settings. Do not use them with `KERNEL_AUTH_CONFIG`. |
| `KERNEL_POLICY_FILE` | The policy file (chapter 10). |
| `KERNEL_FLAGS_FILE` | Keeps the switches in this JSON file, in place of the database. For one kernel process only. |
| `DATABASE_URL` | Postgres storage, the outbox and the switches. |
| `KERNEL_DB_MAX_CONNS` | The largest number of Postgres connections that the kernel opens. The default is 10. If `KERNEL_MAX_IN_FLIGHT` is higher, requests can wait for each other until they time out. Keep the number below `max_connections` of Postgres. It needs `kernel` v1.9.3 or later. |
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
| `KERNEL_TIMEOUT` | The longest time a handler can run. The default is `10s`. |
| `KERNEL_MAX_IN_FLIGHT` | Above this number of requests at the same time, the kernel answers 503. The default is no limit. |
| `KERNEL_MAX_BODY` | The largest request body in bytes. The default is 1 MiB. |
| `KERNEL_CIRCUIT_BREAKER` | On by default. `off` turns the breakers off. |
| `KERNEL_BREAKER_COOLDOWN` | How long a circuit stays open. The default is `30s`. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Sends traces to this OTLP/HTTP collector, for example `http://localhost:4318`. |
| `OTEL_SERVICE_NAME` | The service name in the traces. The default is `kernel`. |
| `OTEL_EXPORTER_OTLP_HEADERS` | Headers for the collector, for example credentials. Read the warnings in [Tracing](/reference/production/#tracing) first. |
| `OTEL_EXPORTER_OTLP_INSECURE` | `true` allows a plain connection. Do not use it with an `https://` address. |
| `KERNEL_DRAIN_DELAY` | At shutdown, `/readyz` answers 503 for this time before the server closes. The default is `5s`. |

Set only one storage and only one broker. The kernel refuses to start with two.

### Run it as a service

Start the kernel first, then the features process. If the kernel restarts, restart the features process. With systemd, a unit for the features process can say `After=kernel.service` and `BindsTo=kernel.service`. Then it restarts with the kernel. Give the kernel `ExecStop` time for the drain: it waits `KERNEL_DRAIN_DELAY` (5 seconds by default), then finishes the running requests.

### The kernel in your program

If you need code in the kernel that the settings cannot give, put the kernel in your own program. See chapter 15.
