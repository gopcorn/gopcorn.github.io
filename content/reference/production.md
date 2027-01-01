---
title: "11. Prepare for production"
weight: 11
type: docs
---

In this chapter, you add rate limits and tracing. Then you look at the other protections that the project server already has: timeouts, limits, circuit breakers, health checks, metrics and a graceful shutdown.

## Step 1: Set the limits and the tracing

All of these are settings of the kernel. Add them to `kernel.env`:

```sh
# Rate limits for calls over HTTP. Each caller can call each operation
# 20 times each second, with bursts of 40. orders.place is slower.
KERNEL_RATE_LIMIT=20:40
KERNEL_RATE_LIMIT_OPS=orders.place=1:5

# A handler that runs longer than 5 seconds gets 504. More than 500 requests
# at the same time get 503.
KERNEL_TIMEOUT=5s
KERNEL_MAX_IN_FLIGHT=500

# Traces go to an OpenTelemetry collector, for example Jaeger.
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
OTEL_SERVICE_NAME=shop
```

## Step 2: Start Jaeger

Jaeger receives traces and shows them. Start it next to the other services:

```sh
docker run -d --name shop-jaeger -p 16686:16686 -p 4318:4318 jaegertracing/jaeger:2.11.0
```

## Step 3: Run it

1. Restart the kernel and the features process:

   ```sh
   kernelctl dev
   ```

2. Send 7 orders quickly:

   ```sh
   for i in 1 2 3 4 5 6 7; do
     curl -s -o /dev/null -w '%{http_code} ' -XPOST localhost:8080/v1/orders/place \
       -H "X-Api-Key: $ALICE_KEY" -H "Idempotency-Key: rl-$i-$RANDOM" -d '{"product":"book"}'
   done
   # 200 200 409 409 409 429 429
   ```

   Result: after a burst of 5 calls, the kernel answers 429 `rate_limited` with a `Retry-After` header. The handler does not run. (The 409 answers come from the wallet: the balance is too low. The numbers in your result depend on the balance of Alice.)

3. Read the metrics with the `ops` token:

   ```sh
   curl -s -H "Authorization: Bearer $OPS" localhost:8080/metrics | grep -E '^kernel_requests_total\{feature="orders"'
   ```

   ```text
   kernel_requests_total{feature="orders",op="place",status="200"} 2
   kernel_requests_total{feature="orders",op="place",status="409"} 3
   kernel_requests_total{feature="orders",op="place",status="429"} 2
   ```

4. Open Jaeger at `http://localhost:16686` and select the service `shop`. A trace of `orders.place` contains the child spans `catalog.get` and `wallet.debit`. So one trace follows a full request through all features, also over the socket to your features process.

## More for production

