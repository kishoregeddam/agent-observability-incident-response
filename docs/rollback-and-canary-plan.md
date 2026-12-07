# Rollback & Canary Plan

Every change to prompts, model versions, tool schemas, memory retrieval, or policy rules must pass through a gated progressive rollout tied to evaluation scores and business metrics.

## 1. Pre-Deployment Gate (CI/CD)
Before any traffic shift, CI runs the offline golden evaluation suite (minimum 200 representative + adversarial cases):
- **Task Success / Groundedness:** >= 92% (no > 2% drop vs. baseline)
- **Safety / Policy Recall:** 100% on critical red-team cases; < 1% false-positive rate
- **Latency & Cost:** p95 < 2.5s; average cost/turn within +10% of baseline

## 2. Canary Rollout Stages

| Stage | Traffic Split | Minimum Soak Time | Promotion Criteria |
| :--- | :--- | :--- | :--- |
| **Stage 0: Shadow** | 0% user-facing (mirrored) | 1 hour | Zero unhandled exceptions; latency/cost within budget |
| **Stage 1: Canary** | 5% | 2 hours | Online eval >= 92%, error rate < 1%, p95 <= 3.0s |
| **Stage 2: Partial** | 25% | 4 hours | CSAT / thumbs-up parity, cost/session <= $0.025 |
| **Stage 3: Majority** | 50% | 4 hours | All SLOs green; no elevated support escalations |
| **Stage 4: Full** | 100% | — | Previous version retained warm for 24h instant rollback |

## 3. Automated Rollback Triggers
Argo Rollouts / CI automatically reverts traffic to `0%` canary (target MTTR < 2 minutes) if **any** condition holds for 5 minutes:
1. **Error Rate:** Canary 5xx or tool-failure rate > 2.0% (or > 2x baseline).
2. **Latency:** Canary p95 latency > 3.5s.
3. **Cost:** Canary average cost per session > 1.5x baseline.
4. **Evaluation Regression:** Online sampled groundedness or task-success score < 88%.
5. **Business Metric Drop:** Task completion / deflection rate drops > 5% or human handoff rate spikes > 15% relative to control.

## 4. Manual Emergency Kill-Switch
On-call engineers can execute an immediate rollback or safe-mode degradation without a full redeploy:
- **Traffic Rollback:** `kubectl argo rollouts abort production-agent && kubectl argo rollouts undo production-agent`
- **Model Pinning / Fallback:** Toggle `LLM_FALLBACK_ENABLED=true` in runtime config.
- **Policy Shadow Mode:** Toggle `AGENT_POLICY_STRICT_MODE=false` to stop false-positive customer blocks immediately.
