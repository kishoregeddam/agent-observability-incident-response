# Agentic Incident Post-Mortem Template

> **Blameless Policy:** Focus on system design, observability gaps, evaluation coverage, and guardrails—never individual fault.

## 1. Incident Summary
- **Incident ID / Title:** `INC-XXXX — [Brief Description]`
- **Date / Duration:** `YYYY-MM-DD HH:MM UTC` to `HH:MM UTC` (`XX min`)
- **Severity:** `SEV-1 / SEV-2 / SEV-3`
- **Affected Component(s):** `[ ] Prompt / System Instructions` `[ ] Model / Provider` `[ ] Tool / API` `[ ] Memory / RAG` `[ ] Policy Guardrail`
- **Customer & Business Impact:** *(e.g., X% of requests blocked/degraded, $Y excess token spend, Z escalated tickets)*

## 2. Detection & Timeline
- **How was it detected?** *(Automated alert, online eval drop, customer report)*
- **Time to Detect (TTD):** `XX min` | **Time to Mitigate (TTM):** `XX min`

| Timestamp (UTC) | Event / Action Taken |
| :--- | :--- |
| `HH:MM` | Alert fired / anomaly observed |
| `HH:MM` | Root-cause span isolated in Jaeger/Tempo (`trace_id: ...`) |
| `HH:MM` | Mitigation / rollback executed |
| `HH:MM` | SLOs & eval scores verified back to baseline |

## 3. Agentic Root-Cause Analysis
- **Failure Mode:** *(e.g., Hallucination, Tool Loop, False-Positive Policy Block, Stale Retrieval, Silent Model Drift)*
- **Representative Trace / Prompt Pattern:** *(Sanitized/redacted input & span breakdown—NO customer PII)*
- **Why did pre-deploy evals miss this?** *(Missing edge case, synthetic vs. production distribution shift, unpinned model snapshot)*
- **Why did guardrails / cost caps not stop it earlier?**

## 4. What Went Well vs. What Needs Improvement
- **Went Well:** *(e.g., Canary caught regression at 5%, rollback completed in 90s)*
- **Needs Improvement:** *(e.g., Missing span attribute on memory retrieval, slow alert window)*

## 5. Action Items
| Action Item | Category | Owner | Due Date | Ticket |
| :--- | :--- | :--- | :--- | :--- |
| Add failing input pattern to golden regression suite | Eval Coverage | `@ml-eng` | `YYYY-MM-DD` | `ENG-101` |
| Tighten max-iteration / token budget circuit breaker | Guardrails | `@platform` | `YYYY-MM-DD` | `OPS-204` |
| Add alert for policy false-positive spike | Observability | `@sre` | `YYYY-MM-DD` | `OPS-205` |
