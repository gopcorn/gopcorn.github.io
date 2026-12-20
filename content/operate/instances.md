---
title: "Run more than one instance"
weight: 11
type: docs
---

One kernel is enough for most services. You run more than one when a single
process cannot take the traffic, or when one instance may fail without an
outage. Requests scale out without trouble: every instance serves any request.
The settings and the data have to be shared, and this page lists what.

**The kernel does not balance load.** Put any balancer or ingress that you like in front of the kernels (nginx, Envoy, a cloud balancer, Kubernetes). This page lists what the kernels need so that they work well behind it. To watch and change many kernels at once, use the [dashboard](/dashboard/).

There are three ways to arrange it. Pick the one that matches your setup.

| Arrangement | Where the features run | Where to start |
| --- | --- | --- |
| **Embedded**: your program contains the kernel | In the same process | [Embedded behind a balancer](#embedded-behind-a-balancer) |
| **A kernel on every machine** | In a features process next to each kernel | [The checklist](#the-checklist) |
| **One kernel, many features processes** | Features processes on other machines | Not supported. See [one kernel and many features processes](#one-kernel-and-many-features-processes) |

## The checklist

Do all of these before you run a second instance. With
`KERNEL_ENV=production` the kernel refuses the first one.

1. **Use a database that all instances share.** Set `DATABASE_URL`
   (Postgres), `MARIADB_DSN`, or `MONGODB_URI`. `SQLITE_DIR` is a file on one
   machine, so it is for one instance only. Without any of these, the kernel keeps
   its data in memory, and each instance has its own empty copy. Production mode
   refuses to start in that case. To say that you want memory, set `KERNEL_STORAGE=memory`.
2. **Share the rate limit.** Set `REDIS_URL` (or `VALKEY_URL`) and
   `KERNEL_RATE_LIMIT_SCOPE=shared`. Without it each instance counts alone, and
   with three instances a caller may send three times the limit. With `KERNEL_RATE_LIMIT_ON_FAILURE=closed` the kernel answers 503
   when the cache is down, instead of counting alone.
3. **Tell the kernel who the load balancer is.** Set
   `KERNEL_TRUSTED_PROXIES` to the addresses or networks of the balancers, for
   example `10.0.0.0/8,192.168.1.5`. Then the kernel reads the address of the caller from
   `X-Forwarded-For`. It uses that address for rate limits, the audit log (`From`), the admin sign-in
   lockout and guards. Without the setting, all anonymous callers share the address of the
   balancer, and so they share one limit.

   Only list networks that you control. The kernel reads the header from the
   right and takes the first address that is not a trusted proxy. So it ignores a value that
   the client wrote at the left. The kernel never reads the header of a connection from an address that
   is not in the list.
4. **Give each instance a name.** `KERNEL_INSTANCE_ID` shows in
   `/admin/info` (`instance_id`, `hostname`), in the `instance` label of
   `kernel_build_info`, and so in your dashboards. The default is the host name,
   which is right for a pod or a virtual machine. Use 1 to 64 letters, digits and
   `. _ : -`.
5. **Check `/readyz` from your balancer or orchestrator.** It answers 503 while the kernel starts or drains, and when the features process is gone or has not joined.
   It also answers 503 when a dependency fails, for example the database or the cache. See
   [Metrics](/operate/metrics/) for what each field says. `/healthz` is for the
   orchestrator that restarts a process. It checks nothing else.
6. **Give the same config to every instance.** `kernel_build_info` has a
   `config_hash`: if two instances show a different one, they run different
   settings.

## What is shared and what is not

Everything below is true for a kernel with the settings of the checklist.

| | Shared by all instances? | Notes |
| --- | --- | --- |
| Data of the features | Yes | In the database |
| Events | Yes | One instance handles each event. With a broker, it is one instance in its group. Without a broker, it is the instance that takes the outbox row first |
| Exclusive runners (`Exclusive: true`) | Yes | Run on one instance at a time (a lock in Postgres, Redis or Valkey) |
| Rate limits | Yes, with `KERNEL_RATE_LIMIT_SCOPE=shared` | |
| Feature flags | Yes, in the database | |
| Turning an operation off in the admin API | **No** | It changes the instance that you called. See below |
| Circuit breakers, calls and failures lists, the audit ring (the last 1,000 events), the time series | **No** | Each instance has its own. Read them from every instance, or use the logs and `/metrics` |
| Admin changes at run time (revoke a token, change the log level, reload the policy) | **No** | They apply to the instance that you called. Call every instance |
| Config, tokens file | **No** | Read when the instance starts. Deploy the same files to all |

### Changes to the admin API reach one instance

A request that goes through the balancer reaches any one instance. To change
all of them, call the admin address of each instance directly, not through the
balancer. Put the admin API on its own address (`KERNEL_ADMIN_ADDR`, as production
mode requires).

The [dashboard](/dashboard/) does this for you. It connects to the
admin address of every kernel and shows them side by side. It sends a change to the
kernels that you choose, with the answer of each. `kernelctl` talks to one kernel
at a time (`KERNEL_URL`).

## One kernel and many features processes

A feature name belongs to one process. Suppose a second features process says hello
with a name that the kernel already serves. Then the kernel replaces the first process. This is how a
redeploy works. So a pool of copies of one feature behind one kernel is
**not supported**.

It cannot work by accident either. The socket between the
kernel and a features process is a Unix socket on one machine.

If you need more capacity for one feature, run another kernel next to another
features process, and put the balancer in front of the kernels.

## Embedded behind a balancer

When your program contains the kernel (`kernel.New(...)` in your own
`main`), the same rules apply, and you set them in code:

```go
nets, err := kernel.ParseTrustedProxies(os.Getenv("TRUSTED_PROXIES")) // "10.0.0.0/8,192.168.1.5"
if err != nil {
	log.Fatal(err)
}
k := kernel.New(
	kernel.WithInstanceID(os.Getenv("HOSTNAME")),
	kernel.WithTrustedProxies(nets...),
	kernel.WithStorage(store),                          // a database all instances share
	kernel.WithBus(outbox),                             // the outbox of that database
	kernel.WithLocker(postgres.NewLocker(pool)),        // exclusive runners
	kernel.WithRateLimits(kernel.RateLimits{Default: kernel.RateRule{PerSecond: 100, Burst: 200}}),
	kernel.WithRateBackend(redis.NewRateLimiter(rdb)),  // one limit for all instances
)
```

Drain before you stop. On `SIGTERM`, call `k.Drain()` so that `/readyz`
answers 503. Wait a few seconds for the balancer to notice. Then shut the
HTTP server down.

The kernel binary does this with `KERNEL_DRAIN_DELAY` (default
5 seconds). Your program must do the same. If it does not, the balancer sends requests to a
process that has stopped listening.
