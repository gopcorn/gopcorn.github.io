---
title: "8. Send events through Kafka"
weight: 8
type: docs
---

In this chapter, `orders` publishes the event `order.placed` after each order. A new feature, `notifier`, reacts to it and writes a message for the user. Kafka carries the events. The outbox in Postgres makes sure that no event is lost.

A call (chapter 7) waits for an answer. An event does not. `orders` does not know who listens, and a slow or broken `notifier` does not stop orders.

## Step 1: Publish the event

Only `features/orders/place.go` changes. Add `"encoding/json"` to its imports. Then replace the end of the handler, after the `InTx` that saves the order, with this code:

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

2. Make the feature in files. The notifier has a subscription and one operation, and both read the inbox of a user. Thus `model.go` has `loadInbox`. Replace the contents of `features/notifier/notifier.go`:

   ```go
   // Package notifier tells users about their orders. It reacts to the event
   // order.placed. It does not call other features, and they do not call it.
   package notifier

   import "github.com/gopcorn/kernel/sdk"

   // Feature is what the kernel loads.
   type Feature struct{}

   func (Feature) Name() string    { return "notifier" }
   func (Feature) Version() string { return "0.1.0" }

   func (Feature) Init(h sdk.Host) error {
   	// Subscribe in Init.
   	h.Bus().Subscribe("order.placed", onOrderPlaced(h))
   	h.Handle(inboxOp(h))
   	return nil
   }
   ```

3. Make `features/notifier/model.go`:

   ```go
   package notifier

   import (
   	"context"
   	"errors"

   	"github.com/gopcorn/kernel/sdk"
   )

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

   // loadInbox returns the inbox of a user. A user without messages has an
   // empty inbox. The event handler and the "inbox" operation both need it.
   func loadInbox(ctx context.Context, tx sdk.Tx, user string) (inbox, error) {
   	in, err := sdk.GetJSON[inbox](ctx, tx, inboxKey(user))
   	if errors.Is(err, sdk.ErrNotFound) {
   		return inbox{Messages: []string{}}, nil
   	}
   	return in, err
   }
   ```

4. Make `features/notifier/subscribe.go`. It holds the event handler:

   ```go
   package notifier

   import (
   	"context"
   	"encoding/json"

   	"github.com/gopcorn/kernel/sdk"
   )

   // onOrderPlaced handles the event order.placed. The kernel can deliver an
   // event more than one time, so the handler remembers each order that it saw.
   func onOrderPlaced(h sdk.Host) sdk.EventHandler {
   	return func(ctx context.Context, e sdk.Event) error {
   		var o order
   		if err := json.Unmarshal(e.Payload, &o); err != nil {
   			h.Log().WarnContext(ctx, "bad order.placed event", "err", err)
   			return nil // a bad event never succeeds, so do not try it again
   		}
   		return h.Store().InTx(ctx, func(tx sdk.Tx) error {
   			if _, err := tx.Get(ctx, "seen:"+o.ID); err == nil {
   				return nil // this order was done before
   			}
   			in, err := loadInbox(ctx, tx, o.User)
   			if err != nil {
   				return err // an error makes the kernel try the event again
   			}
   			in.Messages = append(in.Messages, "We got your order "+o.ID+" for "+o.Product+".")
   			if err := tx.Put(ctx, "seen:"+o.ID, []byte{1}); err != nil {
   				return err
   			}
   			return sdk.PutJSON(ctx, tx, inboxKey(o.User), in)
   		})
   	}
   }
   ```

5. Make `features/notifier/inbox.go`. It holds the operation:

   ```go
   package notifier

   import (
   	"context"

   	"github.com/gopcorn/kernel/sdk"
   )

   func inboxOp(h sdk.Host) sdk.Op {
   	return sdk.Op{
   		Name:     "inbox",
   		Access:   sdk.User,
   		Response: inbox{},
   		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, _ struct{}) (inbox, error) {
   			return loadInbox(ctx, h.Store(), r.Caller.Subject)
   		}),
   	}
   }
   ```

**At least once.** The kernel can deliver the same event two times, for example after a restart. Thus each handler must be idempotent: a second run must change nothing. `notifier` remembers each order ID in a `seen:` key, in the same transaction as the message.

**Errors.** If the handler returns an error, the kernel tries the event again later. Return `nil` for an event that can never succeed, for example an event with bad JSON. Otherwise the kernel tries it again and again.

