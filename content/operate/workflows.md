---
title: "Workflows"
weight: 5
type: docs
---

A workflow is a process that takes minutes or days and must survive restarts.
Examples are a payment that waits for a confirmation, and an order that moves through several
features. A feature declares the workflow, and the kernel runs it on Temporal. You write Go,
not Temporal code, and the feature imports only the `sdk`.

```go
func (f *Feature) Init(h sdk.Host) error {
	h.Workflow(sdk.Workflow{
		Name: "payment.collect",
		// Subscriber role: an event starts the workflow. The id comes from the payload.
		Triggers: []sdk.Trigger{
			{Topic: "deposit.requested", IDFrom: "order_id"},
			// ... and an event can signal a running one:
			{Topic: "deposit.confirmed", IDFrom: "order_id", Signal: "payment.confirmed"},
		},
		Run: func(w sdk.WorkflowContext, in []byte) ([]byte, error) {
			if _, err := w.Call("wallet", "hold", in); err != nil { // a step
				return nil, err
			}
			if _, ok := w.WaitSignal("payment.confirmed", 10*time.Minute); !ok {
				w.Call("wallet", "release", in) // compensation
				return nil, sdk.Err(408, "timeout", "payment not confirmed")
			}
			return w.Call("wallet", "capture", in)
		},
	})
	return nil
}

// From an operation or an event handler:
//   started, err := h.Workflows().Start(ctx, "payment.collect", orderID, body)
//   err = h.Workflows().Signal(ctx, orderID, "payment.confirmed", body)
//   info, err := h.Workflows().Describe(ctx, orderID)
```

## Turn it on

```yaml
temporal:
  enabled: true
  address: temporal.internal:7233
  namespace: payments
  task_queue: kernel-prod      # one per environment
  tls: { enabled: true, ca_file: /etc/kernel/temporal-ca.pem }
  api_key_file: /run/secrets/temporal_api_key   # Temporal Cloud
```

Or `TEMPORAL_ENABLED=true`, `TEMPORAL_ADDRESS`, `TEMPORAL_NAMESPACE`,
`TEMPORAL_TASK_QUEUE`, `TEMPORAL_TLS`, `TEMPORAL_TLS_CA_FILE`,
`TEMPORAL_TLS_CERT_FILE`, `TEMPORAL_TLS_KEY_FILE`, `TEMPORAL_TLS_SERVER_NAME`,
`TEMPORAL_API_KEY_FILE`. With `KERNEL_ENV=production` the kernel refuses to
start with Temporal enabled and TLS off. A kernel in which features declare
workflows but Temporal is off does not start, and names the workflows.

Locally, run `make dev-up PROFILES=temporal`, then `make dev-env PROFILES=temporal`.
The dev server keeps nothing when it stops. The UI is at `127.0.0.1:8233`.

## The rules of workflow code

Workflow code is **replayed** from its history after a restart or when a worker
picks it up. It must do the same thing each time:

- Use only the `WorkflowContext`: `Call`, `Sleep`, `WaitSignal`, `Now`, `ID`.
- Do not use `time.Now`, `time.Sleep`, random numbers, goroutines, channels, or
  maps whose order matters. Do not read the database, the cache, a file or the
  network. Put that work in an operation and call it with `w.Call`. The kernel records its result
  and does not repeat it on replay.
- Do not change the shape of a workflow that has running instances without a plan.
  Examples are to add a step in the middle or to reorder steps. Temporal reports a
  non-determinism error. Start a new workflow name for a new shape.

## Steps

A step is an operation call that the kernel makes as the feature that declared the workflow.
So it is an internal call. It skips `Requires`, as every call between features
does. A feature that acts for a user must check the scope itself and put the
user in the input.

The call goes through `Dispatch`, so the timeout, limits,
circuit breaker, metrics and tracing apply. The kernel tries a step again when the answer is 5xx, 408 or 429, or the
feature is off. The default is 10 attempts, with a pause of 1 s that doubles up to 1 m. A 4xx comes back to the workflow code at once as an
`*sdk.Error`.

A step can run more than once. The operation receives `Request.Key =
"wf:<workflow id>:<step>"`, the same for every attempt: use it (`sdk.Once`) so
that charging twice cannot happen.

## Triggers and ids

Events have no id and arrive at least once. So the id of a workflow comes from
the payload: `IDFrom: "order_id"`. A dotted path reaches inside objects. Temporal
refuses a second start with the same id, also after the first finished. So a
repeated event does nothing. Without `IDFrom`, the id is a hash of the payload.

