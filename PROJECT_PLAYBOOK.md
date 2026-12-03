# PulseOrder: Production DevSecOps, GitOps & FinOps Capstone

## 1. Resume-Ready Bullet Points
* **Architected an end-to-end DevSecOps & GitOps platform** on a multi-node Kubernetes (`kind`) cluster using **GitHub Actions, ArgoCD, Helm, Ingress-NGINX, KEDA, and Prometheus/Grafana**.
* **Enforced automated shift-left security gates** in CI with **Gitleaks** (secret detection), **Bandit** (SAST), **Pytest**, and **Trivy** (blocking `HIGH`/`CRITICAL` OS & Python CVEs before immutable Git-SHA image pushes to **GHCR**).
* **Engineered FinOps scale-to-zero autoscaling** using **KEDA HTTP Add-on** and tight resource quotas (`50m` CPU / `64Mi` RAM per pod), cutting idle compute cost to **$0** while bursting to 10 load-balanced pods across worker nodes during traffic spikes.
* **Built full-stack observability** with custom FastAPI Prometheus instrumentation, `ServiceMonitor` scraping, and **k6** flash-sale load tests measuring requests per vCPU-second and p95 latency.

---

## 2. Architecture & Tech Stack
* **Application:** Python 3.12 (FastAPI + Uvicorn) + Redis 7.4 (in-memory atomic counters) + `prometheus-fastapi-instrumentator`.
* **Container Hardening:** Multi-stage `python:3.12-slim` build, runtime OS security patching (`apt-get upgrade`), non-root execution (`uid 10001`), dropped Linux capabilities (`drop: ["ALL"]`), `RuntimeDefault` seccomp profile.
* **Traffic & Load Balancing:** `Host: pulseorder.local` -> **Ingress-NGINX** (L7 Reverse Proxy on host port 80) -> **KEDA HTTP Interceptor** (queues cold-start traffic while waking pods from `0 -> 1`) -> **Kubernetes ClusterIP Service** -> Pods spread across `kind-worker` and `kind-worker2` via `topologySpreadConstraints`.
* **CI/CD & GitOps:** GitHub Actions (CI) builds & scans image -> pushes `ghcr.io/manavahir902/pulseorder:<git-sha>` -> **ArgoCD** auto-syncs & self-heals Helm manifests into the `pulseorder` namespace.

---

## 3. Real-World Problems & Solutions Log (Interview Stories)

### Issue 1: Host Port Binding Collision During Multi-Node Cluster Creation
* **Symptom:** `kind create cluster` failed with `failed to bind host port 0.0.0.0:80/tcp: address already in use`.
* **Root Cause:** Host `nginx` held port `80` and `pihole-FTL` held port `443`.
* **Resolution:** Diagnosed listening sockets via `sudo ss -tlnp`, stopped host `nginx` to free port `80`, and remapped `kind`'s secondary `extraPortMappings` to host port `8443` so local DNS (`pihole-FTL`) remained unaffected.

### Issue 2: Kubernetes CRD 262 KB Annotation Size Overflow
* **Symptom:** `kubectl apply` failed on ArgoCD's `applicationsets.argoproj.io` CRD with `metadata.annotations: Too long: may not be more than 262144 bytes`.
* **Root Cause:** Client-side `kubectl apply` serializes the entire manifest into `kubectl.kubernetes.io/last-applied-configuration`, exceeding etcd's 256 KB annotation limit.
* **Resolution:** Applied manifests using `kubectl apply --server-side --force-conflicts`, delegating field-management tracking to the Kubernetes API server.

### Issue 3: CI Test Runner Module Resolution Failure
* **Symptom:** `pytest` failed during collection with `ModuleNotFoundError: No module named 'app'`.
* **Root Cause:** Running `pytest` directly omitted the repository root from `sys.path`.
* **Resolution:** Added `app/__init__.py` and updated the CI runner to invoke `python -m pytest -v`.

### Issue 4: Trivy Security Gate Blocking Vulnerable Base OS & Python Packages
* **Symptom:** `build-scan-push` failed intentionally at the Trivy gate due to 1 `HIGH` OS CVE (`libzstd1` `CVE-2026-124851`) and 3 `HIGH` Python CVEs in `starlette 0.41.3`.
* **Root Cause:** Base `python:3.12-slim` image shipped with an unpatched `libzstd1` package, and pinned `fastapi==0.115.6` resolved an outdated `starlette` version.
* **Resolution:** Bumped `fastapi>=0.135.0` and `starlette>=1.3.1` in `requirements.txt`, and added `apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*` in the `Dockerfile` runtime stage, achieving `0` HIGH/CRITICAL CVEs.

### Issue 5: GHCR Registry Push Denied (`403 Forbidden`)
* **Symptom:** `docker push ghcr.io/...` failed with `error from registry: denied` despite `packages: write` in the workflow YAML.
* **Root Cause:** Repository-level GitHub Actions workflow permissions defaulted to read-only `GITHUB_TOKEN`.
* **Resolution:** Enabled **Read and write permissions** under `Settings -> Actions -> General -> Workflow permissions` and re-ran the failed job.

