# Incident Response Runbook: False-Positive Policy Block or Regressed Agent Behavior

**Service:** `production-support-agent`  
**Triggers:** `AgentHighErrorRate`, `AgentHighP95Latency`, `AgentTokenCostSpike`, or elevated `agent_policy_blocks_total`  
**Severity:** SEV-2 (or SEV-1 if customer-facing outage > 15% of traffic)

---

## 1. Triage & Verify (First 5 Minutes)
1. **Acknowledge the alert** in Alertmanager (`http://localhost:9093`) / PagerDuty and open an incident channel.
2. **Check Grafana Dashboard** (`Production Agent Observability Overview` at `http://localhost:3000`):
   - Confirm whether the spike is in **Error Rate**, **p95 Latency**, **Token Cost**, or **Policy Blocks**.
3. **Inspect Recent Deployments:** Check the last 24 hours of commits, prompt template updates, policy rule changes, or model version bumps.

## 2. Root-Cause Isolation via OpenTelemetry Traces (Jaeger)
Open Jaeger (`http://localhost:16686`), select service `production-support-agent`, and filter by `error=true` or `minDuration=3s`:
- **`agent.policy.evaluate` span:** If `policy.decision=BLOCK` spiked on benign queries, a newly added regex/keyword rule is causing **false positives**.
- **`agent.memory.retrieve` span:** Check `memory.hit_count` and latency. Zero hits or stale context can cause hallucinated/regressed answers.
- **`agent.tool.call` span:** Check `tool.name` and exception stack traces for upstream API timeouts or schema mismatches.
- **`agent.model.call` span:** Check `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, and `gen_ai.request.model` for runaway token usage or model degradation.

## 3. Containment & Mitigation
Choose the fastest safe mitigation based on root cause:
- **False-Positive Policy Rule:** Toggle `AGENT_POLICY_STRICT_MODE=false` (shadow/log-only mode) or revert the offending rule in `src/agent.py` and redeploy.
- **Regressed Prompt / Model Behavior:** Roll back the container image or model version (`LLM_MODEL_NAME`) to the last known good release.
- **Runaway Token Cost:** Enforce `AGENT_MAX_TOKENS_PER_REQUEST` cap and rate-limit the affected caller/tenant.
- **Failing Tool Dependency:** Enable graceful degradation (fallback to cached KB response) while the upstream tool team recovers.

## 4. Verification & Recovery
1. Run the pre-deployment regression suite (`pytest eval/pre_deploy_regression.py`) against the rollback/fix.
2. Confirm in Grafana that:
   - Error rate returns below **1%** for 10 consecutive minutes.
   - p95 latency returns below **1.5s**.
   - Projected token cost returns to baseline.
3. Confirm alerts resolve in Prometheus/Alertmanager.

## 5. Post-Incident Follow-Up (Within 48 Hours)
- Add the failing prompt / false-positive input as a permanent test case in `eval/pre_deploy_regression.py`.
- Document timeline, root cause, and action items in a blameless postmortem.
