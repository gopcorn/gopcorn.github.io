---
title: "Dashboard"
weight: 5
type: docs
---

The dashboard is a web page that shows every kernel of your service in one place, live, and lets people
change them. It is a separate Go service in its own repository,
[github.com/gopcorn/dashboard](https://github.com/gopcorn/dashboard). It needs kernel **v1.7.0 or
later**. Before v1.7.0 the kernel served a dashboard of its own at `/admin/ui`. That page is gone: see
[Upgrade to 1.7](/upgrade-1-7/).

| What you see | Where |
| --- | --- |
| Every kernel: status, version, config, calls and errors a second, requests in flight, alerts, a chart. Kernels that run a different version or config than the others are marked | Fleet |
| Each feature on each kernel: switch, circuit, rates | Features, and a page for each kernel |
| Failed calls, audit events and log lines of all kernels, as they happen. An operator or an admin sees the log lines. | Logs |
| The admin data of every kernel side by side: version, calls, events, storage, security, tokens, keys, limits, workflows | Kernel data |
| Alerts of all kernels, with silences | Alerts |
| History of the numbers: 1 second detail for an hour, 1 minute detail for 30 days | History |
| What people did in the dashboard | Audit |

A change goes to the kernels that you tick, at the same moment. A change is, for example, a feature on or off, a rollout, an operation, the log level or a revoked token. You see the answer of each kernel. Each kernel writes your
name in its own audit log.

| Page | What it tells |
| --- | --- |
| [Run the kernel and the dashboard](/dashboard/run-guide/) | Step by step, on your computer and in production, with every value and file |
| [Install](/dashboard/install/) | Run it with Docker, and what it needs |
| [Connect a kernel on your computer](/dashboard/connect-local/) | Plain HTTP and the development token, for a trial |
| [Connect a kernel in production](/dashboard/connect-production/) | HTTPS, certificates, a client certificate and a scoped token |
| [Connect kernels](/dashboard/kernels/) | The token that each kernel needs, and the secure channel (mutual TLS) |
| [People and sign-in](/dashboard/people/) | Passwords, passkeys, roles, the first admin, a lost password |
| [Settings and limits](/dashboard/settings/) | Every setting, how live updates work, what is stored |
| [Pages and look](/dashboard/look/) | The left rail, the live numbers, the theme and the row density |

## How it works

```
 browser  ──HTML over HTTPS, updates over server-sent events──►  dashboard  ──PostgreSQL──►  users, sessions, history
                                                                    │
                      mutual TLS + an admin token for each kernel   │
                    ┌───────────────┬───────────────────────────────┘
                    ▼               ▼
                kernel A         kernel B   ...   (admin address)
```

- Each kernel keeps a stream open to the dashboard (`GET /admin/stream`). It sends the totals of each
  feature once a second. It also sends each audit event and each failed call as it happens.
- The dashboard renders HTML on the server and sends it to the browser over a second stream. So the
  pages change without a reload and without a framework in the browser.
- Users, sessions, passkeys, the kernel registry (with the tokens encrypted), the dashboard's audit
  log, silences and the history are in the dashboard's own PostgreSQL database.

The kernel itself does not balance load. See [Run more than one instance](/operate/instances/).
