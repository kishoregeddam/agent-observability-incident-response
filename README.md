# Production Agent Observability & Incident Response System

A production-ready observability, alerting, evaluation, and incident-response stack for an AI agentic workflow.

## Architecture & What's Included
- **OpenTelemetry Instrumentation (`src/agent.py`, `src/telemetry.py`):** Captures `agent.policy.evaluate`, `agent.memory.retrieve`, `agent.tool.call`, and `agent.model.call` as structured spans with token usage, cost, and error attributes.
- **Telemetry Pipeline (`docker-compose.yml`):** OpenTelemetry Collector → **Jaeger** (distributed traces) + **Prometheus** (metrics & alerting) + **Alertmanager** + **Grafana** (pre-provisioned dashboard).
- **Dashboard (`observability/grafana/dashboards/agent_overview.json`):** Tracks request volume, error rate, p50/p95/p99 latency, and projected hourly token cost.
- **Production Alerts (`observability/prometheus/alerts.yml`):**
  1. `AgentHighErrorRate` (> 5% error rate over 2m)
  2. `AgentHighP95Latency` (p95 latency > 3.0s)
  3. `AgentTokenCostSpike` (projected spend > $5.00/hr)
- **Incident Response Runbook (`runbooks/incident-response-regressed-agent.md`):** Step-by-step triage, trace-level isolation, containment, and recovery for false-positive policy blocks or regressed agent behavior.
- **Pre-Deployment Evaluation (`eval/pre_deploy_regression.py` & `.github/workflows/pre-deploy-eval.yml`):** Automated regression checks for policy guardrails, tool routing, latency, and cost budgets.

---

## Setup Steps

1. **Clone the repository & review environment variables:**
   ```bash
   cp .env.example .env
   ```
   *(No live credentials are committed; use IAM roles or a secret manager in production.)*

2. **Start the full observability stack:**
   ```bash
   docker compose up --build -d
   ```

3. **Verify the agent is healthy:**
   ```bash
   curl http://localhost:8000/health
   ```

4. **Run the pre-deployment regression evaluation locally:**
   ```bash
   pip install -r requirements.txt
   pytest -v eval/pre_deploy_regression.py
   ```

---

## How to View Traces & Metrics

| Tool | URL | Credentials / Notes |
| :--- | :--- | :--- |
| **Jaeger (Traces)** | `http://localhost:16686` | Select service `production-support-agent` to inspect `policy`, `memory`, `tool`, and `model` spans. |
| **Grafana (Dashboard)** | `http://localhost:3000` | Login: `admin` / `admin` → Open **Production Agent Observability Overview**. |
| **Prometheus (Metrics & Alerts)** | `http://localhost:9090` | View raw metrics or navigate to `/alerts`. |
| **Alertmanager** | `http://localhost:9093` | View active/firing alerts routed from Prometheus. |

---

## How to Trigger a Sample Alert

1. **Generate baseline traffic:**
   ```bash
   python scripts/trigger_alert.py --mode normal --count 10
   ```
2. **Trigger `AgentHighErrorRate`:**
   ```bash
   python scripts/trigger_alert.py --mode error-spike --count 15
   ```
3. **Trigger `AgentHighP95Latency`:**
   ```bash
   python scripts/trigger_alert.py --mode latency-spike --count 5
   ```
4. **Trigger `AgentTokenCostSpike`:**
   ```bash
   python scripts/trigger_alert.py --mode cost-spike --count 10
   ```

Wait ~30–60 seconds, then open **Prometheus Alerts** (`http://localhost:9090/alerts`) and **Jaeger** (`http://localhost:16686`) to inspect the firing alert and corresponding failing spans. Follow `runbooks/incident-response-regressed-agent.md` to triage and mitigate.

# Production Operations Architecture Review — Agentic System

A concise, operations-focused production architecture review for a customer-facing enterprise AI agentic system.

## Repository Contents

| Artifact | Path | Purpose |
| :--- | :--- | :--- |
| **One-Page ADR** | [`docs/ADR-001-production-operations.md`](docs/ADR-001-production-operations.md) | Observability strategy, SLIs/SLOs, cost controls, and on-call responsibilities. |
| **Tracing & Metrics Plan** | [`docs/tracing-and-metrics-plan.md`](docs/tracing-and-metrics-plan.md) | Emitted signals (spans, metrics, logs), storage backends, and production queries. |
| **Incident-Response Runbook** | [`runbooks/incident-response.md`](runbooks/incident-response.md) | Triage, isolation, mitigation, and recovery for Latency Regression, Cost Spike, and Model Drift. |
| **Rollback & Canary Plan** | [`docs/rollback-and-canary-plan.md`](docs/rollback-and-canary-plan.md) | Progressive rollout stages gated on online/offline eval scores and business KPIs. |
| **Post-Mortem Template** | [`templates/agentic-postmortem-template.md`](templates/agentic-postmortem-template.md) | Blameless incident review template tailored to agentic failure modes. |

## High-Level Operations Architecture

```mermaid
flowchart LR
    User[Client / API Gateway] --> Agent[Agent Orchestrator]
    Agent -->|Policy / Memory / Tool / LLM Spans| OTel[OTel Collector]
    Agent -->|/metrics| Prom[Prometheus / Mimir]
    OTel -->|Traces| TraceDB[Jaeger / Tempo]
    OTel -->|Structured Logs| LogDB[Loki / CloudWatch]
    Prom --> Grafana[Grafana Dashboards]
    TraceDB --> Grafana
    Prom --> AM[Alertmanager -> PagerDuty / Slack]
    CI[CI/CD + Eval Gate] -->|Canary / Rollback| Agent
```

> **Security & Privacy Note:** This repository contains no live credentials, API keys, or customer data. All production integrations use IAM roles / secret managers and PII-redacted telemetry pipelines.

