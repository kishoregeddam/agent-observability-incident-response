# Production Agent Incident-Response Runbook

**Service:** `production-agent` | **Primary On-Call:** AI Platform SRE | **Escalation:** ML Engineering

---

## Scenario 1: Latency Regression (`AgentHighP95Latency`)
**Trigger:** p95 end-to-end latency > 3.0s for 5 minutes.

1. **Triage:** Open Grafana *Agent Overview* and compare `agent_span_latency_seconds` across `policy`, `memory`, `tool`, and `model`.
2. **Isolate via Traces:** Query `{ duration > 3s }` in Tempo/Jaeger.
   - If `agent.model.call` dominates: check upstream LLM provider status page and `gen_ai.usage.output_tokens` (verbose output regression).
   - If `agent.tool.call` dominates: identify failing/slow `tool.name` and check upstream dependency health.
   - If `agent.memory.retrieve` dominates: check vector DB CPU/index saturation.
3. **Mitigate:**
   - Upstream LLM slowdown → fail over to secondary model/region via feature flag (`LLM_FALLBACK_ENABLED=true`).
   - Prompt/output bloat → roll back `agent_version` to last known good release.
   - Slow tool → enable cached fallback or circuit-break non-critical tool.
4. **Verify:** p95 latency < 2.0s for 10 consecutive minutes; alert resolves.

---

## Scenario 2: Token Cost Spike (`AgentTokenCostSpike`)
**Trigger:** Projected hourly spend > 2x baseline (e.g., > $50/hr) or per-session cost > $0.05.

1. **Triage:** Check `sum(rate(agent_token_cost_usd_total[5m])) by (model, tenant_tier) * 3600`.
2. **Isolate via Traces:** Query `{ span.agent.total_cost_usd > 0.10 }`. Check for:
   - **Tool-call retry loops** (multiple `agent.model.call` spans in a single trace).
   - **Context window bloat** (unbounded memory/history injection).
   - **Abusive tenant / bot traffic** on a single `tenant.id`.
3. **Mitigate:**
   - Runaway loop → lower `AGENT_MAX_ITERATIONS` to 3 and deploy hotfix/rollback.
   - Single tenant abuse → apply per-tenant rate limit at API Gateway.
   - Unplanned frontier model routing → force default routing to cost-optimized model (`FORCE_BASE_MODEL=true`).
4. **Verify:** Hourly burn rate returns within budget; no elevated error rate from rate limits.

---

## Scenario 3: Model Drift / Behavioral Regression (`AgentQualityDrop` or `PolicyFalsePositiveSpike`)
**Trigger:** Online groundedness/task-success score drops < 88%, user thumbs-down rate doubles, or policy block rate exceeds 2%.

1. **Triage:** Correlate drop timestamp against recent prompt changes, KB/index updates, policy rule edits, or silent upstream model snapshot updates.
2. **Isolate via Traces:** Sample 10–20 low-scoring or blocked traces by `trace_id`.
   - Inspect `agent.policy.evaluate` (`policy.rule_id`) for overly broad guardrail rules.
   - Inspect `agent.memory.retrieve` (`memory.hit_count == 0` or low similarity scores) for stale/broken embeddings.
   - Inspect `agent.model.call` (`gen_ai.request.model`) for silent provider model drift.
3. **Mitigate:**
   - **Policy false positives:** Switch offending rule to shadow/log-only mode (`AGENT_POLICY_STRICT_MODE=false`).
   - **Prompt/model drift:** Pin model to last validated snapshot and roll back prompt/agent release.
   - **Retrieval degradation:** Roll back vector index snapshot or fall back to hybrid BM25 search.
4. **Verify:** Run offline regression suite (`eval/pre_deploy_regression.py`), confirm online eval scores recover >= 92%, and log failing inputs as permanent regression tests.
