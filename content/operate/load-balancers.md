---
title: "Load balancer examples"
weight: 12
type: docs
---

Examples for putting a balancer in front of two or more kernels. Read
[Run more than one instance](/operate/instances/) first: the settings of the
kernel matter as much as the balancer.

What every balancer must do:

- send traffic only to instances that answer 200 on `/readyz`,
- add the address of the caller to `X-Forwarded-For` (all three below do),
- be listed in `KERNEL_TRUSTED_PROXIES`, as an address or a network. The
  address that counts is the one that the kernel sees as the source of the
  connection, which is the balancer or, in Kubernetes, the pod of the ingress
  controller,
- not be reachable by callers from a network that is also in that list.

Without `KERNEL_TRUSTED_PROXIES` the kernel never reads `X-Forwarded-For`, and
every anonymous caller counts as the balancer.

## nginx

```nginx
events {}
http {
  upstream kernel {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
  }
  server {
    listen 80;
    location / {
      proxy_pass http://kernel;
      proxy_set_header Host $host;
      proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
      proxy_next_upstream error timeout http_503;
    }
  }
}
```

`proxy_next_upstream` tries another instance when one answers 503 (draining).
The open source nginx has no active health check, so a kernel that is not ready
is found out by a failed request. Use `nginx -t` to check the file. With
`KERNEL_TRUSTED_PROXIES=10.0.0.0/8` on the kernels, the address that nginx
adds at the right of the header is the caller.

## Envoy

```yaml
static_resources:
  listeners:
    - name: public
      address: { socket_address: { address: 0.0.0.0, port_value: 8088 } }
      filter_chains:
        - filters:
            - name: envoy.filters.network.http_connection_manager
              typed_config:
                "@type": type.googleapis.com/envoy.extensions.filters.network.http_connection_manager.v3.HttpConnectionManager
                stat_prefix: kernel
                use_remote_address: true     # Envoy adds the address it saw to X-Forwarded-For
                xff_num_trusted_hops: 0
                route_config:
                  virtual_hosts:
                    - name: kernel
                      domains: ["*"]
                      routes:
                        - match: { prefix: "/" }
                          route: { cluster: kernel, timeout: 30s }
                http_filters:
                  - name: envoy.filters.http.router
                    typed_config:
                      "@type": type.googleapis.com/envoy.extensions.filters.http.router.v3.Router
  clusters:
    - name: kernel
      type: STRICT_DNS
      lb_policy: ROUND_ROBIN
      load_assignment:
        cluster_name: kernel
        endpoints:
          - lb_endpoints:
              - endpoint: { address: { socket_address: { address: kernel-1.internal, port_value: 8080 } } }
              - endpoint: { address: { socket_address: { address: kernel-2.internal, port_value: 8080 } } }
      health_checks:
        - timeout: 2s
          interval: 5s
          unhealthy_threshold: 2
          healthy_threshold: 1
          http_health_check: { path: /readyz }
```

Envoy checks `/readyz` every 5 seconds and sends no traffic to an instance
that fails twice. `use_remote_address: true` makes Envoy ignore an
`X-Forwarded-For` that the caller sent, and add the address it saw itself. List
the address of Envoy in `KERNEL_TRUSTED_PROXIES`.

## Kubernetes

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kernel
spec:
  replicas: 3
  selector:
    matchLabels: { app: kernel }
  template:
    metadata:
      labels: { app: kernel }
    spec:
      terminationGracePeriodSeconds: 40     # longer than KERNEL_DRAIN_DELAY plus the 15 s shutdown window
      containers:
        - name: kernel
          image: registry.example.com/kernel:1.5.0
          ports:
            - { name: http, containerPort: 8080 }
            - { name: admin, containerPort: 9090 }
          env:
            - name: KERNEL_ENV
              value: production
            - name: KERNEL_ADDR
              value: ":8080"
            - name: KERNEL_ADMIN_ADDR
              value: ":9090"
            - name: KERNEL_INSTANCE_ID
              valueFrom: { fieldRef: { fieldPath: metadata.name } }
            - name: KERNEL_TRUSTED_PROXIES
              value: "10.0.0.0/8"            # the pod network of the ingress controller
            - name: KERNEL_RATE_LIMIT_SCOPE
              value: shared
            - name: DATABASE_URL
              valueFrom: { secretKeyRef: { name: kernel, key: database-url } }
            - name: REDIS_URL
              valueFrom: { secretKeyRef: { name: kernel, key: redis-url } }
          readinessProbe:
            httpGet: { path: /readyz, port: http }
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet: { path: /healthz, port: http }
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: kernel
spec:
  selector: { app: kernel }
  ports:
    - { name: http, port: 80, targetPort: http }
```

- `readinessProbe` on `/readyz` is what takes a draining pod out of the Service.
  On `SIGTERM` the kernel answers 503 on `/readyz` for `KERNEL_DRAIN_DELAY`
  (5 seconds by default) before it stops accepting requests, so the endpoint list
  catches up first. Make `terminationGracePeriodSeconds` longer than that delay plus
  the 15 seconds that running requests get.
- `KERNEL_INSTANCE_ID` is the pod name, so a log line or a metric names the pod.
- Put the admin address (`KERNEL_ADMIN_ADDR`) behind its own Service that is not
  exposed outside the cluster. To change all pods at once, call each pod.
- Ingress controllers differ. Set `KERNEL_TRUSTED_PROXIES` to the network that
  the controller pods use, and check on one request that `last_from` of your admin
  token (`/admin/tokens`) shows the caller and not the controller.

## How these were tested

| Example | What was done |
| --- | --- |
| nginx | Run in front of two real kernels (`KERNEL_INSTANCE_ID` k1 and k2). Requests alternated between them. A request with `X-Forwarded-For: 6.6.6.6` was recorded with the address that nginx saw, not 6.6.6.6, and with `KERNEL_TRUSTED_PROXIES` that did not include nginx, the header was not read at all. One mistake was found on the way: a list that also held the network of the caller (`192.168.0.0/16`, which held nginx and the caller) made the kernel accept `6.6.6.6`, because every address to its right was trusted. List the balancers only The file given here is the one that ran, with the addresses of the upstreams changed |
| Envoy | `envoy --mode validate` reports the file as OK. It was not run in front of a kernel |
| Kubernetes | The YAML is valid (a Deployment and a Service), and it was not applied to a cluster |
