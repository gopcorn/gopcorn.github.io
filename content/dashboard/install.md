---
title: "Install"
weight: 1
type: docs
---

## Try it on your computer

You need Docker and a kernel that runs on `localhost:8080` (for example `kernelctl dev`, with the
development admin token).

```sh
git clone https://github.com/gopcorn/dashboard
cd dashboard
docker compose up --build
```

Open http://localhost:8090. Sign in as `admin` with `change-me-please-0123`. The dashboard asks you at
once for a new password. `kernels.example.yaml` lists the kernel that it watches. The compose file uses
plain HTTP and a fixed key. It is for a trial only.

## Run it for real

The dashboard is one static binary, `dashboard`, and a container image (`ghcr.io/gopcorn/dashboard`). It needs:

1. **A PostgreSQL database** of its own (`DATABASE_URL`). It creates and migrates its tables when it starts.
2. **A secret key** (`DASHBOARD_SECRET_KEY`): `openssl rand -hex 32`. It encrypts the kernel tokens in the
   database. Keep it in your secret store. If you lose it, set the kernels up again.
3. **HTTPS.** Give it a certificate (`DASHBOARD_TLS_CERT`, `DASHBOARD_TLS_KEY`), or put it behind a proxy
   that ends TLS and set an `https://` `DASHBOARD_ORIGIN`. Cookies have the `Secure` flag, and the
   dashboard refuses to start without HTTPS unless `DASHBOARD_DEV=true`.
4. **The address people open** (`DASHBOARD_ORIGIN`), for example `https://dashboard.example.com`. Passkeys
   belong to this host name.
5. **The first admin password** (`DASHBOARD_ADMIN_PASSWORD` or a file in `DASHBOARD_ADMIN_PASSWORD_FILE`). It
   is used once, when the database has no users, and it must be changed at the first sign in.
6. **The kernels** (`DASHBOARD_KERNELS_FILE`). See [Connect kernels](/dashboard/kernels/).

```sh
docker run -p 8090:8090 \
  -e DATABASE_URL=postgres://dashboard:...@db:5432/dashboard \
  -e DASHBOARD_SECRET_KEY=... \
  -e DASHBOARD_ORIGIN=https://dashboard.example.com \
  -e DASHBOARD_ADMIN_PASSWORD_FILE=/run/secrets/admin \
  -e DASHBOARD_KERNELS_FILE=/etc/dashboard/kernels.yaml \
  -v /etc/dashboard:/etc/dashboard:ro \
  ghcr.io/gopcorn/dashboard
```

Check `GET /readyz` (it answers 200 when the database works) and `GET /healthz`.

Run **one** dashboard. The database makes more possible later, but each copy would keep its own streams
and write its own history.
