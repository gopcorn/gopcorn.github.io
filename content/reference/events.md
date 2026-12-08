---
title: "8. Send events through Kafka"
weight: 8
type: docs
---

In this chapter, `orders` publishes the event `order.placed` after each order. A new feature, `notifier`, reacts to it and writes a message for the user. Kafka carries the events. The outbox in Postgres makes sure that no event is lost.

A call (chapter 7) waits for an answer. An event does not. `orders` does not know who listens, and a slow or broken `notifier` does not stop orders.

## Step 1: Publish the event

In `features/orders/orders.go`, add `"encoding/json"` to the imports. Then replace the end of the `place` handler, after the `InTx` that saves the order, with this code:

```go
			if err != nil {
				return Order{}, err
			}
			// 4. Tell other features. orders does not know who listens.
			body, err := json.Marshal(o)
			if err != nil {
				return Order{}, err
			}
			return o, h.Bus().Publish(ctx, sdk.Event{Topic: "order.placed", Payload: body})
```

## Step 2: Write the notifier

1. Make the feature:

   ```sh
   kernelctl new feature notifier
   rm features/notifier/notifier_test.go
   ```

2. Replace the contents of `features/notifier/notifier.go` with this code:

   ```go
   // Package notifier tells users about their orders. It reacts to the event
   // order.placed. It does not call other features, and they do not call it.
   package notifier

   import (
   	"context"
   	"encoding/json"
   	"errors"

   	"github.com/gopcorn/kernel/sdk"
   )

   // Feature is what the kernel loads.
   type Feature struct{}

   func (Feature) Name() string    { return "notifier" }
   func (Feature) Version() string { return "0.1.0" }

   // order has the fields of the event that notifier uses.
   type order struct {
   	ID      string `json:"id"`
   	User    string `json:"user"`
   	Product string `json:"product"`
   }

   type inbox struct {
   	Messages []string `json:"messages"`
   }

   func inboxKey(user string) string { return "inbox:" + user }

   func (Feature) Init(h sdk.Host) error {
   	// Subscribe in Init. The kernel can deliver an event more than one time,
   	// so the handler remembers each order that it saw.
   	h.Bus().Subscribe("order.placed", func(ctx context.Context, e sdk.Event) error {
   		var o order
   		if err := json.Unmarshal(e.Payload, &o); err != nil {
   			h.Log().WarnContext(ctx, "bad order.placed event", "err", err)
   			return nil // a bad event never succeeds, so do not try it again
   		}
   		return h.Store().InTx(ctx, func(tx sdk.Tx) error {
   			if _, err := tx.Get(ctx, "seen:"+o.ID); err == nil {
   				return nil // this order was done before
   			}
   			in, err := sdk.GetJSON[inbox](ctx, tx, inboxKey(o.User))
   			if err != nil && !errors.Is(err, sdk.ErrNotFound) {
   				return err // an error makes the kernel try the event again
   			}
   			in.Messages = append(in.Messages, "We got your order "+o.ID+" for "+o.Product+".")
   			if err := tx.Put(ctx, "seen:"+o.ID, []byte{1}); err != nil {
   				return err
   			}
   			return sdk.PutJSON(ctx, tx, inboxKey(o.User), in)
   		})
   	})

   	h.Handle(sdk.Op{
   		Name:     "inbox",
   		Access:   sdk.User,
   		Response: inbox{},
   		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, _ struct{}) (inbox, error) {
   			in, err := sdk.GetJSON[inbox](ctx, h.Store(), inboxKey(r.Caller.Subject))
   			if errors.Is(err, sdk.ErrNotFound) {
   				return inbox{Messages: []string{}}, nil
   			}
   			return in, err
   		}),
   	})
   	return nil
   }
   ```

**At least once.** The kernel can deliver the same event two times, for example after a restart. Thus each handler must be idempotent: a second run must change nothing. `notifier` remembers each order ID in a `seen:` key, in the same transaction as the message.

**Errors.** If the handler returns an error, the kernel tries the event again later. Return `nil` for an event that can never succeed, for example an event with bad JSON. Otherwise the kernel tries it again and again.

## Step 3: Send the events through Kafka

1. In `cmd/server/main.go`, add the imports:

   ```go
   "log/slog"
   "strings"

   "github.com/gopcorn/kernel/adapters/broker"
   "github.com/gopcorn/kernel/adapters/kafka"
   ```

2. Change the Postgres block. It now makes the outbox, and it declares `ctx` and `outbox` before the block, because the Kafka block uses them:

   ```go
   // Postgres keeps the data of each feature in its own schema, and the
   // on/off switches in the table kernel.flags.
   ctx := context.Background()
   var outbox *postgres.Outbox
   if url := os.Getenv("DATABASE_URL"); url != "" {
   	pool, err := postgres.Open(ctx, url, 10)
   	must(err)
   	defer pool.Close()
   	store := postgres.New(pool)
   	flags := postgres.NewFlags(store)
   	must(flags.Setup(ctx))
   	// The outbox keeps each event in Postgres, in the same transaction
   	// as the data of the request, until it is delivered.
   	must(store.SetupOutbox(ctx))
   	outbox = postgres.NewOutbox(store, slog.Default())
   	opts = append(opts,
   		kernel.WithStorage(store),
   		kernel.WithBus(outbox),
   		kernel.WithFlagStore(flags),
   		kernel.WithReadinessCheck("postgres", func(ctx context.Context) error { return pool.Ping(ctx) }),
   	)
   }
   ```