- Put the settings in a config file and compile it into the kernel: [chapter 16](/reference/configure/).
- Write the logs to a rotated file, and scrape `/metrics` with Prometheus. The kernel repository has alert rules and a Grafana dashboard: [chapter 16](/reference/configure/) and [Operate: Metrics](/operate/metrics/).
- Set `KERNEL_ENV=production`. The kernel then refuses a start with a weak setup. Some examples are a log file that other users can read, a metrics listener on every interface, and a workflow engine without TLS. See [Operate: Hardening](/operate/hardening/).
- In production, the kernel keeps no log lines in memory. `GET /admin/logs` reads the end of the log file (kernel 1.8.0 and later). Set `KERNEL_LOG_OUTPUT=both` and `KERNEL_LOG_FILE`. Without a log file, the route answers 404. In development, the route reads a buffer in memory. See [Operate: Logs](/operate/logging/#read-the-log-with-the-admin-api).

## What the kernel already does

These protections are on in the ready-made kernel, or you set them with one variable:

| Protection | Setting | What it does |
| --- | --- | --- |
| Timeout | `KERNEL_TIMEOUT` (default `10s`) | A handler that runs longer gets 504 `timeout`. The kernel cancels its context. |
| Requests in flight | `KERNEL_MAX_IN_FLIGHT` (default: no limit) | Above this number of requests at the same time, the kernel answers 503 `overloaded` immediately, in place of a queue without end. |
| Circuit breakers | On by default. `KERNEL_CIRCUIT_BREAKER=off` turns them off. `KERNEL_BREAKER_COOLDOWN` (default `30s`) | Each feature has a circuit. It opens when 10 or more of the last 20 calls ran and half or more failed with 5xx. For 30 seconds, calls get 503 `circuit_open` immediately. Then one test call goes through. Only 5xx answers count. One broken feature does not affect the others. |
| Panics | Always on | A panic in a handler gives 500 `internal`. The process continues. |
| Graceful shutdown | Always on. `KERNEL_DRAIN_DELAY` (default `5s`) | On SIGTERM, `/readyz` answers 503, then the running requests finish (15 seconds at most). |
| Readiness | Automatic | `GET /readyz` answers 503 during startup, during a drain, and when Postgres or Redis does not answer. |
| Body size | `KERNEL_MAX_BODY` (default 1 MiB) | A larger body gets 413 `too_large`. |

## All options

### Health

- `GET /healthz` answers 200 when the process serves requests. It checks nothing else. Use it as a liveness probe.
- `GET /readyz` answers 200 `{"status":"ready"}` when the kernel is ready. Use it as a readiness probe. In an embedded kernel, add your own checks with `kernel.WithReadinessCheck(name, func)`.

### Metrics

`GET /metrics` needs an admin token with the scope `metrics`. It has these metrics in the Prometheus format:

| Metric | Meaning |
| --- | --- |
| `kernel_requests_total{feature,op,status}` | Calls, by answer status. |
| `kernel_request_duration_seconds` | A histogram of the handler time. |
| `kernel_in_flight` | Requests that run now. |
| `kernel_circuit_state{feature}` | 0 closed, 1 open, 2 half open. |
| `kernel_auth_requests_total{provider,result}` | Sign-in results (chapter 4). |

### Rate limits

- The caller is the signed-in subject. When nobody is signed in, it is the address of the connection. Behind a proxy, that is the address of the proxy. Then limit by user, or put the limiter in the proxy.
- In an embedded kernel, `kernel.RateLimits.PerTenant` is one limit for each tenant, across all operations. All users of the tenant share it. `RateLimits.Tenants` has exceptions for named tenants. The ready-made kernel has `KERNEL_RATE_LIMIT` and `KERNEL_RATE_LIMIT_OPS` only.
- Calls between features have no limit.

### Circuit breaker settings

The window (20 calls), the minimum number of calls (10) and the failure ratio (0.5) are fixed in the ready-made kernel. Only the cooldown and the on/off switch are settings. An embedded kernel can set all four with `kernel.CircuitBreaker`: `Window`, `MinRequests`, `FailureRatio` and `Cooldown`.

### Tracing

- An incoming `traceparent` header continues the trace of the caller.
- `OTEL_EXPORTER_OTLP_ENDPOINT` sends traces over OTLP/HTTP, for example `http://localhost:4318`. An `https://` address uses TLS. `OTEL_SERVICE_NAME` is the service name (default `kernel`). `OTEL_EXPORTER_OTLP_INSECURE=true` allows a plain connection to an address that is not `http://`. Use it only on a private network.
- `OTEL_EXPORTER_OTLP_HEADERS` adds headers to each export, for example the credentials of the collector. Write each header as `name=value`, with a comma between two headers. Write special characters in a value in percent-encoded form.
- A call that a feature makes through the kernel keeps the trace of its caller, also when the feature runs in the features process.
- In an embedded kernel, use `otel.Setup(ctx, service, endpoint, insecure)` or `otel.New(tracerProvider, propagator)` with `kernel.WithTracer`.

> **WARNING:** Do not set `OTEL_EXPORTER_OTLP_INSECURE=true` with an `https://` address. The kernel then sends the traces and the headers as plain text. Other persons on the network can read your credentials.

> **WARNING:** OpenTelemetry v1.47.0 writes a malformed header value to the log. The value can contain your credentials. `adapters` v1.4.0, `cmd/kernel` v1.3.0 and the Linux file of `kernel` v1.9.2 use this version. OpenTelemetry v1.48.0 corrects the problem ([GHSA-g3pw-h497-xqr9](https://github.com/advisories/GHSA-g3pw-h497-xqr9)).

- For the ready-made kernel, build the program from a checkout of `main`. See [Install the kernel program](/getting-started/#install-the-kernel-program). A Linux file that is newer than `kernel` v1.9.2 also has the correction.
- If you keep an older program, make sure that the header value is correct.
- For an embedded kernel, run `go get go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracehttp@v1.48.0` in your project.
- If the log contains a credential, replace the credential.

### Other options

| Option | Default | Purpose |
| --- | --- | --- |
| `KERNEL_MAX_BODY` | 1 MiB | The largest request body, in bytes. |
| `KERNEL_AUDIT_LOG` | none | A file for the audit events, as JSON lines. |

The ready-made kernel writes JSON logs to its standard error. Each line has the request ID. In an embedded kernel, `kernel.WithLogger(l)` sets the logger and `kernel.WithMetrics(sources...)` adds lines to `/metrics`.

### Request IDs

Send `X-Request-ID` (64 characters or fewer) to find the log lines of a request. If you do not send one, the kernel makes one. Each response has it.
