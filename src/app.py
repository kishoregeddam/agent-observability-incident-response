"""FastAPI service exposing the instrumented agent and Prometheus /metrics endpoint."""

import uuid
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from src.telemetry import init_tracer
from src.agent import ProductionAgent

tracer = init_tracer()
agent = ProductionAgent(tracer=tracer)

app = FastAPI(title="Production Agent with Observability", version="1.0.0")
FastAPIInstrumentor.instrument_app(app)


class InvokeRequest(BaseModel):
    query: str
    simulate_error: bool = False
    simulate_latency_sec: float = 0.0
    simulate_high_cost: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/invoke")
def invoke_agent(req: InvokeRequest):
    request_id = str(uuid.uuid4())
    try:
        res = agent.run(
            request_id=request_id,
            user_query=req.query,
            simulate_error=req.simulate_error,
            simulate_latency_sec=req.simulate_latency_sec,
            simulate_high_cost=req.simulate_high_cost,
        )
        return res.__dict__
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
