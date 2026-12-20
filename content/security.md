---
title: "Secure the kernel"
weight: 3
type: docs
---


The kernel is the most trusted part of your system. It holds the database credentials, the cache and broker addresses, the secrets of the guards and the admin tokens. It can call every feature. A person who controls the kernel controls all your data. Protect it as you protect a database server.

This page tells you what to do today. Where the kernel does not protect you yet, the page says so.

## Who trusts whom

| Part | It holds | It can |
| --- | --- | --- |
| The kernel | Database credentials, the cache and broker addresses, guard and sign-in secrets, admin tokens | Read and write the data of all features, call all features, change switches and the policy |
| Your features process | Nothing from the list above | Ask the kernel to store, cache, publish and run SQL for its features. Call other features through the kernel |
| A caller (a user, a partner, a provider) | Its own credential | Call the operations that its access level, scopes and guards allow |
| An administrator | An admin token with scopes | Do what the scopes of the token allow in the admin API. The [dashboard](/dashboard/) signs in to each kernel with such a token |

Treat your features process as trusted code. A feature in it can read and write the data of all features in the same process. The features process has no database password, but through the kernel it can run SQL for its features. A process cannot use the features of another process, because the kernel checks the session of each call.

## Do these first

When the steps below are in place, set `KERNEL_ENV=production`. The kernel then refuses to start in these cases:

- TLS is off.
- The admin API shares the public port.
- `KERNEL_ADMIN_TOKEN` is set.
- A socket has no secret (`KERNEL_SOCKET_TOKEN_FILE`).
- `KERNEL_MARIADB_SQL=shared` is set.

The kernel lists every problem at once. Without this setting, nothing changes. The kernel refuses any value other than `production` or `development`. So a typo cannot turn the checks off.

1. **Use TLS.** The kernel can serve HTTPS itself. Set a certificate and a key:

   ```sh
   KERNEL_TLS_CERT=/etc/shop/tls.crt
   KERNEL_TLS_KEY=/etc/shop/tls.key
   ```

   The kernel refuses to start with only one of the two. It also refuses a key that does not match the certificate. It accepts TLS 1.2 or later. Send `SIGHUP` to load a renewed certificate. If the new files do not load, the kernel keeps the old certificate and logs the error.

   Without these settings, the kernel serves plain HTTP and logs a warning. In that case, put TLS in front of it with a reverse proxy or a load balancer.

2. **Keep the admin routes off the public network.** The admin API (`/admin/...`) and `/metrics` can have their own listener. Set an address that only your operators can reach:

   ```sh
   kernel -addr :8080 -admin-addr 127.0.0.1:9090
   ```

   You can also set `KERNEL_ADMIN_ADDR`. Then the main address serves the operations, `/healthz` and `/readyz` only. `/admin` and `/metrics` answer 404 there. The admin address serves the admin API, `/metrics` and `/healthz`, and no operations. Both addresses use the TLS settings of step 1.

   To make the admin address stricter, ask for a client certificate. Only a client with a certificate from your CA can connect to it. This is how the [dashboard](/dashboard/) reaches a kernel (mutual TLS together with an admin token):

   ```sh
   KERNEL_TLS_CLIENT_CA=/etc/shop/ops-ca.pem
   ```

   `KERNEL_TLS_CLIENT_CA` needs TLS and an admin address. `kernelctl` reads `KERNEL_CACERT` (the CA that signed the kernel certificate), `KERNEL_CLIENT_CERT` and `KERNEL_CLIENT_KEY`.

   If you use a proxy and do not use an admin address, block `/admin` and `/metrics` in the proxy. Give your operators another way in, for example a VPN or a second internal host name.

   ```nginx
   limit_req_zone $binary_remote_addr zone=admin:1m rate=5r/s;     # in the http block

   server {
       listen 443 ssl;
       server_name api.example.com;
       ssl_certificate     /etc/ssl/api.crt;
       ssl_certificate_key /etc/ssl/api.key;

       location /admin   { return 404; }
       location /metrics { return 404; }
       location /        { proxy_pass http://127.0.0.1:8080; proxy_set_header Host $host; }
   }
   ```

   > **NOTE:** Behind a proxy, the address of the connection is the address of the proxy. The `AllowIPs` guard and the `trusted_header` provider use the address of the connection. Put the IP allow-list in the proxy, or give the kernel a private address that only the proxy can reach. See [Guards](/reference/guards/).

