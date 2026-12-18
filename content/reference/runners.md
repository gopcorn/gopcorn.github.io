---
title: "17. Run work in the background"
weight: 17
type: docs
---

A feature can do more than answer calls. It can run for as long as the program runs: read a queue, poll an API, or do a job every minute. This kind of code is a **runner**. In this chapter, you add a feature `digest` that counts one run every few seconds.

## Step 1: Write the runner

A feature that has a method `Run(ctx context.Context) error` is a runner. The kernel starts `Run` in its own goroutine after every `Init` is done. The kernel cancels `ctx` when the program stops, and when somebody switches the feature off.

Create the feature:

```sh
kernelctl new feature digest
```

Replace `features/digest/digest.go`:

```go
// features/digest/digest.go

// Package digest counts, once in a while, how many times it ran. It shows a
// runner: code that runs for as long as the process lives.
package digest

import (
	"context"
	"encoding/binary"
	"time"

	"github.com/gopcorn/kernel/sdk"
)

// Config is the section features.digest of the config file.
type Config struct {
	Interval time.Duration `yaml:"interval"` // how often the digest runs; default 10s
}

type runsResponse struct {
	Runs uint64 `json:"runs"`
}

// Feature is what the kernel loads. It is also a sdk.Runner.
type Feature struct {
	h   sdk.Host
	cfg Config
}

func (*Feature) Name() string { return "digest" }

// RunnerSpec makes the runner exclusive: with several kernels, one runs it.
func (*Feature) RunnerSpec() sdk.RunnerSpec {
	return sdk.RunnerSpec{Exclusive: true, RequireReady: true}
}

func (f *Feature) Init(h sdk.Host) error {
	f.h, f.cfg = h, Config{Interval: 10 * time.Second}
	if err := h.Config(&f.cfg); err != nil {
		return err
	}
	h.Handle(sdk.Op{
		Name:     "runs",
		Access:   sdk.Public,
		Response: runsResponse{},
		Handle: sdk.JSON(func(ctx context.Context, _ sdk.Request, _ struct{}) (runsResponse, error) {
			return runsResponse{Runs: f.runs(ctx)}, nil
		}),
	})
	return nil
}

func (f *Feature) runs(ctx context.Context) uint64 {
	v, err := f.h.Store().Get(ctx, "runs")
	if err != nil || len(v) != 8 {
		return 0
	}
	return binary.BigEndian.Uint64(v)
}

// Run counts one run every interval, until the kernel cancels ctx.
func (f *Feature) Run(ctx context.Context) error {
	return sdk.Every(f.cfg.Interval, func(ctx context.Context) error {
		b := make([]byte, 8)
		binary.BigEndian.PutUint64(b, f.runs(ctx)+1)
		f.h.Log().InfoContext(ctx, "digest ran", "runs", f.runs(ctx)+1)
		return f.h.Store().Put(ctx, "runs", b)
	}, func(err error) { f.h.Log().Error("digest failed", "err", err) }).Run(ctx)
}
```

Points to see:

- `sdk.Every` calls a function every `interval`. It waits for the function to finish, so two rounds never overlap. A failure goes to the second function and does not stop the runner.
- `Run` returns when `ctx` is cancelled. A runner that does not return holds the stop of the program for `stop_timeout`.
- The feature has pointer receivers, because it keeps state. Edit `cmd/features/main.go`: use `&digest.Feature{}` in place of `digest.Feature{}`.
- `RunnerSpec` is optional. It sets the name, the restart policy, the stop timeout, `RequireReady` and `Exclusive`.

## Step 2: Test it

```go
// features/digest/digest_test.go

package digest

import (
	"context"
	"testing"
	"time"

	"github.com/gopcorn/kernel/sdk"
	"github.com/gopcorn/kernel/sdk/sdktest"
)

func TestDigestCountsRuns(t *testing.T) {
	f := &Feature{}
	h := sdktest.New(t, f, sdktest.WithConfig(Config{Interval: 20 * time.Millisecond}))
	run := sdktest.StartRunner(t, f)
	run.WaitReady(time.Second)

	deadline := time.Now().Add(2 * time.Second)
	for f.runs(context.Background()) < 3 {
		if time.Now().After(deadline) {
			t.Fatal("the digest did not run three times")
		}
		time.Sleep(10 * time.Millisecond)
	}
	res := h.Do(context.Background(), "runs", sdk.Caller{}, []byte("{}"))
	if res.Status != 200 {
		t.Fatalf("%d %s", res.Status, res.Body)
	}
	if err := run.Stop(time.Second); err != nil {
		t.Fatal(err)
	}
}
```

