---
title: "Connect kernels"
weight: 2
type: docs
---

## What each kernel needs

1. **Version 1.7.0 or later.**
2. **An admin token for the dashboard**, with a name of its own (it shows in the audit log) and these
   scopes: `read`, `metrics` and `actor:assert`. Add the scopes of the actions that you want people to
   take: `flags:write`, `policy:write`, `events:write`, `workflows:read`, `workflows:write`, `runners:read`,
   `limits:write`, `tokens:read`, `tokens:write`, `keys:read`, `keys:write`. Or use `*`.

   ```json
   [{"name": "dashboard", "token": "<a long random value>",
     "scopes": ["read", "metrics", "actor:assert", "flags:write", "policy:write"]}]
   ```

   `actor:assert` lets the dashboard send `X-Admin-Actor: <person>` with a change. The kernel then writes
   the person as `on_behalf_of` in its audit log. Without the scope the header is ignored, and the
   audit log shows only the dashboard.
3. **The admin API on its own address, with TLS and a client certificate**:

   ```sh
   KERNEL_ADMIN_ADDR=10.0.1.11:8443
   KERNEL_TLS_CERT=/etc/kernel/tls.pem
   KERNEL_TLS_KEY=/etc/kernel/tls-key.pem
   KERNEL_TLS_CLIENT_CA=/etc/kernel/dashboard-ca.pem
   KERNEL_ADMIN_TOKENS_FILE=/etc/kernel/admin-tokens.json
   ```

## Tell the dashboard about the kernels

A YAML file, named in `DASHBOARD_KERNELS_FILE`:

```yaml
kernels:
  - name: eu-1
    url: https://10.0.1.11:8443          # the admin address of the kernel
    token_file: /run/secrets/eu-1-token  # or token: (use a file in production)
    ca_file: /etc/dashboard/ca.pem       # the CA that signed the kernel's certificate
    client_cert: /etc/dashboard/client.pem
    client_key: /etc/dashboard/client-key.pem
  - name: eu-2
    url: https://10.0.1.12:8443
    token_file: /run/secrets/eu-2-token
```

A kernel that sets no `ca_file` or client certificate uses `DASHBOARD_KERNEL_CA`, `DASHBOARD_CLIENT_CERT` and
`DASHBOARD_CLIENT_KEY`, which is easier when all kernels share a CA. A short list can also be written as
`DASHBOARD_KERNELS=eu-1=https://10.0.1.11:8443,eu-2=...` with the tokens in
`DASHBOARD_KERNEL_TOKEN_EU_1` (or `..._FILE`).

The file is the truth: at each start the dashboard makes its registry equal to it. To add or remove a
kernel, change the file and restart the dashboard.

## The secure channel

Each connection to a kernel has three protections:

- **The dashboard checks the kernel.** It validates the kernel's certificate against `ca_file`
  (TLS 1.2 or later).
- **The kernel checks the dashboard.** The dashboard shows its client certificate, and the kernel checks it
  against `KERNEL_TLS_CLIENT_CA`. Only a program with a certificate of your CA can reach the admin API.
  The dashboard reads the certificate again at each connection, so a renewed certificate works without a restart.
- **The dashboard shows an admin token** that has only the scopes that you gave it.

The tokens are stored encrypted in the database (AES-256-GCM, each bound to the name of its kernel).
The address of a kernel must start with `https://`, except when you set `insecure_plain_http: true` for a
kernel in development.

## Check it

Open the Fleet page. A kernel that does not connect shows the reason: a wrong token or scope
("the kernel answered 403 to the stream"), a certificate that does not match, or an address that is not
reachable. The dashboard tries again every few seconds.