3. Add this code after the Redis block, immediately before the line `k := kernel.New(opts...)`:

   ```go
   // Kafka carries the events. The outbox gives each event to Kafka, and
   // keeps it until Kafka confirms it.
   if outbox != nil {
   	if brokers := os.Getenv("KAFKA_BROKERS"); brokers != "" {
   		b, err := kafka.Open(ctx, strings.Split(brokers, ","), slog.Default())
   		must(err)
   		defer b.Close()
   		bus := broker.NewBus(ctx, outbox, b, broker.Options{Group: "shop", Log: slog.Default()})
   		outbox.SetSink(bus.Relay)
   		opts = append(opts, kernel.WithBus(bus))
   	}
   	go outbox.Run(ctx, time.Second)
   }
   ```

   How an event goes:

   ```text
   Publish (in the request)  ->  outbox row in Postgres (same transaction as the order)
                             ->  the outbox gives it to Kafka and waits for the confirmation
                             ->  Kafka  ->  the handler of notifier (retries, then a dead-letter topic)
   ```

4. Update the module file and run the tests:

   ```sh
   go mod tidy
   go test -race ./...
   ```

## Step 4: Run it

1. Start the server with `KAFKA_BROKERS` too:

   ```sh
   export KAFKA_BROKERS=localhost:9092
   go run ./cmd/server
   ```

2. Order, then read the inbox. The first event can take some seconds, because Kafka makes the topic and the consumer group:

   ```sh
   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: order-0101" -d '{"product":"book"}'
   # 200 {"id":"order-0101","user":"alice","product":"book","price":1200}

   curl -XPOST localhost:8080/v1/notifier/inbox -H "X-Api-Key: $ALICE_KEY"
   # 200 {"messages":["We got your order order-0101 for book."]}
   ```

3. Stop Kafka, order, and start Kafka again:

   ```sh
   docker compose stop kafka
   curl -XPOST localhost:8080/v1/orders/place -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: order-0103" -d '{"product":"book"}'
   # 200: the order does not wait for Kafka
   docker compose exec postgres psql -U shop -c "select id, topic, sent_at from kernel.outbox order by id desc limit 1"
   # sent_at is empty: the event waits in the outbox
   docker compose start kafka
   ```

   Result: some seconds after Kafka starts, the inbox has the message for `order-0103`. No event was lost.

## All options

### Delivery rules

- **No event is lost with Postgres.** The outbox marks an event as sent only after the broker confirms it. If the broker is down, the events wait in Postgres.
- **At least once.** The outbox can stop after the confirmation and before it marks the row. Then it sends the event again. Make each handler idempotent.
- **Retries and dead letters.** The kernel tries a failed handler again, up to 5 times. The pause starts at 200 ms and doubles, up to 10 s. After that, the event goes to the topic `<topic>.dlq`, for example `order.placed.dlq`, and the kernel continues. Other handlers of the same event are not affected. `broker.Options` sets `MaxAttempts`, `Backoff` and `MaxBackoff`.
- **Replay.** Repair the cause, then move the dead letters back with `broker.Replay(ctx, b, "order.placed", "shop", 5*time.Second)`. It returns how many events it moved.
- **A switched-off feature** does not run its handlers. Its events go to the dead-letter topic after the retries. Switch the feature on, then replay them.
- **Consumer groups.** Kernels with the same `Group` share the work: one of them handles each event. A kernel with another group gets its own copy of each event.

### Other brokers

Each broker adapter passes the same contract tests. Your feature code does not change: it still calls `Publish` and `Subscribe`.

| Broker | Open it | Notes |
| --- | --- | --- |
| Kafka or Redpanda | `kafka.Open(ctx, brokers, log)` | A replicated log. Best for high volume and replay. One topic for each event topic. Use `adapters` v0.1.2 or later. |
| RabbitMQ | `rabbitmq.Open(url, log)` | Persistent queues with publisher confirms. Best for work queues and routing. One durable topic exchange, `kernel.events`. |
| NATS JetStream | `nats.Open(ctx, url, log)` | Small. One binary to operate. The server must run with `-js`. |
| Redis or Valkey Streams | `streams.New(rdb, log)` with `rdb` from `redis.Open(url)` | Durable only as far as the AOF of the server. |

Give the broker to `broker.NewBus` as in Step 3.

### No broker

- **Postgres without a broker.** `outbox.Run` delivers the events to the handlers in the same process. Events are durable, but only one process gets them.
- **No Postgres.** With MariaDB, SQLite, MongoDB or memory, there is no outbox. Use `broker.NewBus(ctx, nil, b, opts)` to send events to a broker directly. If the process stops between a commit and its publish, the event is lost. The kernel logs a warning. Without a broker, the bus is in memory.
