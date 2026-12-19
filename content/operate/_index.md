---
title: "Operate"
weight: 4
type: docs
---

How to set up and run the kernel in production: the config file, logs, metrics, background work (runners) and workflows.

| Page | What it tells |
| --- | --- |
| [Config file](/operate/config/) | Layers, a section for each feature, config compiled into the binary |
| [Logs](/operate/logging/) | Level, format, files and rotation |
| [Metrics](/operate/metrics/) | Prometheus, the dashboard and the alerts |
| [Runners](/operate/runners/) | Code that runs for as long as the process lives |
| [Run more than one instance](/operate/instances/) | What to share between instances, and the embedded case |
| [Load balancer examples](/operate/load-balancers/) | nginx, Envoy and Kubernetes |
| [Workflows](/operate/workflows/) | Temporal, managed by the kernel |
| [Hardening](/operate/hardening/) | What production mode refuses |
| [Releasing](/operate/releasing/) | For maintainers: the order of a release and the scripts |
| [Admin API](/operate/admin-api/) | Every admin route and the scope that it needs |
| [Batteries](/operate/batteries/) | What the kernel plugs into, and what is not built |
