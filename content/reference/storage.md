---
title: "Storage, cache and events"
weight: 6
type: docs
---

<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->

## Store (key/value, for each feature)

```go
err := h.Store().InTx(ctx, func(tx sdk.Tx) error {
	cur, err := sdk.GetJSON[Balance](ctx, tx, "balance:alice")
	if err != nil && !errors.Is(err, sdk.ErrNotFound) {
		return err
	}
	cur.Amount += 100
	return sdk.PutJSON(ctx, tx, "balance:alice", cur)
})
```

`InTx` commits all writes or no writes. `Get` returns `sdk.ErrNotFound` for a missing key.

## Postgres: schema, migrations, transactions

When the kernel has Postgres storage, each feature gets its **own schema and database role**. A feature gives its SQL migrations to the kernel in `Init`:

```go
//go:embed migrations/*.sql
var migrations embed.FS

func (f Feature) Init(h sdk.Host) error {
	sub, _ := fs.Sub(migrations, "migrations")
	h.Schema(sdk.Schema{Migrations: sub})
	// ...
}
```

- Name the files `NNNN_name.sql`, for example `0001_create_wallets.sql`.
- The kernel applies each file one time, in name order, and only forward. It uses an advisory lock. A checksum finds files that changed after they were applied.
- The kernel uses **one transaction for each request**. It opens the transaction before the handler. It commits the transaction if the handler succeeds.
- To use Postgres in your own `main`, add this code. The `main.go` of `cmd/kernel` shows the full version.

```go
pool, _ := postgres.Open(ctx, os.Getenv("DATABASE_URL"), 10)
store := postgres.New(pool)
_ = store.SetupOutbox(ctx)
outbox := postgres.NewOutbox(store, slog.Default())
go outbox.Run(ctx, time.Second)
k := kernel.New(kernel.WithStorage(store), kernel.WithBus(outbox))
```

## Cache key spaces

A feature declares each cache key space that it uses, with a TTL:

```go
h.Keys(sdk.KeySpace{Name: "session", TTL: 15 * time.Minute})
sessions := h.Key("session")

_ = sessions.Set(ctx, "u1", []byte("..."))
v, ok, err := sessions.Get(ctx, "u1")
```

- A space needs a positive `TTL` or `Persistent: true`. It cannot have both, and it cannot have neither.
- `h.Key` panics for a space that is not declared. The kernel changes the panic into a startup error.
- For Redis, use `redis.New(rdb)` from `adapters/redis` and give it to `kernel.WithCache`.

## Events (bus)

```go
// publish
_ = h.Bus().Publish(ctx, sdk.Event{Topic: "deposit.confirmed", Payload: body})

// subscribe, in Init
h.Bus().Subscribe("deposit.confirmed", func(ctx context.Context, e sdk.Event) error {
	return credit(ctx, e.Payload)
})
```

- With Postgres, events go through an **outbox**. The kernel writes the outbox row in the same transaction as your data.
- Delivery is **at least once**. A handler can run more than one time for the same event. Thus make each handler idempotent. For example, store the event ID and ignore repeats.
- The events of a switched-off feature wait in the outbox. The kernel does not drop them. See `DESIGN.md`.

## Message brokers (RabbitMQ, Kafka)

Set `RABBITMQ_URL` or `KAFKA_BROKERS`. Then the kernel sends events through the broker. Your feature code does not change: it still calls `h.Bus().Publish` and `Subscribe`.

```text
Publish (in a request)  ->  outbox row (same transaction as your data)
                        ->  relay publishes to the broker and waits for its confirmation
                        ->  broker  ->  handlers (retry, then dead letter)
```

- **No event is lost.** The relay marks an outbox row as sent only after the broker confirms it. If the broker is down, the events wait in the outbox. They go out when the broker is available again. Tests stop real RabbitMQ and Redpanda containers during a publish to prove this.
- **At least once.** A relay can stop after the confirmation and before it marks the row. Then it publishes the row again. Make handlers idempotent.
- **Retries and dead letters.** The kernel tries a failed handler again, up to 5 times. The pause starts at 200 ms and doubles, up to 10 s. After that, the event goes to `<topic>.dlq` and the kernel continues. Other handlers of the same event are not affected. Repair the cause, then use `broker.Replay` to move the dead letters back.
- **A switched-off feature** does not run its handlers. Its events go to the dead-letter topic after the retries. Switch the feature on again, then replay them.
- **Without Postgres** (MariaDB or no database), events go to the broker directly, with no outbox. If the process stops between a commit and its publish, the event is lost. The kernel logs a warning.
- RabbitMQ uses one durable topic exchange (`kernel.events`) and one durable queue for each group and topic. Kafka uses one topic for each event topic, with one partition by default. It commits an offset only after the handler succeeds. When it makes a new topic, it waits until the topic has a leader before the first publish. Use `adapters` v0.1.2 or later: older versions can fail the first publish to a new topic on a slow broker.

## Select storage and brokers

Each adapter below passes the same contract tests (`conformance/adaptertest`) on a real server. Thus features work the same on all of them. Select the adapter that you already operate.

| Storage | Use it for | Notes |
| --- | --- | --- |
| Postgres (`DATABASE_URL`) | Production (default) | A schema and a role for each feature, request transactions, a durable outbox. |
| MariaDB/MySQL (`MARIADB_DSN`) | When you already use it | A database for each feature. No role isolation. DDL is not transactional. No outbox. |
| SQLite (`SQLITE_DIR`) | Tests, laptops, edge | One file for each feature. Pure Go, no cgo. Only one process can own the files. No outbox. |
| MongoDB (`MONGODB_URI`) | When you already use it | Key-value only. There is no SQL, so the kernel refuses migrations. `InTx` needs a replica set. No outbox. |

| Broker | Delivery | Notes |
| --- | --- | --- |
| Kafka / Redpanda (`KAFKA_BROKERS`) | Replicated log, acks=all | Best for high volume and replay. |
| RabbitMQ (`RABBITMQ_URL`) | Persistent queues, publisher confirms | Best for work queues and routing. |
| NATS JetStream (`NATS_URL`) | Persistent stream, explicit acks | Small. One binary to operate. |
| Redis/Valkey Streams (`STREAMS_URL`) | Consumer groups. Durable only as far as the AOF of the server. | Use it when you already operate Redis or Valkey and accept its durability. |

Not available: S3-compatible object storage. It needs a new `Blobs` port in `sdk`. That is a change to the `Host` interface, which all implementations must follow. Thus it is a separate project, not one more adapter.