3. **Give each person their own scoped admin token.** Use `KERNEL_ADMIN_TOKENS_FILE` with one token for each person or tool. Give each token only the scopes that it needs. Make each token with `openssl rand -hex 32`.

   Do not use `KERNEL_ADMIN_TOKEN` in production. It has all scopes and no expiry. It is deprecated. The kernel logs a warning when you set it, and it refuses a value shorter than 16 characters. The next major version will remove it. The development value `change-me-please-0123` that `kernelctl dev` uses is public.

   The kernel reads the tokens file at startup. To add or remove a token, restart the kernel.

   The kernel blocks an address for 15 minutes after 5 failed admin sign-ins in 5 minutes. Every admin request from that address then gets 429, also a request with a good token. Each failed sign-in also waits 250 ms.

   To change this, set `KERNEL_ADMIN_LOCKOUT=failures:window:block` (for example `3:1m:30m`). To turn it off, set `KERNEL_ADMIN_LOCKOUT=off`. Behind a proxy, all callers share the address of the proxy, so a block affects all of them. Use a separate admin address (step 2), and limit sign-ins in the proxy as well. A token can have an `expires` date in the tokens file.

4. **Write the audit trail where you cannot change it.** Set `KERNEL_AUDIT_LOG` and ship the file to your log system. Each admin action and each refusal is a line with the name of the token, never the token. Alert on `admin.denied`.

5. **Make the socket private.** The kernel makes its socket with mode 0600 from the first moment. The mode is never wider, not even for a short time. On Linux, the kernel accepts only a process of the same user.

   When a features process says hello, the kernel gives it a session. A session can use only the features that its process said hello for. A process cannot read the store or the cache of another process. It cannot publish for another process, or call as one of its features. A process with no session can do nothing.

   For more protection, set `KERNEL_SOCKET_TOKEN_FILE` on the kernel and on the features process (`SocketSecretFile` in `client.Config`). A process without the secret cannot say hello. On Linux, `KERNEL_SOCKET_UIDS` lists other user IDs that can connect.

   Run the kernel and the features process as the same service user. Put the sockets in a directory that only that user can enter (mode 0700), for example `/run/shop`. On systems other than Linux, there is no peer check. Use those systems for development only.

6. **Give the kernel the database rights that it needs, and no more.**

   | Storage | What to do |
   | --- | --- |
   | Postgres | Use a dedicated database and a dedicated role for the kernel. The role must be able to create roles and schemas in that database. It must not be a superuser. The kernel makes a schema and a login-less role for each feature, and runs the SQL of a feature as that role. Allow connections only from the kernel host, and use `sslmode=verify-full`. |
   | MariaDB or MySQL | The account in `MARIADB_DSN` needs `CREATE USER` and `GRANT OPTION`, so that the kernel can make one database user for each feature. The SQL of a feature runs as that user. The user has these rights on the database of the feature only: `SELECT`, `INSERT`, `UPDATE`, `DELETE` and `CREATE TEMPORARY TABLES`. Use a dedicated account that can reach only the databases of your features. `KERNEL_MARIADB_USER_HOST` limits where the feature users can connect from (the default is any host). `KERNEL_MARIADB_SQL=shared` is deprecated. |
   | MariaDB passwords | By default, the passwords of the feature users are random. The kernel stores them in plain text in the table `kernel_system.feature_users`, which no feature user can read. To avoid this, set `KERNEL_MARIADB_SECRET` (32 characters or more, or `KERNEL_MARIADB_SECRET_FILE`). The kernel then derives each password from it and stores nothing. Production mode requires it. |
   | SQLite | Keep `SQLITE_DIR` in a directory that only the service user can read. |
   | MongoDB | Turn on authentication and TLS. The kernel uses key-value only. |
   | Redis, Kafka, RabbitMQ, NATS | Turn on authentication and TLS. Allow connections only from the kernel host. The features process never connects to them. |

7. **Keep secrets out of the code and the features process.** Give the kernel its secrets from your secret manager as environment variables. Do not commit `kernel.env`. The features process does not need `DATABASE_URL`, `REDIS_URL`, broker addresses or guard secrets. Do not give them to it.

   Settings that hold a secret (`DATABASE_URL`, `REDIS_URL`, `KERNEL_ADMIN_TOKEN` and others) can come from a file. Set `NAME_FILE` in place of `NAME`. The secret of a guard can also come from `NAME_FILE`, and `SIGHUP` reads it again without a restart. To change a guard secret without downtime, use `NAME_PREVIOUS`. See [Guards](/reference/guards/).

8. **Choose strong sign-in.** Use a `jwt` provider with RS256 or ES256 and your identity provider in place of a shared HS256 secret. Make API keys with `openssl rand -hex 24` or longer. Use `trusted_header` only if no client can reach the kernel without the gateway. Use a policy file to make sensitive operations stricter without a release. See [Sign-in](/reference/sign-in/).

