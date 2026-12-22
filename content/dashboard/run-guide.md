---
title: "Run the kernel and the dashboard"
description: "Step-by-step guide to run a kernel and the dashboard, on your computer and in production."
weight: 1
type: docs
---

This page shows how to run a kernel and the dashboard together.
Part 1 is for your computer. Part 2 is for production.
Each step names the file and the value to set.

For more detail, see [Connect a kernel on your computer](/dashboard/connect-local/), [Connect a kernel in production](/dashboard/connect-production/) and [Settings and limits](/dashboard/settings/).

## How the parts connect

```
 browser ──► dashboard ──► PostgreSQL (the dashboard's own database)
                │
                │  admin address + admin token (+ TLS in production)
                ▼
             kernel ◄── your features process
```

- The **kernel** serves your operations on its public address. It serves the admin API on its admin address.
- The **dashboard** is a separate service. It reads the admin API of each kernel.
- The dashboard needs its **own PostgreSQL database**. It never uses the database of your features.

## Which file holds which value

| File | Where it lives | What it holds |
| --- | --- | --- |
| `kernel.env` | In your project (local), or `/etc/kernel/` (production) | The settings of the kernel |
| `admin-tokens.json` | `/etc/kernel/` (production only) | The admin tokens of the kernel |
| `kernels.yaml` | In the dashboard repository (local), or `/etc/dashboard/` (production) | The list of kernels that the dashboard watches |
| `dashboard.env` | `/etc/dashboard/` (production only) | The settings of the dashboard |
| `compose.yaml` | In the dashboard repository (local only) | The settings of the local dashboard and its database |

## Part 1: Run both on your computer

The local setup uses plain HTTP and a public development token.
Use it on your own computer only.

> **WARNING:** The token `change-me-please-0123` is public. Never use it on a server.

### What you need

- Go, to install `kernelctl` and `kernel`.
- Docker with Docker Compose, for the dashboard and its database.

### Step 1: Install the tools

