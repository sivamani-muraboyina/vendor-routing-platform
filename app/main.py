"""
Intelligent Vendor Routing Platform - FastAPI entrypoint.

Mandatory APIs (per assignment spec):
  POST /vendors
  GET  /vendors
  POST /route
  GET  /vendor-metrics
  GET  /routing-logs
  GET  /health

Bonus (Agentic AI):
  POST /agent/generate-config
  GET  /agent/recommend-strategy/{capability}
  GET  /agent/unhealthy-vendors
  GET  /agent/suggest-fallback/{capability}
"""
from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Optional, List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .models import RoutingRule, RouteRequest, RouteResponse, RoutingLogEntry, Vendor
from .storage import storage
from .routing_engine import route_request
from . import agent

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("vendor-router")

app = FastAPI(
    title="Intelligent Vendor Routing Platform",
    version="1.0.0",
    description="Configuration-driven vendor routing with pluggable strategies, "
    "live health tracking, and automatic failover.",
)

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)


@app.get("/health")
def health():
    return {"status": "UP", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.post("/vendors", status_code=201)
def register_vendors(rule: RoutingRule):
    """Registers (or replaces) the vendor set + strategy for a capability."""
    if not rule.vendors:
        raise HTTPException(400, "At least one vendor is required.")
    storage.upsert_rule(rule)
    logger.info("Registered %d vendor(s) for capability=%s strategy=%s",
                len(rule.vendors), rule.capability, rule.strategy)
    return {"message": "Vendors registered", "capability": rule.capability}


@app.get("/vendors")
def list_vendors(capability: Optional[str] = None):
    rules = storage.list_rules()
    if capability:
        rule = storage.get_rule(capability)
        return [rule] if rule else []
    return rules


@app.post("/route", response_model=RouteResponse)
def route(req: RouteRequest):
    rule = storage.get_rule(req.capability)
    if not rule:
        raise HTTPException(404, f"No routing rule configured for capability '{req.capability}'")

    result, reason, vendor_name = route_request(rule, req.payload, req.requirements)

    log_entry = RoutingLogEntry(
        timestamp=datetime.now(timezone.utc).isoformat(),
        capability=req.capability,
        vendorUsed=vendor_name,
        strategy=rule.strategy,
        reason=reason,
        latencyMs=result.get("latency_ms"),
        success=result.get("success", False),
    )
    storage.add_log(log_entry)
    logger.info("ROUTE capability=%s vendor=%s success=%s reason=%s",
                req.capability, vendor_name, result.get("success"), reason)

    if not result.get("success"):
        return RouteResponse(
            status="FAILURE",
            vendorUsed=vendor_name,
            routingReason=reason,
            error=result.get("error"),
        )

    return RouteResponse(
        status="SUCCESS",
        vendorUsed=vendor_name,
        routingReason=reason,
        latencyMs=result.get("latency_ms"),
        cost=next((v.costPerRequest for v in rule.vendors if v.name == vendor_name), None),
        response=result.get("response"),
    )


@app.get("/vendor-metrics")
def vendor_metrics(capability: Optional[str] = None):
    return storage.get_metrics(capability)


@app.get("/routing-logs")
def routing_logs(capability: Optional[str] = None, limit: int = 50):
    logs = storage.get_logs(capability)
    return logs[-limit:]


# ---------------- Agentic AI Bonus Endpoints ----------------

@app.post("/agent/generate-config")
def agent_generate_config(instruction: dict):
    """Body: {"text": "Use Vendor A for 70% traffic, Vendor B for 30%, ..."}"""
    text = instruction.get("text", "")
    if not text:
        raise HTTPException(400, "Provide 'text' with the natural language instruction.")
    return agent.generate_config_from_text(text)


@app.get("/agent/recommend-strategy/{capability}")
def agent_recommend_strategy(capability: str):
    return agent.recommend_strategy(capability)


@app.get("/agent/unhealthy-vendors")
def agent_unhealthy_vendors(capability: Optional[str] = None):
    return agent.detect_unhealthy_vendors(capability)


@app.get("/agent/suggest-fallback/{capability}")
def agent_suggest_fallback(capability: str):
    rule = storage.get_rule(capability)
    if not rule:
        raise HTTPException(404, f"No routing rule configured for '{capability}'")
    return {"capability": capability, "fallbackOrder": agent.suggest_fallback_rules(rule)}
