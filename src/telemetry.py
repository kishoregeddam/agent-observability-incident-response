"""OpenTelemetry tracing & Prometheus metrics setup for the production agent."""

import os
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from prometheus_client import Counter, Histogram, Gauge

# --- Prometheus Metrics ---
AGENT_REQUESTS_TOTAL = Counter(
    "agent_requests_total",
    "Total number of agent requests processed",
    ["status", "policy_decision"],
)

AGENT_ERRORS_TOTAL = Counter(
    "agent_errors_total",
    "Total number of agent errors by component",
    ["component", "error_type"],
)

AGENT_REQUEST_LATENCY_SECONDS = Histogram(
    "agent_request_latency_seconds",
    "End-to-end agent request latency in seconds",
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0],
)

AGENT_SPAN_LATENCY_SECONDS = Histogram(
    "agent_span_latency_seconds",
    "Latency of individual agent spans (model, tool, memory, policy)",
    ["span_type"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)

AGENT_TOKENS_TOTAL = Counter(
    "agent_tokens_total",
    "Total LLM tokens consumed",
    ["model", "token_type"],
)

AGENT_TOKEN_COST_USD_TOTAL = Counter(
    "agent_token_cost_usd_total",
    "Cumulative estimated LLM token cost in USD",
    ["model"],
)

AGENT_POLICY_BLOCKS_TOTAL = Counter(
    "agent_policy_blocks_total",
    "Total requests blocked or flagged by policy guardrails",
    ["policy_rule"],
)

AGENT_ACTIVE_REQUESTS = Gauge(
    "agent_active_requests",
    "Number of currently in-flight agent requests",
)


def init_tracer() -> trace.Tracer:
    """Initialize OpenTelemetry TracerProvider with OTLP exporter (fallback to console)."""
    service_name = os.getenv("OTEL_SERVICE_NAME", "production-support-agent")
    otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")

    resource = Resource.create({"service.name": service_name, "deployment.environment": "production"})
    provider = TracerProvider(resource=resource)

    if otlp_endpoint:
        exporter = OTLPSpanExporter(
            endpoint=otlp_endpoint,
            insecure=os.getenv("OTEL_EXPORTER_OTLP_INSECURE", "true").lower() == "true",
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
    else:
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(provider)
    return trace.get_tracer("agent.observability")