9. **Set limits.** `KERNEL_RATE_LIMIT`, `KERNEL_RATE_LIMIT_OPS`, `KERNEL_MAX_BODY`, `KERNEL_TIMEOUT` and `KERNEL_MAX_IN_FLIGHT` protect the kernel and your features. The HTTP server also has timeouts for slow clients. Rate limits are for one kernel process. With more than one kernel, each has its own counters.

   In production mode (`KERNEL_ENV=production`), an empty `KERNEL_RATE_LIMIT` becomes `100:200` and an empty `KERNEL_MAX_IN_FLIGHT` becomes `1000`. To have no limit, set a value to `off`.

   With `KERNEL_RATE_LIMIT_SCOPE=shared`, the kernel counts a failed Redis in `kernel_rate_backend_failures_total` and uses its own counters. To answer 503 instead, set `KERNEL_RATE_LIMIT_ON_FAILURE=closed`.

   Behind a proxy, all anonymous callers share the proxy address. To prevent this, set `KERNEL_TRUSTED_PROXIES` to the proxies. The kernel then reads the caller from `X-Forwarded-For`. It reads from the right, and only when the connection comes from a listed network. List only networks that you control. See [Run more than one instance](/operate/instances/).

10. **Close the network around the kernel.** Only the proxy needs to reach the kernel port. Only the kernel needs to reach the database, the cache and the broker. A firewall or a network policy must say so. The kernel needs no other connection to the internet, except for the JWKS address of your identity provider.

## Run the programs with few rights

For systemd, start from this unit for the kernel. Use the same `User` for the features process.

```ini
[Service]
User=shop
Group=shop
EnvironmentFile=/etc/shop/kernel.env        # mode 0600, owner shop
ExecStart=/usr/local/bin/kernel -addr 127.0.0.1:8080 -socket /run/shop/kernel.sock
RuntimeDirectory=shop
RuntimeDirectoryMode=0700
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
SystemCallFilter=@system-service
```

In a container, run as a user that is not root, use a read-only file system, drop all capabilities and set `no-new-privileges`. Put the two programs in containers that share a volume for the socket directory, and give both the same user ID.

## What the kernel does for you

- It checks every call in the same order: the feature, the operation, the switch, the access level, the scopes, the body size, the guards.
- It reads sign-in config strictly. An unknown field, a missing secret or a short secret stops the kernel at startup.
- The first sign-in provider that recognises a credential gives the only answer. A forged token cannot fall through to a weaker check.
- A guard can only refuse. A policy can only make rules stricter. A feature cannot read the credentials of a caller.
- It compares tokens and keys in constant time, and keeps only hashes of API keys.
- On Postgres, each feature has its own schema and role.
- It refuses to run a feature on an old kernel that does not enforce the checks of its operations.
- A token can have the scope `actor:assert`. A tool that acts for people, such as the dashboard, then sends `X-Admin-Actor: <person>`, and the audit log of the kernel records the person as `on_behalf_of`. A token without the scope cannot name a person, so give it only to a tool that signs its own users in.

## Known limits

These are the places where the kernel does not protect you yet. Each one has a way to reduce the risk today.

| Limit | Effect | What to do today |
| --- | --- | --- |
| Without a separate admin address, the admin routes use the public port | Anybody who reaches the port can try admin tokens | Set `-admin-addr`, or block `/admin` and `/metrics` at the proxy (step 2) |
| The peer check is for Linux and for the same user | On other systems, only the file mode protects the socket. On Linux, a process of the same user can connect. It can say hello for a feature name that is not taken, or take the name of a process that the kernel cannot reach | Use a private socket directory. Use other systems for development only |
| Rate limits and circuit breakers are for one kernel process by default | With more than one kernel, the limits add up | Set `KERNEL_RATE_LIMIT_SCOPE=shared` (needs Redis or Valkey) for rate limits. Breakers stay for one process |
| Only Postgres has a durable outbox | With `KERNEL_EVENTS=at-most-once`, a stopped process can lose an event. Without that setting, the kernel refuses a broker on other storage | Use Postgres when you cannot lose events |

## Watch for attacks

- `kernel_auth_requests_total{result="rejected"}` goes up when somebody sends bad credentials.
- The audit log has `admin.denied` for each refused admin request.
- A rise in 401 `guard_failed` on a webhook can mean that somebody tests your endpoint.
- `kernelctl ops` shows each operation with its access level, scopes, guards and policy. Read it before each release.
- `kernelctl auth check auth.yaml` checks a sign-in config as the kernel does at startup. Run it in your pipeline.

## Report a vulnerability

Do not open a public issue for a security problem. Use the **Security** tab of the repository on GitHub to report it to the maintainers in private.
