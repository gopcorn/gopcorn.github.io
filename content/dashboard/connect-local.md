---
title: "Connect a kernel on your computer"
description: "Start a kernel and the dashboard on your computer, with plain HTTP, and connect them."
weight: 3
type: docs
---

Use this page to try the dashboard on your computer.
The connection uses plain HTTP and a fixed token.
Do not use these settings in production.
For production, see [Connect a kernel in production](/dashboard/connect-production/).

> **WARNING:** Plain HTTP sends the admin token without encryption. Use it only on your own computer.

## What you need

- Docker, with Docker Compose.
- Kernel **v1.7.0 or later**. Use `kernelctl dev` or a kernel that you built.
- The `dashboard` repository on your computer.

## Start a kernel

1. Start the kernel in development mode. It listens on `localhost:8080`.
2. Check that it answers:

   ```sh
   curl -s http://localhost:8080/healthz
   ```

3. Check that the development admin token works:

   ```sh
   curl -s -H "Authorization: Bearer change-me-please-0123" http://localhost:8080/admin/whoami
   ```

The token `change-me-please-0123` is public. The command `kernelctl dev` writes it in a temporary admin tokens file.
The Security page of a kernel marks this token as a risk. Never use it in production.

## Start the dashboard

1. Clone the repository:

   ```sh
   git clone https://github.com/gopcorn/dashboard
   cd dashboard
   ```

2. Start the dashboard and its database:

   ```sh
   docker compose up --build
   ```

3. Open `http://localhost:8090` in your browser. Do not use `127.0.0.1`.
4. Sign in as `admin` with the password `change-me-please-0123`.
5. Choose a new password when the dashboard asks for one.

The dashboard refuses a form from an address that is not `DASHBOARD_ORIGIN`.
The compose file sets this value to `http://localhost:8090`. So the host name in your browser must be `localhost`.

## Tell the dashboard about the kernel

The file `kernels.yaml` in the repository lists the kernels that the dashboard watches.
The compose file mounts it into the container.

```yaml
kernels:
  - name: local
    url: http://host.docker.internal:8080
    insecure_plain_http: true   # development only
    token: change-me-please-0123
```

The dashboard runs in a container. So `localhost` in the address points to the container, not to your computer.
The name `host.docker.internal` points to your computer.

- **Docker Desktop (macOS and Windows):** the name works without a change.
- **Linux:** add these lines to the `dashboard` service in `compose.yaml`:

  ```yaml
      extra_hosts:
        - "host.docker.internal:host-gateway"
  ```

An `http://` address needs the setting `insecure_plain_http: true`.
Without it, the dashboard refuses to start.
The variable `DASHBOARD_KERNELS` cannot set it. Use the file for an `http://` kernel.

To add a second kernel, add another item to the list and restart the dashboard.
The names must be different. Use a different port for each kernel.

## Check the connection

1. Open the Fleet page.
2. Find the row with the name `local`. The status must be **up**.

If the status is **down**, read the reason under the name. The table shows the usual reasons.

| Reason on the page | What to do |
| --- | --- |
| `connect: connection refused` | Start the kernel. Check the port in `url`. |
| `the kernel answered 401` | The token is wrong. Use the token that the kernel accepts. |
| `the kernel answered 403 to the stream` | The token has no scope `read`, `metrics` or `actor:assert`. |
| `the address must start with https://` | Set `insecure_plain_http: true` for this kernel. |

The dashboard tries again every few seconds. You do not need to restart it after you fix the kernel.

## Look around

1. Open the Fleet page. Each row is one kernel. The numbers change every second.
2. Select the kernel name. The kernel page shows its features and its latest failed calls.
3. Open the Features page. Choose a feature, tick the kernels and turn the feature off.
4. Send a call to the feature. The kernel answers with an error, and the Failures page shows it.
5. Turn the feature on again.
6. Open the History page. The charts show the calls and errors of the last hour.
7. Open the Audit page. It shows each change with your name.

An operator or an admin can make changes. A viewer can only look.
The first user is an admin. See [People and sign-in](/dashboard/people/) to add more users.

## Run the dashboard without Docker

You can run the binary on your computer. Then `localhost` works in the kernel address.

1. Start PostgreSQL. The command `make db` starts one on port 55432.
2. Write the file `kernels.local.yaml`:

   ```yaml
   kernels:
     - name: local
       url: http://localhost:8080
       insecure_plain_http: true
       token: change-me-please-0123
   ```

3. Set the variables:

   ```sh
   export DATABASE_URL=postgres://postgres:dash@localhost:55432/dashboard
   export DASHBOARD_SECRET_KEY=$(openssl rand -hex 32)
   export DASHBOARD_DEV=true
   export DASHBOARD_ORIGIN=http://localhost:8090
   export DASHBOARD_ADMIN_PASSWORD=change-me-please-0123
   export DASHBOARD_KERNELS_FILE=kernels.local.yaml
   ```

4. Build and start it:

   ```sh
   make build
   ./bin/dashboard
   ```

> **NOTE:** Keep `DASHBOARD_SECRET_KEY` for the life of the database. Without it, the dashboard cannot open the stored kernel tokens.
