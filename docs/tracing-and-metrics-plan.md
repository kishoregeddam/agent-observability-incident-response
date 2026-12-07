# Tracing & Metrics Plan

## 1. Signals Emitted

### OpenTelemetry Trace Spans
| Span Name | Key Attributes | Purpose |
| :--- | :--- | :--- |
| `agent.workflow.execute` | `agent.version`, `tenant.id`, `session.id`, `agent.total_cost_usd` | End-to-end request lifecycle & outcome |
| `agent.policy.evaluate` | `policy.decision` (`ALLOW`/`BLOCK`), `policy.rule_id`, `policy.mode` | Input/output guardrail latency & false-positive tracking |
| `agent.memory.retrieve` | `memory.backend`, `memory.top_k`, `memory.hit_count`, `memory.avg_score` | Retrieval quality & vector store latency |
| `agent.tool.call` | `tool.name`, `tool.status_code`, `tool.retry_count` | External API reliability & schema errors |
| `agent.model.call` | `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cost_usd`, `gen_ai.finish_reason` | LLM latency, token consumption, and cost attribution |

### Prometheus Metrics
- `agent_requests_total{status, policy_decision, agent_version}` *(Counter)* — Request volume and error/block counts.
- `agent_request_latency_seconds_bucket{agent_version}` *(Histogram)* — End-to-end latency percentiles.
- `agent_span_latency_seconds_bucket{span_type}` *(Histogram)* — Component-level latency (`policy`, `memory`, `tool`, `model`).
- `agent_tokens_total{model, token_type}` *(Counter)* — Input/output token volume.
- `agent_token_cost_usd_total{model, tenant_tier}` *(Counter)* — Cumulative USD spend.
- `agent_eval_score_gauge{metric_name, agent_version}` *(Gauge)* — Online sampled evaluation scores (groundedness, correctness).

## 2. Where Signals Land
- **Traces:** Agent SDK → OTLP/gRPC → OpenTelemetry Collector (PII redaction + tail sampling) → **Grafana Tempo / Jaeger** (14-day hot retention).
- **Metrics:** Agent `/metrics` → **Prometheus / Grafana Mimir** (30-day high-res, 1-year downsampled).
- **Structured Logs:** JSON stdout → Fluent Bit → **Grafana Loki / CloudWatch Logs** (30-day retention, zero raw PII).

## 3. How Signals Are Queried

### Operational Queries (PromQL)
```promql
# 1. Request Volume (RPS by status)
sum(rate(agent_requests_total[5m])) by (status)

# 2. Error Rate (%)
100 * (
  sum(rate(agent_requests_total{status="error"}[5m]))
  / clamp_min(sum(rate(agent_requests_total[5m])), 0.001)
)

# 3. End-to-End p95 Latency (seconds)
histogram_quantile(0.95, sum(rate(agent_request_latency_seconds_bucket[5m])) by (le))

# 4. Projected Hourly Token Cost (USD/hr)
sum(rate(agent_token_cost_usd_total[5m])) * 3600

# 5. Policy Block Rate (%)
100 * (
  sum(rate(agent_requests_total{policy_decision="BLOCK"}[5m]))
  / clamp_min(sum(rate(agent_requests_total[5m])), 0.001)
)
```

### Trace Queries (TraceQL / Jaeger)
- **Find slow model calls:** `{ name="agent.model.call" && duration > 2.5s }`
- **Find failing tool invocations:** `{ name="agent.tool.call" && status=error }`
- **Find high-cost turns:** `{ name="agent.workflow.execute" && span.agent.total_cost_usd > 0.10 }`