A trigger with `Signal` sends the event as a signal to the workflow that `IDFrom` names.
The kernel drops a signal for a workflow that is gone.

## Where the code runs

- Features in the kernel's process: the kernel's worker runs them.
- Features in a features process: workflow code runs where it is declared.
  Give the process an engine:

  ```go
  engine := temporal.New(temporalCfg, log) // adapters/temporal
  client.Run(ctx, client.Config{ /* ... */ Workflows: engine}, features...)
  ```

  Its worker is a runner of that process. **Give it its own task queue** (`TEMPORAL_TASK_QUEUE`
  or `Config.TaskQueue`). Suppose the kernel also has `temporal.enabled` on the same task queue.
  Then its worker receives tasks for workflows that it does not have.

  The features process has no `/metrics` of its
  own. So the `temporal_*` metrics of the engine exist only for the engine of the kernel. The runner state
  of the engine (`kernel_runner_*{feature="workflows"}`) goes to the kernel in both cases. The
  `go.mod` of the process needs `github.com/gopcorn/kernel/adapters`.

  A features process with no engine of its own
  can still start, signal and describe the workflows of the engine of the kernel.
  `h.Workflows()` goes over the socket. A process that declares a
  workflow and has no engine does not start.

## Operating

The admin API works with the engine that runs your workflows. A features process that
has an engine (`client.Config.Workflows`) tells the kernel at hello. The kernel then
asks it over the socket to list, show, signal and end workflows. If the
kernel itself has an engine (`temporal.enabled`, the embedded layout), the kernel uses that one. The
admin API lists the workflows of all engines.

A kernel older than 1.3 answers 501
"this kernel has no workflow engine" for an engine in a features process. For such a kernel, use the Temporal UI or
`temporal workflow list` and `temporal workflow show`.

- `kernelctl workflows [list|show <id>|signal <id> <signal> [json]|terminate <id> [reason]]`,
  and the admin API `GET /admin/workflows`, `GET /admin/workflows/{id}`,
  `POST /admin/workflows/{id}/signal/{name}`, `POST /admin/workflows/{id}/terminate`.
  The scopes are `workflows:read` and `workflows:write`. The kernel audits `signal` and `terminate`.
- `/readyz` fails (`workflows`) while the worker is not connected to Temporal.
- The worker is a runner named `workflows` (`kernelctl runners list`): if Temporal
  is down it is started again with the usual backoff.
- `/metrics` has the Temporal SDK's metrics as `temporal_*` and
  `kernel_runner_*{feature="workflows"}`.

## Testing

```go
func TestPayment(t *testing.T) {
	h := sdktest.New(t, payment.Feature{})
	h.Stub("wallet", "hold", ok)     // steps go to stubs
	h.Stub("wallet", "capture", ok)
	h.Bus().Publish(ctx, sdk.Event{Topic: "deposit.requested", Payload: []byte(`{"order_id":"o1"}`)})
	h.Engine().WaitWaiting(t, "o1", "payment.confirmed")
	h.Workflows().Signal(ctx, "o1", "payment.confirmed", nil)
	info := h.Engine().Wait(t, "o1") // info.Status == sdk.WorkflowCompleted
	// h.Advance(11 * time.Minute) makes a WaitSignal time out
}
```

The in-memory engine runs the code once, without replay, so it cannot catch
non-deterministic code. `kernelctl new workflow <feature> <name>` writes a workflow
and a test like this one.

## Not done

- The port has no queries (reading the state of a workflow while it runs). Use `Describe`.
- Child workflows, schedules, search attributes, versioning (`workflow.GetVersion`)
  and continue-as-new are not exposed. A workflow that runs for ever should be
  split by hand.
- One engine for each kernel: there is no choice of several namespaces.

## Tracing

When the kernel has tracing on (`OTEL_EXPORTER_OTLP_ENDPOINT`), the Temporal
engine uses the same provider (`engine.Trace(tracer)`). The ready-made kernel does
this for you. A workflow that starts inside a traced request joins that trace. The
spans are `StartWorkflow:<name>`, `RunWorkflow:<name>` and
`RunActivity:kernel.step`. The operation of each step is a child of the activity.
So a request, its workflow and the operations of its steps are one trace.

The kernel traces a
signal that you send through the admin API or `Host.Workflows().Signal` in the same
way. We checked this against a real Temporal server
(`TestWorkflowIsTracedIntoTheRequestsTrace`). A workflow engine in a features
process has no tracer unless you call `Trace` yourself with the provider.
