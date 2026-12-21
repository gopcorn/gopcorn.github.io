---
title: "Features and operations"
description: "Switch features on and off on the Features page, and read and switch operations on the Operations pages."
weight: 10
type: docs
---

> **NOTE:** This page describes the dashboard release that has the new look.

The Features page shows each feature on each kernel and lets you change it. The Operations pages show each operation of one kernel, with its checks and its numbers. A viewer sees all the facts. Only an operator or an admin sees the controls. See [People and sign-in](/dashboard/people/).

## The Features page

![The Features page with a table of three features on two kernels, and the side panel of the feature orders.](/images/dashboard/features-panel.jpg)

*The Features page of an admin, with the panel of the feature `orders` open.*

### The table

The table **All features** has one row for each feature and one column for each kernel. If a kernel is not up, its column head shows its status. The table changes once a second.

Each cell shows these items:

- `on` or `off`.
- The state of the circuit when it is not closed, for example **circuit open**.
- The number of tenant switches, if the feature has some on that kernel.
- A bar and a text for the rollout, for example "50 % of callers" or "All callers". The cell shows the rollout only when the feature is on and the kernel told its rollout.
- The calls a second, and the server errors a second when there are some.

A dash means that the kernel does not have the feature.

The live stream of a kernel tells only whether a feature is on and the state of its circuit. The rollout and the tenant switches come from `GET /admin/features`. The dashboard asks each kernel for it at most once in 10 seconds, for all people who look at the page.

### The side panel

To open the panel of a feature, select its name in the table. The panel asks the kernels for their features and their limits at that moment. Select **Close** to close the panel.

The panel has these parts:

| Part | What it does |
| --- | --- |
| Kernels | A box for each kernel that has the feature, with its state. The panel ticks all boxes when it opens. Use **Tick all** and **Tick none** to change all boxes. |
| Global switch | **Turn on** and **Turn off**. The switch applies to all callers, except tenants that have their own switch. |
| Rollout | The buttons **0 %**, **10 %**, **50 %** and **100 %**, and a field for another share from 0 to 100. The same callers always get the same answer. |
| Tenant switches | The tenants that have their own switch, and the kernels where it is on or off. Type a tenant name, then select **Turn on for tenant**, **Turn off for tenant** or **Use the global switch for tenant**. |
| Circuit | The state of the circuit on each kernel. |
| Limits | The timeout, the limit of calls in flight and the rate limits of each kernel, with the rules for the operations of this feature. |

The switch of a tenant beats the global switch, in both directions.

### Turn a feature off

Each change goes to every kernel that you tick, at the same moment.

1. Select the feature in the table.
2. In **Kernels**, tick the kernels that must get the change.
3. Select **Turn off**.
4. Read the text in the box. Callers of the feature on the ticked kernels get an error until you turn it on again.
5. Select **Confirm turn off**.

**Turn on** and the rollout buttons do not ask you to confirm.

### The result of a change

After a change, the page shows a card with the change in words, for example "Turn off orders". The card has these parts:

- A banner that tells how many kernels accepted the change, for example "1 of 2 kernels accepted the change".
- A card for each kernel, with **done** or **failed**, the status of the answer and the time in milliseconds.
- The error of a kernel that failed, and the answer of a kernel that accepted the change.

A kernel that failed did not change. Fix the cause, then send the change again to that kernel only. The kernels that got the change stay ticked in the panel.

### What the panel cannot do

- **Reset a circuit.** The kernel has no admin call to reset a circuit. An open circuit closes by itself when calls work again.
- **Change the limits.** The panel only shows the limits. The limits apply to the whole kernel. An admin changes them on the Actions page.

## The Operations pages

![The Operations page for the kernel eu-1, with ten operations, their access level, their state and their numbers.](/images/dashboard/operations-list.jpg)

*The list of the operations of one kernel, sorted by name.*

The Operations pages read the kernels when you open them. They do not use the database. The dashboard keeps each answer of a kernel for a short time, from 10 to 60 seconds.

### The list

The list shows the operations of one kernel. If you choose no kernel, the page shows the first connected kernel.