1. Install `kernelctl`:

   ```sh
   go install github.com/gopcorn/kernel/cmd/kernelctl@latest
   ```

   Then install the `kernel` program. Follow [Install the kernel program](/getting-started/#install-the-kernel-program).

2. Check the version. It must be **1.7.0 or later**:

   ```sh
   kernelctl version
   ```

### Step 2: Make a project and start the kernel

1. Make a project:

   ```sh
   kernelctl new project github.com/gopcorn/examples/shop
   cd shop
   ```

2. Start the kernel and your features:

   ```sh
   kernelctl dev
   ```

   The kernel listens on `localhost:8080`. The admin API is on the same address.
   The admin token is `change-me-please-0123`.

3. Keep this terminal open. Open a second terminal for the next steps.

### Step 3: Check the kernel

1. Check that the kernel answers:

   ```sh
   curl -s localhost:8080/healthz
   ```

2. Check the admin token:

   ```sh
   curl -s -H "Authorization: Bearer change-me-please-0123" localhost:8080/admin/whoami
   ```

   The answer shows the token name and its scopes. The development token has all scopes.

To change a kernel setting, edit `kernel.env` in the project folder. Then restart `kernelctl dev`.
For example, set `KERNEL_ADDR=:8081` to use port 8081. Then use the new port in `kernels.yaml` in step 5.

### Step 4: Get the dashboard

```sh
git clone https://github.com/gopcorn/dashboard
cd dashboard
```

### Step 5: Tell the dashboard about the kernel

Edit the file `kernels.yaml` in the dashboard folder:

```yaml
kernels:
  - name: local
    url: http://host.docker.internal:8080
    insecure_plain_http: true
    token: change-me-please-0123
```

| Key | Value | Why |
| --- | --- | --- |
| `name` | `local` | The name that shows in the dashboard. Use letters, digits, `.`, `_` or `-`. |
| `url` | `http://host.docker.internal:8080` | The dashboard runs in a container. The name `host.docker.internal` points to your computer. |
| `insecure_plain_http` | `true` | An `http://` address needs this setting. Use it only for development. |
| `token` | `change-me-please-0123` | The admin token of the kernel. |

On Linux, add these lines under the `dashboard` service in `compose.yaml`:

```yaml
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

### Step 6: Start the dashboard

1. Start the dashboard and its database:

   ```sh
   docker compose up --build
   ```

2. Open `http://localhost:8090` in your browser. Do not use `127.0.0.1`.
3. Sign in as `admin` with the password `change-me-please-0123`.
4. Choose a new password when the dashboard asks.

The file `compose.yaml` already sets the dashboard values for a local trial. The table shows the main ones:

| Variable | Local value | Meaning |
| --- | --- | --- |
| `DASHBOARD_DEV` | `true` | Plain HTTP and cookies without the `Secure` flag |
| `DASHBOARD_ORIGIN` | `http://localhost:8090` | The address that you open in the browser |
| `DASHBOARD_SECRET_KEY` | 64 zeros | A trial value. It encrypts the stored kernel tokens |
| `DASHBOARD_ADMIN_PASSWORD` | `change-me-please-0123` | The first admin password. You must change it |
| `DASHBOARD_KERNELS_FILE` | `/etc/dashboard/kernels.yaml` | The file that lists the kernels |

### Step 7: Check the result

1. Open the Fleet page. The kernel `local` must show the status **up**.
2. Open the Features page and turn a feature off and on again.
3. Open the Audit page. Your change must show with your name.

If the status is **down**, read the reason under the kernel name.
The usual causes are a wrong port, a wrong token and the missing `insecure_plain_http` setting.

## Part 2: Run both in production

In production, every connection uses HTTPS. The dashboard and the kernel check each other with certificates.
Do each step on the machine that is named in the step.

### What you need

- One machine for each kernel, and a machine for the dashboard.
- A PostgreSQL server for the dashboard.
- A certificate authority (CA). [Connect a kernel in production](/dashboard/connect-production/) shows how to make one with `openssl`.
- A certificate from a public CA for the address that people open in their browser. You can also use a proxy that ends TLS.
- A secret store, or at least files that only the service user can read.

### Step 1: Make the certificates and tokens

Do this on a safe machine.

1. Make a CA, a certificate for each kernel, and one client certificate for the dashboard. Use the commands in [Connect a kernel in production](/dashboard/connect-production/).
2. Make one long random value for the admin token of each kernel:

   ```sh
   openssl rand -hex 32
   ```

3. Make one secret key for the dashboard:

   ```sh
   openssl rand -hex 32
   ```

   Keep this value for the life of the dashboard database. Without it, the dashboard cannot read the stored tokens.

### Step 2: Set up each kernel

Do this on each kernel machine.

1. Copy these files to `/etc/kernel/`: `ca.pem`, the kernel certificate (`eu-1.pem`) and its key (`eu-1-key.pem`).
2. Write `/etc/kernel/admin-tokens.json`. Use the token from step 1 for the dashboard:

   ```json
   [{"name": "dashboard", "token": "<the random value>",
     "scopes": ["read", "metrics", "actor:assert", "flags:write"],
     "expires": "2027-12-31"}]
   ```

   | Key | Meaning |
   | --- | --- |
   | `name` | The name in the kernel audit log. Use a name of its own for the dashboard. |
   | `token` | The secret value. It must have at least 16 characters. |
   | `scopes` | The permissions. `read`, `metrics` and `actor:assert` are required. Add scopes for the actions that your team needs. |
   | `expires` | A date after which the kernel refuses the token. Plan to renew it. |

3. Set the file mode so that only the kernel user can read the files:

   ```sh
   chmod 600 /etc/kernel/admin-tokens.json /etc/kernel/eu-1-key.pem
   ```

4. Write `/etc/kernel/kernel.env`:

   ```sh
   KERNEL_ENV=production
   KERNEL_ADDR=:8080
   KERNEL_ADMIN_ADDR=10.0.1.11:8443
   KERNEL_TLS_CERT=/etc/kernel/eu-1.pem
   KERNEL_TLS_KEY=/etc/kernel/eu-1-key.pem
   KERNEL_TLS_CLIENT_CA=/etc/kernel/ca.pem
   KERNEL_ADMIN_TOKENS_FILE=/etc/kernel/admin-tokens.json
   KERNEL_AUDIT_LOG=/var/log/kernel/audit.log
   DATABASE_URL_FILE=/run/secrets/database-url
   ```

   | Variable | Value | Meaning |
   | --- | --- | --- |
   | `KERNEL_ENV` | `production` | The kernel refuses to start with an unsafe setup, and lists every problem. |
   | `KERNEL_ADDR` | `:8080` | The public address, for your users. |
   | `KERNEL_ADMIN_ADDR` | `10.0.1.11:8443` | A private address for the admin API. The dashboard uses this address. |
   | `KERNEL_TLS_CERT`, `KERNEL_TLS_KEY` | The kernel certificate and key | The kernel serves HTTPS. |
   | `KERNEL_TLS_CLIENT_CA` | `/etc/kernel/ca.pem` | The admin address refuses a client without a certificate from this CA. |
   | `KERNEL_ADMIN_TOKENS_FILE` | `/etc/kernel/admin-tokens.json` | The admin tokens. See [Admin tokens file](/operate/admin-api/#admin-tokens-file). |
   | `KERNEL_AUDIT_LOG` | A file path | The audit log of every admin change. |
   | `DATABASE_URL_FILE` | A file that holds the database address | The storage of your features. |

   The production mode also needs a secret on the features socket and a storage setting.
   [Hardening](/operate/hardening/) lists all of them.

5. Start the kernel with this file as its environment. A systemd unit is one way:

   ```ini
   [Service]
   User=kernel
   EnvironmentFile=/etc/kernel/kernel.env
   ExecStart=/usr/local/bin/kernel
   Restart=on-failure
   ```

6. Open the admin port (`8443`) in the firewall for the dashboard machine only.

Start your features process as its own service. See [Separate process](/reference/separate-process/).

### Step 3: Check the kernel from the dashboard machine

Run this on the dashboard machine. Use the files that you copied there in step 4:

```sh
curl --cacert /etc/dashboard/ca.pem \
  --cert /etc/dashboard/client.pem --key /etc/dashboard/client-key.pem \
  -H "Authorization: Bearer <the random value>" \
  https://10.0.1.11:8443/admin/whoami
```

The answer must show the name `dashboard`. If it fails, fix this before you go on.
An error about the certificate names means that the address is not in the `subjectAltName` of the kernel certificate.

### Step 4: Set up the dashboard

Do this on the dashboard machine.

1. Make a database and a user in PostgreSQL:

   ```sql
   CREATE USER dashboard WITH PASSWORD '<a strong password>';
   CREATE DATABASE dashboard OWNER dashboard;
   ```

2. Copy these files to `/etc/dashboard/`: `ca.pem`, `client.pem` and `client-key.pem`.
3. Write the token of each kernel to its own file, for example `/run/secrets/eu-1-token`. The file holds only the token.
4. Write `/etc/dashboard/kernels.yaml`:

   ```yaml
   kernels:
     - name: eu-1
       url: https://10.0.1.11:8443
       token_file: /run/secrets/eu-1-token
       ca_file: /etc/dashboard/ca.pem
       client_cert: /etc/dashboard/client.pem
       client_key: /etc/dashboard/client-key.pem
     - name: eu-2
       url: https://10.0.1.12:8443
       token_file: /run/secrets/eu-2-token
       ca_file: /etc/dashboard/ca.pem
       client_cert: /etc/dashboard/client.pem
       client_key: /etc/dashboard/client-key.pem
   ```

   | Key | Meaning |
   | --- | --- |
   | `url` | The admin address of the kernel. It must start with `https://`. |
   | `token_file` | The file that holds the admin token. |
   | `ca_file` | The CA that signed the kernel certificate. |
   | `client_cert`, `client_key` | The certificate that the dashboard shows to the kernel. |

5. Write `/etc/dashboard/dashboard.env`:

   ```sh
   DATABASE_URL=postgres://dashboard:<password>@db.internal:5432/dashboard?sslmode=require
   DASHBOARD_SECRET_KEY_FILE=/run/secrets/dashboard-secret-key
   DASHBOARD_ORIGIN=https://dashboard.example.com
   DASHBOARD_ADDR=:8090
   DASHBOARD_ADMIN_PASSWORD_FILE=/run/secrets/dashboard-admin-password
   DASHBOARD_KERNELS_FILE=/etc/dashboard/kernels.yaml
   DASHBOARD_HISTORY_DAYS=30
   ```

   | Variable | Value | Meaning |
   | --- | --- | --- |
   | `DATABASE_URL` | The PostgreSQL address | The database of the dashboard. It makes and migrates its tables. |
   | `DASHBOARD_SECRET_KEY_FILE` | A file with the key from step 1 | Encrypts the kernel tokens in the database. |
   | `DASHBOARD_ORIGIN` | `https://dashboard.example.com` | The address that people open. A form from any other address fails. |
   | `DASHBOARD_ADMIN_PASSWORD_FILE` | A file with a first password | Used one time, when the database has no users. You must change it at the first sign-in. |
   | `DASHBOARD_KERNELS_FILE` | `/etc/dashboard/kernels.yaml` | The list of kernels. |
   | `DASHBOARD_HISTORY_DAYS` | `30` | Days of one-minute history. |

6. Choose how people reach the dashboard over HTTPS. Use one of these:

   - **The dashboard serves HTTPS.** Add `DASHBOARD_TLS_CERT` and `DASHBOARD_TLS_KEY` to `dashboard.env`. Use a certificate from a public CA.
   - **A proxy serves HTTPS.** Set `DASHBOARD_TRUSTED_PROXIES` to the address of the proxy. The proxy must pass `X-Forwarded-For`.

7. Start the dashboard:

   ```sh
   docker run -d --name dashboard -p 8090:8090 \
     --env-file /etc/dashboard/dashboard.env \
     -v /etc/dashboard:/etc/dashboard:ro \
     -v /run/secrets:/run/secrets:ro \
     ghcr.io/gopcorn/dashboard
   ```

   Do not set `DASHBOARD_DEV` in production. The dashboard then refuses to start without HTTPS.

### Step 5: Sign in and check

1. Check the health of the dashboard:

   ```sh
   curl -s https://dashboard.example.com/readyz
   ```

   The answer is 200 when the database works.

2. Open `https://dashboard.example.com`. Sign in as `admin` with the first password.
3. Choose a new password when the dashboard asks.
4. Open the Fleet page. Each kernel must show the status **up**.
5. Open a kernel page and make a small change, such as a feature off and on.
6. Open the audit log of the kernel. Your name must show as `on_behalf_of`.

If a kernel does not connect, see the table of reasons in [Connect a kernel in production](/dashboard/connect-production/).

### Step 6: Add people

1. Open the Users page. Add a user for each person.
2. Give each person a role: `viewer` reads, `operator` also makes changes, and `admin` also manages users.

See [People and sign-in](/dashboard/people/).

### Keep it running

- Renew the certificates and the tokens before they expire. Write the dates in a calendar.
- Send `SIGHUP` to the kernel to load a renewed certificate. The dashboard reads its client certificate again at each connection.
- Run one dashboard instance.
- Back up the dashboard database and the secret key.
- To add a kernel, add an item to `kernels.yaml` and restart the dashboard.
