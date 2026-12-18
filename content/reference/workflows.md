---
title: "18. Long processes with workflows"
weight: 18
type: docs
---

Some work takes hours or days: wait for a payment, then ship; wait for a confirmation, or cancel. A **workflow** is code for this kind of work. It keeps its state when a program restarts. The kernel runs workflows on [Temporal](https://temporal.io).

In this chapter, you add a feature `fulfil`. An order is reserved. If it is paid in time, it is shipped. If it is not paid in time, it is released.

## Step 1: Start Temporal for development

```sh
docker run -d --name temporal -p 7233:7233 -p 8233:8233 \
  temporalio/temporal:latest server start-dev --ip 0.0.0.0
```

The Temporal UI is at http://localhost:8233.

## Step 2: Write the workflow

Create the feature and the workflow:

```sh
kernelctl new feature fulfil
kernelctl new workflow fulfil order
```

The workflow, `features/fulfil/order_workflow.go`:

```go
// features/fulfil/order_workflow.go

package fulfil

import (
	"time"

	"github.com/gopcorn/kernel/sdk"
)

func parseWait(s string) (time.Duration, error) { return time.ParseDuration(s) }

// declareOrder declares the workflow "fulfil.order".
//
// Workflow code is replayed after a restart, so it uses only w for time, waiting
// and calls. Everything that touches the world is a step: w.Call runs an
// operation once and remembers its answer.
func declareOrder(h sdk.Host, payWithin time.Duration) {
	h.Workflow(sdk.Workflow{
		Name: "fulfil.order",
		Run: func(w sdk.WorkflowContext, in []byte) ([]byte, error) {
			if _, err := w.Call("fulfil", "reserve", in); err != nil {
				return nil, err
			}
			if _, paid := w.WaitSignal("order.paid", payWithin); !paid {
				_, err := w.Call("fulfil", "release", in)
				return []byte("released"), err
			}
			if _, err := w.Call("fulfil", "ship", in); err != nil {
				return nil, err
			}
			return []byte("shipped"), nil
		},
	})
}
```

Workflow code follows rules, because Temporal runs it again from the start after a restart:

- Use only `w` for time, waiting and calls. Do not use `time.Now`, random numbers, goroutines, a database or the network inside `Run`.
- Anything that touches the world is a **step**. `w.Call(feature, op, body)` calls an operation of a feature through the kernel, one time. The answer is remembered, so the step does not run again when the workflow is replayed.
- A step that fails with a 5xx answer is tried again. A 4xx answer comes back as an `*sdk.Error`.
- A step can still run twice, for example after a crash. Write the operation so that a second run does the same as the first.

The feature, `features/fulfil/fulfil.go`:

```go
// features/fulfil/fulfil.go

// Package fulfil takes an order from "reserved" to "shipped", or releases it when
// nobody pays. The steps are operations; the waiting is a workflow.
package fulfil

import (
	"context"
	"errors"

	"github.com/gopcorn/kernel/sdk"
)

// Config is the section features.fulfil of the config file.
type Config struct {
	PayWithin string `yaml:"pay_within"` // how long an order waits for its payment, for example 30m; default 1h
}

// Feature is what the kernel loads.
type Feature struct{}

func (Feature) Name() string { return "fulfil" }

type orderRef struct {
	OrderID string `json:"order_id"`
}

func (r *orderRef) Validate() error {
	if r.OrderID == "" {
		return errors.New("order_id is required")
	}
	return nil
}

type statusResponse struct {
	Status string `json:"status"`
}

type startResponse struct {
	Started bool `json:"started"` // false when a workflow for this order already exists
}

func (Feature) Init(h sdk.Host) error {
	cfg := Config{PayWithin: "1h"}
	if err := h.Config(&cfg); err != nil {
		return err
	}
	wait, err := parseWait(cfg.PayWithin)
	if err != nil {
		return err
	}
	declareOrder(h, wait)

	// set returns the Internal operation that moves an order to a status.
	set := func(name, status string) {
		h.Handle(sdk.Op{
			Name: name, Access: sdk.Internal, Request: orderRef{}, Response: statusResponse{},
			Handle: sdk.JSON(func(ctx context.Context, _ sdk.Request, in orderRef) (statusResponse, error) {
				// A step can run twice: writing the same status again is harmless.
				return statusResponse{Status: status}, h.Store().Put(ctx, "order:"+in.OrderID, []byte(status))
			}),
		})
	}
	set("reserve", "reserved")
	set("ship", "shipped")
	set("release", "released")

	h.Handle(sdk.Op{
		Name: "start", Access: sdk.Public, Request: orderRef{}, Response: startResponse{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in orderRef) (startResponse, error) {
			// The id of the workflow is the order id: a second start does nothing.
			started, err := h.Workflows().Start(ctx, "fulfil.order", in.OrderID, r.Body)
			return startResponse{Started: started}, err
		}),
	})
	h.Handle(sdk.Op{
		Name: "paid", Access: sdk.Public, Request: orderRef{}, Response: statusResponse{},
		Handle: sdk.JSON(func(ctx context.Context, _ sdk.Request, in orderRef) (statusResponse, error) {
			err := h.Workflows().Signal(ctx, in.OrderID, "order.paid", nil)
			if errors.Is(err, sdk.ErrWorkflowNotFound) {
				return statusResponse{}, sdk.Err(404, "no_order", "no order with this id is waiting for payment")
			}
			return statusResponse{Status: "paid"}, err
		}),
	})
	h.Handle(sdk.Op{
		Name: "status", Access: sdk.Public, Request: orderRef{}, Response: statusResponse{},
		Handle: sdk.JSON(func(ctx context.Context, _ sdk.Request, in orderRef) (statusResponse, error) {
			v, err := h.Store().Get(ctx, "order:"+in.OrderID)
			if errors.Is(err, sdk.ErrNotFound) {
				return statusResponse{}, sdk.Err(404, "no_order", "unknown order")
			}
			return statusResponse{Status: string(v)}, err
		}),
	})
	return nil
}
```

The `start` operation starts the workflow. The id of the workflow is the id of the order, so a second start for the same order does nothing: `started` is `false`. The `paid` operation sends the signal that the workflow waits for.

## Step 3: Test it without Temporal

The test host has a small engine with a fake clock. A workflow in a test needs no server:

```go
// features/fulfil/fulfil_test.go

package fulfil

import (
	"context"
	"testing"
	"time"

	"github.com/gopcorn/kernel/sdk"
	"github.com/gopcorn/kernel/sdk/sdktest"
)

// newHost runs the feature in a test host. The steps of the workflow call the
// feature's own operations, so the test points each of them at the real handler.
func newHost(t *testing.T, opts ...sdktest.Option) *sdktest.Host {
	h := sdktest.New(t, Feature{}, opts...)
	for _, op := range []string{"reserve", "ship", "release"} {
		h.Stub("fulfil", op, func(ctx context.Context, r sdk.Request) sdk.Response {
			return h.Do(ctx, r.Op, r.Caller, r.Body)
		})
	}
	return h
}

func TestPaidOrderIsShipped(t *testing.T) {
	h := newHost(t)
	start := h.Do(context.Background(), "start", sdk.Caller{}, []byte(`{"order_id":"o1"}`))
	if start.Status != 200 {
		t.Fatalf("%d %s", start.Status, start.Body)
	}
	h.Engine().WaitWaiting(t, "o1", "order.paid")
	h.Do(context.Background(), "paid", sdk.Caller{}, []byte(`{"order_id":"o1"}`))
	if info := h.Engine().Wait(t, "o1"); info.Status != sdk.WorkflowCompleted || string(info.Result) != "shipped" {
		t.Fatalf("%+v", info)
	}
}

func TestUnpaidOrderIsReleased(t *testing.T) {
	h := newHost(t, sdktest.WithConfig(Config{PayWithin: "30m"}))
	if s := h.Do(context.Background(), "start", sdk.Caller{}, []byte(`{"order_id":"o2"}`)); s.Status != 200 {
		t.Fatalf("%d %s", s.Status, s.Body)
	}
	h.Engine().WaitWaiting(t, "o2", "order.paid")
	h.Advance(31 * time.Minute) // the fake clock of the test engine
	if info := h.Engine().Wait(t, "o2"); string(info.Result) != "released" {
		t.Fatalf("%+v", info)
	}
}
```

```sh
$ go test -race ./features/fulfil
ok  	example.com/shop/features/fulfil	1.615s
```

`h.Advance` moves the fake clock. The steps of the workflow call the operations of the same feature, so the test points them at the real handlers with `h.Stub`.

## Step 4: Give the features process an engine

In the default layout, workflow code runs in the process that declares it. Give the features process an engine, in `cmd/features/main.go`:

```go
var tcfg temporal.Config // adapters/temporal
if err := tcfg.ApplyEnv(os.Getenv); err != nil {
	log.Fatal(err)
}
cfg.Workflows = temporal.New(tcfg, nil)
```

The `go.mod` of the project needs `github.com/gopcorn/kernel/adapters`. The settings come from the environment:

| Variable | Meaning |
| --- | --- |
| `TEMPORAL_ADDRESS` | The Temporal server. Default `127.0.0.1:7233`. |
| `TEMPORAL_NAMESPACE` | The namespace. Default `default`. |
| `TEMPORAL_TASK_QUEUE` | The task queue. Give each environment its own. |
| `TEMPORAL_TLS`, `TEMPORAL_TLS_CA_FILE`, `TEMPORAL_TLS_CERT_FILE`, `TEMPORAL_TLS_KEY_FILE`, `TEMPORAL_API_KEY_FILE` | TLS and Temporal Cloud. Use them in production. |

A process that declares a workflow and has no engine does not start. It says so in the log.

## Step 5: Run it

```sh
TEMPORAL_ADDRESS=127.0.0.1:7233 TEMPORAL_TASK_QUEUE=shop \
  KERNEL_SOCKET=/tmp/k.sock FEATURES_SOCKET=/tmp/f.sock ./features
```

```
INFO workflow worker started component=temporal address=127.0.0.1:7233 namespace=default task_queue=shop workflows=1
```

The worker is a runner (chapter 17), so `kernelctl runners list` shows it as `workflows`. `/readyz` fails while the worker is not connected to Temporal.

Start two orders. Pay the first one. Do not pay the second one (the example sets `pay_within: 6s`):

```sh
$ curl -s -XPOST localhost:8080/v1/fulfil/start -d '{"order_id":"o1"}'
{"started":true}
$ curl -s -XPOST localhost:8080/v1/fulfil/start -d '{"order_id":"o2"}'
{"started":true}
$ curl -s -XPOST localhost:8080/v1/fulfil/start -d '{"order_id":"o1"}'
{"started":false}
$ curl -s -XPOST localhost:8080/v1/fulfil/status -d '{"order_id":"o1"}'
{"status":"reserved"}
$ curl -s -XPOST localhost:8080/v1/fulfil/paid -d '{"order_id":"o1"}'
{"status":"paid"}
$ sleep 1; curl -s -XPOST localhost:8080/v1/fulfil/status -d '{"order_id":"o1"}'
{"status":"shipped"}
$ sleep 7; curl -s -XPOST localhost:8080/v1/fulfil/status -d '{"order_id":"o2"}'
{"status":"released"}
$ curl -s -XPOST localhost:8080/v1/fulfil/paid -d '{"order_id":"nope"}'
{"error":{"code":"no_order","message":"no order with this id is waiting for payment"}}
```

Look at the history in Temporal:

```sh
$ temporal workflow list
  Status     WorkflowId  Type          StartTime
  Completed  o2          fulfil.order  47 seconds ago
  Completed  o1          fulfil.order  47 seconds ago
```

Stop the features process while an order waits, and start it again. The workflow goes on. A step that finished is not run again.

## Start a workflow from an event

A workflow can start when an event arrives. Add a trigger to the workflow:

```go
Triggers: []sdk.Trigger{{Topic: "orders.placed", IDFrom: "order_id"}},
```

The id of the workflow comes from the field `order_id` of the event. Events arrive at least one time, and a second start with the same id does nothing, so a repeated event does not start a second workflow. A trigger with `Signal: "order.paid"` sends the event to the workflow as a signal in place of starting one.

## Look after workflows

- The admin API and `kernelctl workflows list|show|signal|terminate` work when the kernel has its own engine (`temporal.enabled`, for features in the kernel's program: chapter 15). With the ready-made kernel, the engine is in your features process. Then the kernel answers 501 to these calls, and you use the Temporal UI or the `temporal` command.
- A workflow has a `RunTimeout`. Set it, so that a lost workflow does not run for ever.
- Production needs TLS to Temporal (`TEMPORAL_TLS=true`). Workflow input and output cross that connection. A kernel with its own engine and `KERNEL_ENV=production` does not start without TLS. Your features process must do this check itself.
- Not available: queries, child workflows and versioning of workflow code.

[Operate: Workflows](/operate/workflows/) has all settings, the metrics and the tracing.