| Column | What it shows |
| --- | --- |
| Operation | The name `feature.op`, with a link to the page of the operation. |
| Access | The access level after the policy file. **by policy** means that the policy file raised it. |
| State | `on` or `off`, and **feature off** when the feature is off. |
| Calls | The calls since the kernel started. |
| Error rate | The share of calls with status 400 or more, with a bar. |
| p50, p95 | The upper bound of the latency bucket of the percentile. |
| Slowest | The longest call since the kernel started. |
| Mean | All the call time, divided by the calls. |

To sort the list, select the head of **Operation**, **Calls**, **Error rate**, **p95** or **Slowest**. Select it again to turn the order round.

To filter the list, choose a kernel or a feature, or type in **Search**, and then select **Show**. The search looks in the name, the access level, the scopes and the guards of each operation. Select **Clear the filter** to show all operations again.

The table reads the kernel again every 10 seconds. A line under the table counts the calls to a name that is not an operation of the kernel. The table does not show these calls.

### The page of one operation

![The page of the operation shop.buy on eu-1, with the switch, six tiles, the comparison of two kernels and the responses by status.](/images/dashboard/operation-page.jpg)

*The page of one operation. The parts under the header read the kernel again every 10 seconds.*

The header shows the name, the access level and the state of the operation, the kernel and the feature with its version. An operator or an admin sees the switch:

- **Turn off** opens a box. Callers of the operation on this kernel then get the error `503 operation_off`. Select **Confirm turn off** to send the change.
- **Turn on** sends the change at once.

The change goes to this kernel only, with your name.

The page has these parts:

| Part | What it shows |
| --- | --- |
| Tiles | Calls, error rate, p50, p95, slowest and mean, since the kernel started. |
| Compare kernels | The same operation on each kernel that has it: the switch, the calls, the error rate, p95 and the slowest call. A line names the kernels that do not have the operation. |
| Responses by status | The calls for each status, with a bar and a share. Under it, the error codes. |
| Refused by the kernel | The counts of the codes that the checks of the kernel give, with the name of the check. |
| Checks | The access level, the scopes, the policy rule and the guards. Also the headers, the fields, the rate limit, the timeout and the state of the feature. |
| Who calls it | The other features that call this operation, with their calls, errors and mean time. |
| Latest failures | The newest calls of this operation with status 500 or more. |

### Where each number comes from

| Part | Admin route of the kernel |
| --- | --- |
| The list, the tiles, Responses by status, Refused by the kernel | `GET /admin/metrics` and `GET /admin/catalog` |
| Compare kernels | `GET /admin/catalog` and `GET /admin/metrics` of each kernel |
| Checks | `GET /admin/catalog`, `GET /admin/policy`, `GET /admin/limits` and `GET /admin/features` |
| Who calls it | `GET /admin/calls` |
| Latest failures | `GET /admin/failures`, with at most 20 calls |

The numbers of these pages are totals since the kernel started. They are not the minutes of the Metrics page. The error rate here counts all calls with status 400 or more. The Metrics page counts only status 500 or more. If the kernel answers 403 to `GET /admin/metrics`, the page tells you that the token of the dashboard needs the scope `metrics`.

### How to read p50 and p95

The kernel puts each call in a time bucket. The bucket bounds are 1, 5, 10, 25, 50, 100, 250 and 500 ms, and 1, 2.5, 5 and 10 s. The kernel gives the top of the bucket of the percentile. The table shows **≤ 50 ms** and a tile shows **up to 50 ms**. Both mean that the percentile is in the bucket that ends at 50 ms.

The text **over 5 s** means that the percentile is in the bucket from 5 s to 10 s, or above 10 s. The times include the checks of the kernel and the calls to other features.

### What the kernel does not tell

- **The call chain by operation.** The kernel records the feature that makes a call, not the operation that makes it. **Who calls it** counts only the calls from other features, not the calls from outside.
- **A list of refused calls.** The kernel keeps counts of the codes, not the refused calls. A handler can return the same code as a check, and the kernel cannot tell the two apart. The kernel does not count `503 overloaded`, which it gives when too many calls are in flight.
- **The body size limit.** No admin route tells it.
- **All failures of a busy kernel.** The kernel keeps the last 200 failures of all its operations, unless it sets another number. So a busy operation can push out the failures of this one.
