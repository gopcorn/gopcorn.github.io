---
title: "Connect a kernel in production"
description: "Connect the dashboard to kernels over HTTPS with certificates, a client certificate and a scoped admin token."
weight: 4
type: docs
---

In production, the dashboard and each kernel use HTTPS and check each other with certificates.
This is mutual TLS. The dashboard also shows an admin token.
Each of the three protections works alone. Use all three.

For a trial on your computer, see [Connect a kernel on your computer](/dashboard/connect-local/).

## What you need

- Kernel **v1.7.0 or later** on each machine.
- A certificate authority (CA) that you control. This page makes one with `openssl`. You can use your own CA instead.
- A network path from the dashboard to the **admin address** of each kernel.
- A secret store for the tokens and the keys.

## Plan the addresses

| Part | Address | Who can reach it |
| --- | --- | --- |
| Public address of a kernel (`KERNEL_ADDR`) | `:8080` | Your users |
| Admin address of a kernel (`KERNEL_ADMIN_ADDR`) | `10.0.1.11:8443` | Only the dashboard |
| Address of the dashboard | `https://dashboard.example.com` | Your team |

The admin address must be different from the public address.
The client certificate applies to the admin address only.
Close the admin port to everyone except the dashboard.

## Step 1: Make the certificates

You need three certificates, all from one CA:

- A **CA** certificate. Both sides trust it.
- A **kernel** certificate for each kernel. The dashboard checks it.
- A **client** certificate for the dashboard. Each kernel checks it.

1. Make the CA. Keep `ca-key.pem` offline or in a secret store.

   ```sh
   openssl genrsa -out ca-key.pem 4096
   openssl req -x509 -new -key ca-key.pem -sha256 -days 3650 \
     -subj "/CN=gopcorn internal CA" -out ca.pem
   ```

2. Make the key and the request for the kernel `eu-1`:

   ```sh
   openssl ecparam -name prime256v1 -genkey -noout -out eu-1-key.pem
   openssl req -new -key eu-1-key.pem -subj "/CN=eu-1" -out eu-1.csr
   ```

3. Sign it. The `subjectAltName` must list the address that the dashboard uses in `url`:

   ```sh
   printf 'subjectAltName=DNS:eu-1.internal,IP:10.0.1.11\nextendedKeyUsage=serverAuth\n' > eu-1.ext
   openssl x509 -req -in eu-1.csr -CA ca.pem -CAkey ca-key.pem -CAcreateserial \
     -days 365 -sha256 -extfile eu-1.ext -out eu-1.pem
   ```

4. Make the client certificate for the dashboard:

   ```sh
   openssl ecparam -name prime256v1 -genkey -noout -out client-key.pem
   openssl req -new -key client-key.pem -subj "/CN=dashboard" -out client.csr
   printf 'extendedKeyUsage=clientAuth\n' > client.ext
   openssl x509 -req -in client.csr -CA ca.pem -CAkey ca-key.pem -CAcreateserial \
     -days 365 -sha256 -extfile client.ext -out client.pem
   ```

5. Check both certificates:

   ```sh
   openssl verify -CAfile ca.pem -purpose sslserver eu-1.pem
   openssl verify -CAfile ca.pem -purpose sslclient client.pem
   ```

   Each command must print `OK`.

> **CAUTION:** The dashboard checks the address in `url` against the `subjectAltName` of the kernel certificate. A certificate with only a `CN` does not pass. If the address is an IP address, use `IP:` in the certificate.

Repeat steps 2 and 3 for each kernel. Use one client certificate for the dashboard.
Certificates expire. Write the date in your calendar. A short life, such as 90 days, is safer.

## Step 2: Make an admin token for the dashboard

Make a token of its own for the dashboard. Do not share a token with a person or a script.
The name shows in the kernel audit log.

1. Make a long random value:

   ```sh
   openssl rand -hex 32
   ```

2. Write the token in the file `admin-tokens.json` on the kernel machine:

   ```json
   [{"name": "dashboard", "token": "<the random value>",
     "scopes": ["read", "metrics", "actor:assert", "flags:write", "policy:write"]}]
   ```

3. Set the file mode so that only the kernel user can read it:

   ```sh
   chmod 600 admin-tokens.json
   ```

The token must have the scopes `read`, `metrics` and `actor:assert`.
Add the scopes for the actions that your team needs. [Connect kernels](/dashboard/kernels/) lists them.
A token with fewer scopes limits what a person can do through the dashboard.

## Step 3: Start the kernel

Copy `eu-1.pem`, `eu-1-key.pem` and `ca.pem` to the kernel machine. Then set these variables:

```sh
KERNEL_ENV=production
KERNEL_ADDR=:8080
KERNEL_ADMIN_ADDR=10.0.1.11:8443
KERNEL_TLS_CERT=/etc/kernel/eu-1.pem
KERNEL_TLS_KEY=/etc/kernel/eu-1-key.pem
KERNEL_TLS_CLIENT_CA=/etc/kernel/ca.pem
KERNEL_ADMIN_TOKENS_FILE=/etc/kernel/admin-tokens.json
```

- `KERNEL_ENV=production` makes the kernel refuse an unsafe setup.
  For example, it refuses to start when the admin API shares the public address.
- The kernel does not read `KERNEL_ADMIN_TOKEN`. Put the tokens in `KERNEL_ADMIN_TOKENS_FILE`.
- `KERNEL_TLS_CLIENT_CA` is the CA that signed the **client** certificate of the dashboard.

To renew the kernel certificate, replace the files and send `SIGHUP` to the kernel.
The kernel loads the new pair. If the new pair does not load, the kernel keeps the old one.

## Step 4: Tell the dashboard

Copy `ca.pem`, `client.pem` and `client-key.pem` to the dashboard machine.
Put the admin token of each kernel in a file of its own.
Then write the file that `DASHBOARD_KERNELS_FILE` names:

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
```

When all kernels use the same CA and client certificate, set them once for all kernels:

```sh
DASHBOARD_KERNEL_CA=/etc/dashboard/ca.pem
DASHBOARD_CLIENT_CERT=/etc/dashboard/client.pem
DASHBOARD_CLIENT_KEY=/etc/dashboard/client-key.pem
```

A kernel with its own `ca_file` or client certificate uses its own.
Do not set `insecure_plain_http` in production. The dashboard then refuses any address that does not start with `https://`.

The dashboard reads the client certificate again at each connection.
So a renewed certificate works without a restart.

## Step 5: Serve the dashboard over HTTPS

People open the dashboard in a browser. The browser needs HTTPS too.
Passkeys and cookies with the `Secure` flag do not work over plain HTTP.

Choose one way:

- **The dashboard ends TLS.** Set `DASHBOARD_TLS_CERT` and `DASHBOARD_TLS_KEY`.
  Use a certificate from a public CA. Browsers do not trust your own CA.
- **A proxy ends TLS.** Run the dashboard behind a proxy or load balancer. Set `DASHBOARD_TRUSTED_PROXIES` to the address of the proxy.
  The proxy must pass `X-Forwarded-For` and must keep the `Host` header.

In both cases, set the address that people open:

```sh
DASHBOARD_ORIGIN=https://dashboard.example.com
```

The dashboard refuses a form from any other origin. A wrong value shows as a failed sign-in.
For the other settings, see [Install](/dashboard/install/) and [Settings and limits](/dashboard/settings/).

## Check it

1. Open the Fleet page. Each kernel must show the status **up**.
2. Open a kernel page. The version and the config must show.
3. Make a small change, for example switch a feature off and on again.
4. Open the audit log of the kernel. The entry must show your name as `on_behalf_of`.

If the name is missing, the token has no `actor:assert` scope.

## When a kernel does not connect

The Fleet page shows the reason under the kernel name.

| Reason | Cause | What to do |
| --- | --- | --- |
| `x509: certificate signed by unknown authority` | The CA in `ca_file` did not sign the kernel certificate. | Use the CA that signed the kernel certificate. |
| `x509: certificate is valid for ..., not ...` | The address in `url` is not in the `subjectAltName`. | Make a new certificate with the right `DNS:` or `IP:` entry. |
| `x509: certificate has expired` | The kernel certificate is too old. | Renew it. Send `SIGHUP` to the kernel. |
| `remote error: tls: bad certificate` | The kernel refused the client certificate. | Check that `KERNEL_TLS_CLIENT_CA` is the CA of `client.pem`. Check the date of `client.pem`. |
| `the kernel answered 401` | The token is not in the kernel file. | Use the token that the kernel file lists. |
| `the kernel answered 403 to the stream` | The token lacks a scope, or the kernel is older than v1.7.0. | Add `read`, `metrics` and `actor:assert`. Check the version. |
| `connect: connection refused` or a time-out | The port is closed, or the address is wrong. | Check the firewall and `KERNEL_ADMIN_ADDR`. |

> **NOTE:** The exact text of a TLS error comes from the Go library and can change between versions.

The dashboard tries again every few seconds. Fix the cause. You do not need to restart it.

## Keep it safe

- Keep the keys of the CA offline. Only the files `ca.pem`, `client.pem` and `client-key.pem` go to the dashboard.
- Rotate tokens and certificates on a plan. Revoke a token that a person saw.
- Keep `DASHBOARD_SECRET_KEY` in a secret store. Without it, the dashboard cannot open the stored kernel tokens.
- Run one dashboard instance.
- Use a separate database user for the dashboard, with no other databases.
