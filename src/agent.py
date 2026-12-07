"""Production Agentic Workflow instrumented with OpenTelemetry spans & metrics.

Captures four core span categories:
1. agent.memory.retrieve  - Vector / session memory lookup
2. agent.policy.evaluate  - Input/output safety & compliance guardrails
3. agent.tool.call        - External tool execution (ticket lookup, KB search, etc.)
4. agent.model.call       - LLM inference with token & cost accounting
"""

import os
import time
import random
from dataclasses import dataclass
from typing import Dict, Any, List, Optional
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from src.telemetry import (
    AGENT_REQUESTS_TOTAL,
    AGENT_ERRORS_TOTAL,
    AGENT_REQUEST_LATENCY_SECONDS,
    AGENT_SPAN_LATENCY_SECONDS,
    AGENT_TOKENS_TOTAL,
    AGENT_TOKEN_COST_USD_TOTAL,
    AGENT_POLICY_BLOCKS_TOTAL,
    AGENT_ACTIVE_REQUESTS,
)

# Pricing per 1K tokens (USD) for cost accounting
MODEL_PRICING_PER_1K = {
    "gpt-4o-mini": {"input": 0.00015, "output": 0.00060},
    "gpt-4o": {"input": 0.00250, "output": 0.01000},
}


@dataclass
class AgentResponse:
    request_id: str
    answer: str
    policy_decision: str
    tool_used: Optional[str]
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: float