---

## 4. Live Demo & Verification Commands
* **Check ArgoCD Sync:** `kubectl get applications -n argocd`
* **Verify Scale-to-Zero Idle State:** `kubectl get pods -n pulseorder` (`pulseorder-api` shows `0` pods when idle)
* **Test Cold-Start & Load Balancing:** `for i in {1..6}; do curl -s -H "Host: pulseorder.local" http://localhost/whoami; echo; done`
* **Run Flash-Sale Spike (`k6`):** `docker run --rm -i --network host grafana/k6 run - < loadtest.js`
* **PromQL Throughput (RPS):** `sum(rate(http_requests_total{namespace="pulseorder"}[1m]))`
* **PromQL CPU Cores Used:** `sum(rate(container_cpu_usage_seconds_total{namespace="pulseorder", container="api"}[1m]))`

### Issue 6: TCP Connection Reset by Peer (`hostPort` Node Mismatch)
* **Symptom:** `curl -v` and `k6` connected to `127.0.0.1:80` and immediately failed with `Recv failure: Connection reset by peer` (`0 B` received), even though ArgoCD showed `Synced / Healthy` and `HTTPScaledObject` was `Ready`.
* **Root Cause:** `kubectl get pods -n ingress-nginx -o wide` revealed `ingress-nginx-controller` was scheduled on `kind-worker`, whereas `kind-cluster.yaml` only mapped host port `80` (`extraPortMappings`) to `kind-control-plane`. Traffic entering `kind-control-plane:80` hit a closed port and returned an immediate TCP `RST`.
* **Resolution:** Pinned `ingress-nginx-controller` to `kubernetes.io/hostname: kind-control-plane` via `kubectl patch deployment` and recycled the pod, immediately restoring L7 Ingress routing.

### Issue 7: High Scale-from-Zero Cold-Start Latency (~7s)
* **Symptom:** Requests hitting a scaled-to-zero deployment (`X-Keda-Http-Cold-Start: true`) took ~7 seconds before returning `200 OK`, and `scaledownPeriod: 30` caused frequent scale-down thrashing.
* **Root Cause:** Default `readinessProbe` (`initialDelaySeconds: 2`, `periodSeconds: 5`) delayed pod readiness marking long after Uvicorn booted, while a tight `250m` CPU limit throttled Python startup imports.
* **Resolution:** Tuned `readinessProbe` to `initialDelaySeconds: 0` and `periodSeconds: 1`, raised burst CPU limit to `500m` (keeping reserved FinOps `requests` at `50m`), and increased `scaledownPeriod` to `300s`, cutting cold-start latency to ~1s while preserving `$0` idle compute.

### Issue 8: 30s–70s Request Stall from `ExternalName` Ingress Service & ArgoCD Replica Drift
* **Symptom:** `curl` requests stalled for 32s–70s before returning `200 OK`, and ArgoCD syncs rotated ReplicaSets mid-test.
* **Root Cause:** (1) Kubernetes `Service` type `ExternalName` forces Ingress-NGINX to bypass native Endpoint IP routing and perform repeated external DNS lookups, causing CoreDNS timeouts inside `kind`. (2) Hardcoding `replicas: 0` in the Deployment manifest caused ArgoCD to fight KEDA's autoscaler during GitOps syncs.
* **Resolution:** Removed the static `replicas` field from `app.yaml` so KEDA retains sole ownership of scaling, and replaced the `ExternalName` service with a headless `Service` + `Endpoints` mapping directly to `keda-add-ons-http-interceptor-proxy`'s ClusterIP, dropping warm response latency to `< 15ms`.

### Issue 9: Tail Latency (`p95: 943ms`) Under Sudden 200-VU Flash-Sale Spike
* **Symptom:** During a 60-second `k6` load spike (0 -> 200 VUs), `15,300` requests completed at `255 RPS` with `0.00%` failure rate, but `p(95)` latency reached `943ms` while pods #2 and #3 were warming up.
* **Root Cause:** `HTTPScaledObject` evaluated `requestRate` over a `1m` rolling window with `targetValue: 50`, delaying scale-out until the single initial pod was saturated.
* **Resolution:** Tightened `requestRate` evaluation window from `1m` to `15s` and lowered `targetValue` to `25`, triggering earlier horizontal scale-out across `kind-worker` and `kind-worker2` while retaining `minReplicas: 0` idle cost.

---

## 5. Verified Benchmark Proof (`k6` + Prometheus)
* **Peak Concurrency:** 200 Virtual Users (VUs)
* **Total Requests Served:** 15,300 POST `/order/sku-101` writes to Redis
* **Throughput:** ~255 Requests/sec
* **Error Rate:** `0.00%` (0 dropped requests during scale-out)
* **Pod Footprint:** `50m` CPU / `64Mi` RAM reserved per pod (`0` pods at rest = `$0` idle compute)
