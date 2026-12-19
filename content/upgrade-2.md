---
title: "Upgrade to 2.0"
weight: 5
type: docs
---

Version 2.0.0 of the kernel takes two things out of the kernel and adds two things for the new
[dashboard](/dashboard/). This page lists what breaks and what to do. The page for older versions is
[Upgrade from 0.x](/upgrade/).

## What changed

| Change | What to do |
| --- | --- |
| **The dashboard is gone from the kernel.** `GET /admin/ui` and its files are removed, and the route answers 404. | Run the [dashboard](/dashboard/) instead. It is a separate service for one kernel or many. Everything that the old page did is in it, and each kernel's admin API is unchanged. |
| **The kernel says nothing about load balancers any more.** The production warning that the rate limit is counted for each instance is gone, and so is the page "Load balancer examples". The settings stay: `KERNEL_TRUSTED_PROXIES`, `KERNEL_RATE_LIMIT_SCOPE=shared`, `KERNEL_INSTANCE_ID`, the drain (`KERNEL_DRAIN_DELAY`) and `/readyz`. | Nothing. You run the balancer. [Run more than one instance](/operate/instances/) tells what the kernels need. |
| **New:** `GET /admin/stream`, a server-sent events stream with scope `read`. | Nothing. The dashboard uses it. |
| **New:** the admin scope `actor:assert` and the header `X-Admin-Actor`. A token with the scope can name the person for whom it acts, and the audit log gets `on_behalf_of`. | Give the dashboard's token this scope. |

No Go API of `sdk`, `client`, `adapters` or `proto` changed. In the `kernel` package nothing exported was removed.
`kernelctl` v1 works with a v2 kernel.

## Steps

1. Upgrade the kernel to v2.0.0 (`go get github.com/gopcorn/kernel/kernel@v2.0.0` for an embedded kernel, a new
   binary for the ready-made kernel).
2. If people used `/admin/ui`, set up the [dashboard](/dashboard/install/) and
   [connect your kernels](/dashboard/kernels/). Bookmarks of `/admin/ui` now give 404.
3. If you scraped the page or called `/admin/ui/app.js`, stop: they were never an API.
4. Your own balancer or monitoring that checked `/readyz`, `/healthz` and `/metrics` needs no change.
