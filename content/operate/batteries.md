---
title: "Batteries"
weight: 8
type: docs
---

A battery is an integration that the kernel plugs into. Examples are a database, a cache, a broker, a sign-in method, an observability tool and a workflow engine. A feature never imports one. It asks the `sdk.Host` for `Store()`, `Cache()` or `Bus()`, and the operator picks the battery with settings.

Status: **done** means implemented and tested. **Partly** means that it works with limits that the notes tell. **Not built** means no code.

## Storage

| Battery | Status | Setting | Notes |
| --- | --- | --- | --- |
| PostgreSQL | Done | `DATABASE_URL` | Store, SQL, migrations, a role for each feature, outbox, flags, locks. The reference storage. |
| MariaDB / MySQL | Done | `MARIADB_DSN` | A user for each feature, flags. The outbox is opt-in (`KERNEL_MARIADB_OUTBOX=on`). |
| SQLite | Done | `SQLITE_DIR` | One file for each feature. No outbox. For development and small installs. |
| MongoDB | Done | `MONGODB_URI` | Document store. No outbox. |
| CockroachDB, YugabyteDB, SQL Server, DynamoDB | Not built | | CockroachDB and YugabyteDB speak the Postgres protocol, so they may work with the Postgres adapter. This is not tested. |

## Cache and rate limits

| Battery | Status | Setting | Notes |
| --- | --- | --- | --- |
| Redis | Done | `REDIS_URL` | The cache, shared rate limits, the record of used callbacks, locks for exclusive runners. |
| Valkey | Done | `VALKEY_URL` | The same adapter. |
| In memory | Done | (default) | One process. The data is lost when the process stops. |
| Memcached, DragonflyDB, KeyDB | Not built | | |

## Events and messaging

| Battery | Status | Setting | Notes |
| --- | --- | --- | --- |
| Transactional outbox | Done | (with Postgres or MariaDB) | At-least-once delivery. |
| Apache Kafka, Redpanda | Done | `KAFKA_BROKERS` | A retry, then the topic `<topic>.dlq`. |
| RabbitMQ | Done | `RABBITMQ_URL` | |
| NATS | Done | `NATS_URL` | |
| Redis Streams | Done | `STREAMS_URL` | |
| Google Pub/Sub, AWS SNS/SQS, Azure Service Bus | Not built | | |

## Background work and workflows

| Battery | Status | Setting | Notes |
| --- | --- | --- | --- |
| Runners | Done | `runners:` | Code that runs for the life of the process, with restarts. Also in a features process. [Chapter 17](/reference/runners/) |
| Exclusive runners | Done | `RunnerSpec{Exclusive: true}` | One instance at a time, with a Postgres, Redis or in-process lock. |
| Temporal | Done | `TEMPORAL_*` | Workflows. Start, signal, describe, list, `terminate`. Not built: queries, child workflows, schedules, versioning. [Chapter 18](/reference/workflows/) |
| Cron | Not built | | Use an exclusive runner with `sdk.Every`. |

## Observability

| Battery | Status | Setting | Notes |
| --- | --- | --- | --- |
| Prometheus: requests, runners, build | Done | `metrics:` | [Metrics](/operate/metrics/) |
| Prometheus: Go runtime, pools, outbox | Partly | `metrics.runtime` | Done. Not built: lag of broker consumers, OpenMetrics and exemplars. |
| OpenTelemetry traces | Done | `OTEL_EXPORTER_OTLP_ENDPOINT` | The trace passes to a features process and into workflows. |
| Structured logs and log files | Done | `log:` | Level, JSON or text, rotation. [Logs](/operate/logging/) |
| Audit log | Done | `log.audit_file` | Admin sign-ins and changes. |
| OpenTelemetry metrics and logs, Sentry, pprof, log shippers | Not built | | Read stdout with the agent of your platform. |

## Sign-in and access

| Battery | Status | Setting | Notes |
| --- | --- | --- | --- |
| JWT (HS256, RS256, ES256) with JWKS | Done | `KERNEL_AUTH_CONFIG` | |
| API keys | Done | `KERNEL_AUTH_CONFIG` | Hashes in a file, read again on `SIGHUP`. |
| Trusted gateway headers | Done | `KERNEL_AUTH_CONFIG` | By connection address only. |
| Bearer token | Done | `KERNEL_USER_TOKEN` | |
| Scoped admin tokens | Done | `KERNEL_ADMIN_TOKENS_FILE` | Expiry and lockout. |
| Policy file | Done | `KERNEL_POLICY_FILE` | It can only make rules stricter. |
| OIDC login pages, SAML, LDAP | Not built | | The kernel checks tokens. It does not show a login page. |

## Secrets and config

| Battery | Status | Setting | Notes |
| --- | --- | --- | --- |
| `NAME_FILE` secrets | Done | `*_FILE` | For mounted secrets. |
| YAML config in layers | Done | `-config`, `KERNEL_CONFIG` | [Config file](/operate/config/) |
| Config compiled into the binary | Done | `kernelctl build` | |
| Flags file | Done | `KERNEL_FLAGS_FILE` | |
| Kubernetes ConfigMap and Secret | Partly | | Work through the environment and `*_FILE`. No watcher. |
| Vault, AWS or GCP secret managers, etcd, Consul | Not built | | |

## Delivery to users, files, edge

| Battery | Status | Notes |
| --- | --- | --- |
| Email, SMS, push, Slack, outgoing webhooks | Not built | |
| S3, Google Cloud Storage, local disk | Not built | |
| TLS and mTLS on the admin address | Done | `KERNEL_TLS_*` |
| Unix socket to a features process | Done | Peer credentials and a secret. |
| Circuit breaker, rate limits, in-flight limit | Done | |
| gRPC over TCP, ACME certificates | Not built | |

You can leave some batteries out of the kernel binary to make it smaller: see [Config file](/operate/config/).