`sdktest.StartRunner` starts the runner with a context that the test can cancel. It fails the test if the runner does not stop.

```sh
$ go test -race ./features/digest
ok  	example.com/shop/features/digest	1.402s
```

## Step 3: Run it

Add the setting to `cmd/features/features.yaml`:

```yaml
features:
  digest:
    interval: 2s
```

Start the kernel and the features process. The log of the features process shows the runner:

```
INFO runner started feature=digest runner=digest
INFO digest ran runs=1
INFO digest ran runs=2
```

Ask the kernel for the state of the runners:

```sh
$ kernelctl runners list
FEATURE    RUNNER     STATE    READY  RESTARTS  LAST ERROR
digest     digest     running  true   0         -
```

`GET /admin/runners` gives the same as JSON. It needs the scope `runners:read`. The metrics `kernel_runner_state`, `kernel_runner_ready` and `kernel_runner_restarts_total` show the same data.

## What the kernel does for you

| Event | What happens |
| --- | --- |
| `Run` returns an error, or panics | The kernel logs it and starts `Run` again after a pause. The pause starts at 1 second, doubles each time to 1 minute, and has a random part. A run of 1 minute resets the pause. |
| `Run` returns `nil` | The runner stopped on purpose. It does not start again, unless the policy is `always`. |
| `Run` returns `sdk.Fatal(err)` | A restart cannot fix this (for example, bad credentials). The runner stays `failed`, and `/readyz` answers 503. |
| Somebody switches the feature off | The kernel cancels `ctx`. When the feature is on again, the runner starts again. |
| The program stops | The kernel cancels `ctx` and waits up to `stop_timeout` (10 seconds in the ready-made kernel). |

Set the policy for all runners in the `runners:` section of the config, or for one runner with `RunnerSpec`:

```yaml
runners:
  restart: on_failure   # on_failure | always | never
  backoff_min: 1s
  backoff_max: 1m
  stop_timeout: 10s
  per_feature:
    digest: { restart: always }
```

A runner can call `sdk.Ready(ctx)` when it has connected. With `RequireReady: true`, `/readyz` says "not ready" until it does.

## Step 4: Make it run on one instance only

Every kernel instance starts every runner. For a queue consumer, this is what you want. For a job that must run once for the whole cluster, it is wrong.

`digest` has `Exclusive: true` in its `RunnerSpec`. Then each instance tries to take a lock named `runner:digest/digest`. One instance holds it and runs `Run`. The others show the state `standby` and try again every 3 seconds. When the holder stops or crashes, another instance takes over. A standby instance is not a problem for `/readyz`.

Which lock the kernel uses:

| The kernel has | Lock |
| --- | --- |
| `DATABASE_URL` | A Postgres advisory lock. Postgres frees it when the connection of a crashed holder closes. |
| `REDIS_URL` or `VALKEY_URL` | A key with an expiry (`lock_ttl`, 15 seconds by default). The holder renews it. |
| Neither | A lock in the process. It does not work for several instances. The kernel logs a warning. |

A **features process** needs no lock of its own: the kernel takes it with the lock in the table and keeps it for the process. (Kernel 1.3 and later. If you want a lock of your own, or the kernel is older, set it in `cmd/features/main.go`:

```go
pool, err := postgres.Open(ctx, os.Getenv("DATABASE_URL"), 4)
if err != nil {
	log.Fatal(err)
}
defer pool.Close()
cfg.Locker = postgres.NewLocker(pool) // or redis.NewLocker(rdb)
```

Without a kernel lock and without `cfg.Locker`, an exclusive runner fails at the start with a message that says why.) The log shows:

```
INFO took the lock of an exclusive runner feature=digest runner=digest lock=runner:digest/digest
INFO runner started feature=digest runner=digest
```

A lock is a lease. After a network failure, the old holder can run for up to `lock_ttl` while a new holder has started. Make the work safe to repeat.

[Operate: Runners](/operate/runners/) has all settings.
