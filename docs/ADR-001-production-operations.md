# ADR-001: Production Operations Architecture for the Agentic System

**Status:** Accepted | **Date:** 2026-12-07 | **Owner:** AI Platform & SRE

---

## 1. Context
Our production agent executes multi-step workflows (policy guardrails, memory retrieval, tool calls, and LLM inference). Unlike stateless microservices, agentic systems fail non-deterministically—through silent quality regressions, runaway token loops, and upstream tool/model drift. We need a unified operations architecture that guarantees reliability, cost predictability, and rapid incident recovery.

## 2. Decision

### Observability Strategy
- **OpenTelemetry-first instrumentation:** Every request emits a root trace (`agent.workflow.execute`) with child spans for `policy.evaluate`, `memory.retrieve`, `tool.call`, and `model.call`.
- **Three-pillar correlation:** Traces (Tempo/Jaeger), metrics (Prometheus/Mimir), and PII-redacted structured logs (Loki/CloudWatch) are correlated via `trace_id`, `request_id`, and `agent_version`.
- **Sampling:** 100% tail-based sampling on errors, latency breaches (> 3s), policy blocks, and high-cost turns; 10% head-based sampling on nominal traffic.

### Service Level Indicators (SLIs) & Objectives (SLOs)
| Dimension | SLI | 30-Day SLO Target | Error Budget Policy |
| :--- | :--- | :--- | :--- |
| **Availability** | `% of non-5xx / non-timeout agent completions` | **99.5%** | Freeze feature deploys if > 50% budget burned in 7 days |
| **Latency** | `p95 end-to-end request duration` | **<= 3.0s** | Page on-call if p95 > 3.5s for 5m |
| **Quality / Accuracy** | `Online LLM-as-judge groundedness & task success` | **>= 92%** | Halt canary & roll back if < 88% |
| **Safety / Policy** | `False-positive block rate on benign traffic` | **< 1.0%** | Switch offending rule to shadow mode |
| **Cost Efficiency** | `Average token cost per resolved session` | **<= $0.025** | Trigger hard cap / circuit breaker on spike |

### Cost Controls
- **Hard Execution Guards:** Max 6 tool iterations per turn, max 4,096 output tokens, and 25s hard workflow timeout.
- **Model Routing:** Route simple classification/FAQ turns to small/fast models; escalate to frontier models only on high-complexity intents.
- **Budget Circuit Breakers:** Per-tenant token rate limits, semantic response caching for repeat queries, and automated spend alerts at 70% (Slack) and 90% (PagerDuty) of daily budget.

### On-Call Responsibilities
- **Primary On-Call (AI Platform / SRE):** 24/7 rotation; 15-minute SLA to acknowledge SEV-1/SEV-2 pages, execute runbooks, and authorize rollbacks or kill-switches.
- **Secondary On-Call (ML / Agent Engineering):** Escalation point for prompt regressions, model drift, and evaluation suite updates.
- **Change Management:** No prompt, tool schema, or model version change ships without passing the automated pre-deploy regression suite and canary gate.

## 3. Consequences
- **Positive:** Sub-5-minute root-cause isolation across model, tool, memory, and policy layers; bounded worst-case token spend.
- **Trade-offs:** ~2–4% telemetry overhead and mandatory CI/canary lead time before full production rollout.