## Step 3: Tell the kernel to use Kafka

The kernel sends the events. Your features process only publishes and subscribes through the kernel. Add the address of Kafka to `kernel.env`:

```sh
KAFKA_BROKERS=localhost:9092
```

With Postgres (chapter 5) and `KAFKA_BROKERS`, the kernel works like this:

```text
Publish (in the request)  ->  outbox row in Postgres (same transaction as the order)
                          ->  the outbox gives it to Kafka and waits for the confirmation
                          ->  Kafka  ->  the kernel  ->  the handler of notifier in the features process
                                                         (retries, then a dead-letter topic)
```

The kernel uses the consumer group `kernel`. To use another name, set `KERNEL_EVENT_GROUP`, for example `KERNEL_EVENT_GROUP=shop`.

Run the tests:

```sh
go test -race ./...
```

## Step 4: Run it

1. Restart `kernelctl dev`. It reads `KAFKA_BROKERS` from `kernel.env`:

   ```sh
   kernelctl dev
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

   Result: after Kafka starts again, the inbox gets the message for `order-0103`. This can take 30 seconds or more, because Kafka makes the consumer group again. No event was lost.

## All options

### Delivery rules

- **No event is lost with Postgres.** The outbox marks an event as sent only after the broker confirms it. If the broker is down, the events wait in Postgres.
- **At least once.** The outbox can stop after the confirmation and before it marks the row. Then it sends the event again. Make each handler idempotent.
  The helper `sdk.Once(store, key, handler)` does this for you: it checks a mark and runs the handler in one transaction of the store, so the writes of the handler and the mark commit together and a repeated event does nothing. Choose the key yourself, for example a deposit ID from the payload (`sdk.PayloadKey` uses a hash of the topic and payload, only for events where equal payloads are the same event). Test each handler by delivering every event twice.
- **MariaDB has an outbox only when you ask for it.** Set `KERNEL_MARIADB_OUTBOX=on` (MariaDB 10.6 or newer) to keep events safe across a restart. Without it, MariaDB uses the in-memory bus, and in production mode the kernel refuses to start unless you set `KERNEL_EVENTS=at-most-once`.
- **Retries and dead letters.** The kernel tries a failed handler again, up to 5 times. The pause starts at 200 ms and doubles, up to 10 s. After that, the event goes to the topic `<topic>.dlq`, for example `order.placed.dlq`, and the kernel continues. Other handlers of the same event are not affected. In an embedded kernel, `broker.Options` sets `MaxAttempts`, `Backoff` and `MaxBackoff`.
- **Replay.** Repair the cause, then move the dead letters back. In an embedded kernel, use `broker.Replay(ctx, b, "order.placed", "shop", 5*time.Second)`. It returns how many events it moved.
- **A switched-off feature** does not run its handlers. Its events go to the dead-letter topic after the retries. Switch the feature on, then replay them.
- **Consumer groups.** Kernels with the same group (`KERNEL_EVENT_GROUP`) share the work: one of them handles each event. A kernel with another group gets its own copy of each event.

### Other brokers

Each broker adapter passes the same contract tests. Your feature code does not change: it still calls `Publish` and `Subscribe`.

| Broker | Open it | Notes |
| --- | --- | --- |
| Kafka or Redpanda | `KAFKA_BROKERS=host1:9092,host2:9092` | A replicated log. Best for high volume and replay. One topic for each event topic. |
| RabbitMQ | `RABBITMQ_URL=amqp://user:pass@host:5672/` | Persistent queues with publisher confirms. Best for work queues and routing. One durable topic exchange, `kernel.events`. |
| NATS JetStream | `NATS_URL=nats://host:4222` | Small. One binary to operate. The server must run with `-js`. |
| Redis or Valkey Streams | `STREAMS_URL=redis://host:6379` | Durable only as far as the AOF of the server. |

To use another broker, set its variable on the kernel in place of `KAFKA_BROKERS`: `RABBITMQ_URL`, `NATS_URL` or `STREAMS_URL`. Set only one broker.

### No broker

- **Postgres without a broker.** `outbox.Run` delivers the events to the handlers in the same process. Events are durable, but only one process gets them.
- **No Postgres.** With MariaDB, SQLite, MongoDB or memory, there is no outbox. If you set a broker, the kernel sends events to it directly. If the process stops between a commit and its publish, the event is lost. The kernel logs a warning. Without a broker, the bus is in memory, in the kernel.