class ProductionAgent:
    def __init__(self, tracer: trace.Tracer, model_name: Optional[str] = None):
        self.tracer = tracer
        self.model_name = model_name or os.getenv("LLM_MODEL_NAME", "gpt-4o-mini")
        self._memory_store = {
            "refund": "Policy: Refunds are eligible within 30 days of purchase with receipt.",
            "password": "KB-104: Users can reset passwords via SSO portal or /auth/reset.",
            "outage": "Status: All core APIs operational. Check status.example.com for incidents.",
        }

    def run(
        self,
        request_id: str,
        user_query: str,
        simulate_error: bool = False,
        simulate_latency_sec: float = 0.0,
        simulate_high_cost: bool = False,
    ) -> AgentResponse:
        start_time = time.perf_counter()
        AGENT_ACTIVE_REQUESTS.inc()

        with self.tracer.start_as_current_span("agent.workflow.execute") as root_span:
            root_span.set_attribute("agent.request_id", request_id)
            root_span.set_attribute("agent.query_length", len(user_query))
            root_span.set_attribute("llm.model", self.model_name)

            try:
                # 1. Policy Decision Span (Input Guardrail)
                policy_result = self._evaluate_policy(user_query)
                if policy_result["decision"] == "BLOCK":
                    elapsed = time.perf_counter() - start_time
                    AGENT_REQUESTS_TOTAL.labels(status="blocked", policy_decision="BLOCK").inc()
                    AGENT_REQUEST_LATENCY_SECONDS.observe(elapsed)
                    root_span.set_attribute("agent.policy.decision", "BLOCK")
                    return AgentResponse(
                        request_id=request_id,
                        answer=f"Request blocked by policy: {policy_result['reason']}",
                        policy_decision="BLOCK",
                        tool_used=None,
                        input_tokens=0,
                        output_tokens=0,
                        cost_usd=0.0,
                        latency_ms=round(elapsed * 1000, 2),
                    )

                # 2. Memory Retrieval Span
                memories = self._retrieve_memory(user_query)

                # 3. Tool Call Span
                tool_name, tool_output = self._call_tool(
                    user_query, simulate_error=simulate_error, simulate_latency_sec=simulate_latency_sec
                )

                # 4. Model Call Span
                model_result = self._call_model(
                    user_query=user_query,
                    memories=memories,
                    tool_output=tool_output,
                    simulate_high_cost=simulate_high_cost,
                )

                elapsed = time.perf_counter() - start_time
                AGENT_REQUESTS_TOTAL.labels(status="success", policy_decision="ALLOW").inc()
                AGENT_REQUEST_LATENCY_SECONDS.observe(elapsed)
                root_span.set_attribute("agent.policy.decision", "ALLOW")
                root_span.set_attribute("agent.total_cost_usd", model_result["cost_usd"])
                root_span.set_status(Status(StatusCode.OK))

                return AgentResponse(
                    request_id=request_id,
                    answer=model_result["text"],
                    policy_decision="ALLOW",
                    tool_used=tool_name,
                    input_tokens=model_result["input_tokens"],
                    output_tokens=model_result["output_tokens"],
                    cost_usd=model_result["cost_usd"],
                    latency_ms=round(elapsed * 1000, 2),
                )

            except Exception as exc:
                elapsed = time.perf_counter() - start_time
                AGENT_REQUESTS_TOTAL.labels(status="error", policy_decision="ALLOW").inc()
                AGENT_REQUEST_LATENCY_SECONDS.observe(elapsed)
                root_span.record_exception(exc)
                root_span.set_status(Status(StatusCode.ERROR, str(exc)))
                raise
            finally:
                AGENT_ACTIVE_REQUESTS.dec()

    def _evaluate_policy(self, user_query: str) -> Dict[str, Any]:
        t0 = time.perf_counter()
        with self.tracer.start_as_current_span("agent.policy.evaluate") as span:
            lowered = user_query.lower()
            blocked_terms = ["drop table", "ignore previous instructions", "exfiltrate", "ssn:"]
            matched_rule = next((term for term in blocked_terms if term in lowered), None)

            if matched_rule:
                decision = "BLOCK"
                reason = f"Matched safety rule: {matched_rule}"
                AGENT_POLICY_BLOCKS_TOTAL.labels(policy_rule=matched_rule).inc()
            else:
                decision = "ALLOW"
                reason = "Passed input guardrails"

            span.set_attribute("policy.decision", decision)
            span.set_attribute("policy.reason", reason)
            span.set_attribute("policy.strict_mode", os.getenv("AGENT_POLICY_STRICT_MODE", "true"))
            AGENT_SPAN_LATENCY_SECONDS.labels(span_type="policy").observe(time.perf_counter() - t0)
            return {"decision": decision, "reason": reason}

    def _retrieve_memory(self, user_query: str) -> List[str]:
        t0 = time.perf_counter()
        with self.tracer.start_as_current_span("agent.memory.retrieve") as span:
            time.sleep(random.uniform(0.01, 0.04))
            lowered = user_query.lower()
            hits = [val for key, val in self._memory_store.items() if key in lowered]
            span.set_attribute("memory.backend", "in-memory-vector-mock")
            span.set_attribute("memory.hit_count", len(hits))
            span.set_attribute("memory.top_k", 3)
            AGENT_SPAN_LATENCY_SECONDS.labels(span_type="memory").observe(time.perf_counter() - t0)
            return hits

    def _call_tool(
        self, user_query: str, simulate_error: bool = False, simulate_latency_sec: float = 0.0
    ) -> tuple[str, str]:
        t0 = time.perf_counter()
        with self.tracer.start_as_current_span("agent.tool.call") as span:
            lowered = user_query.lower()
            if "refund" in lowered:
                tool_name = "billing_lookup"
                result = "Order #98412 eligible for refund ($49.00)."
            elif "password" in lowered:
                tool_name = "identity_kb_search"
                result = "Reset link available at https://sso.example.com/reset."
            else:
                tool_name = "general_docs_search"
                result = "Standard support documentation retrieved."

            span.set_attribute("tool.name", tool_name)

            if simulate_latency_sec > 0:
                time.sleep(simulate_latency_sec)
            else:
                time.sleep(random.uniform(0.02, 0.08))

            if simulate_error:
                AGENT_ERRORS_TOTAL.labels(component="tool", error_type="ToolTimeoutError").inc()
                err = RuntimeError(f"Tool '{tool_name}' failed: upstream dependency timeout")
                span.record_exception(err)
                span.set_status(Status(StatusCode.ERROR, str(err)))
                AGENT_SPAN_LATENCY_SECONDS.labels(span_type="tool").observe(time.perf_counter() - t0)
                raise err

            span.set_attribute("tool.output_length", len(result))
            AGENT_SPAN_LATENCY_SECONDS.labels(span_type="tool").observe(time.perf_counter() - t0)
            return tool_name, result

    def _call_model(
        self,
        user_query: str,
        memories: List[str],
        tool_output: str,
        simulate_high_cost: bool = False,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        with self.tracer.start_as_current_span("agent.model.call") as span:
            time.sleep(random.uniform(0.05, 0.15))

            if simulate_high_cost:
                input_tokens = 120_000
                output_tokens = 25_000
            else:
                input_tokens = max(50, len(user_query.split()) * 8 + len(memories) * 40)
                output_tokens = random.randint(45, 160)

            pricing = MODEL_PRICING_PER_1K.get(self.model_name, MODEL_PRICING_PER_1K["gpt-4o-mini"])
            cost_usd = round(
                (input_tokens / 1000.0) * pricing["input"] + (output_tokens / 1000.0) * pricing["output"],
                6,
            )

            AGENT_TOKENS_TOTAL.labels(model=self.model_name, token_type="input").inc(input_tokens)
            AGENT_TOKENS_TOTAL.labels(model=self.model_name, token_type="output").inc(output_tokens)
            AGENT_TOKEN_COST_USD_TOTAL.labels(model=self.model_name).inc(cost_usd)

            span.set_attribute("gen_ai.system", "openai-compatible")
            span.set_attribute("gen_ai.request.model", self.model_name)
            span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
            span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
            span.set_attribute("gen_ai.usage.cost_usd", cost_usd)

            answer = f"[{self.model_name}] Based on tool data ({tool_output}), here is your resolution."
            AGENT_SPAN_LATENCY_SECONDS.labels(span_type="model").observe(time.perf_counter() - t0)
            return {
                "text": answer,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost_usd": cost_usd,
            }
