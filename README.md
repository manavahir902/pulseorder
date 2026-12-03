# PulseOrder — Production DevSecOps, GitOps & FinOps Platform

A cloud-native flash-sale order processing API engineered for **zero idle compute cost (`$0` at rest)** and **high-concurrency horizontal load balancing** on multi-node Kubernetes (`kind`).

## Architecture & Toolchain
* **Application:** Python 3.12 (FastAPI + Uvicorn) + Redis 7.4 + Prometheus Instrumentation (`/metrics`, `/healthz`, `/readyz`)
* **Container Hardening:** Multi-stage `python:3.12-slim` image, runtime OS CVE patching, non-root execution (`uid 10001`), dropped Linux capabilities
* **DevSecOps CI (GitHub Actions):** Gitleaks (secret scan) → Bandit (SAST) → Pytest → Trivy (`HIGH`/`CRITICAL` CVE gate) → Immutable Git-SHA push to GHCR
* **GitOps CD:** ArgoCD automated sync & self-healing via Helm charts
* **Load Balancing & FinOps:** Ingress-NGINX L7 routing + KEDA HTTP Add-on scale-to-zero (`0` to `10` pods across worker nodes)
* **Observability:** Prometheus `ServiceMonitor` + Grafana + `k6` load testing

## Verified Load & FinOps Benchmark (`k6` + Prometheus)
* **Idle Footprint:** `0` API pods running (`0 MB` RAM / `0` vCPU consumed)
* **Peak Load:** `200` concurrent Virtual Users (`15,300` POST `/order` requests at `~255 RPS`)
* **Reliability:** `0.00%` error rate across multi-node scale-out (`kind-worker` & `kind-worker2`)
* **Peak Resource Usage:** `~250 MB` RAM and `< 0.30` vCPU cores total across all scaled pods

See [`PROJECT_PLAYBOOK.md`](./PROJECT_PLAYBOOK.md) for the complete root-cause troubleshooting log and interview walkthrough.

<img width="1257" height="493" alt="image" src="https://github.com/user-attachments/assets/ce79957f-8267-47b1-87f8-d057101267c8" />

