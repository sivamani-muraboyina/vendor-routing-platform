"""
Pydantic data models for the Intelligent Vendor Routing Platform.
"""
from __future__ import annotations
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class Vendor(BaseModel):
    name: str
    weight: int = 0
    costPerRequest: float = 0.0
    timeoutMs: int = 3000
    rateLimitPerMinute: int = 60
    priority: int = 1
    supportedFeatures: List[str] = Field(default_factory=list)
    endpoint: Optional[str] = None  # mock endpoint identifier
    healthy: bool = True


class RoutingRule(BaseModel):
    capability: str
    strategy: str  # weighted | priority | latency | cost | failover | round_robin | feature | health
    vendors: List[Vendor]
    failoverThresholds: Optional[Dict[str, Any]] = None
    # e.g. {"latencyMs": 2000, "errorRatePct": 5}


class RouteRequest(BaseModel):
    capability: str
    payload: Dict[str, Any]
    requirements: Optional[Dict[str, Any]] = None
    # e.g. {"maxLatencyMs": 2000, "preferLowCost": true}


class RouteResponse(BaseModel):
    status: str
    vendorUsed: Optional[str] = None
    routingReason: Optional[str] = None
    latencyMs: Optional[float] = None
    cost: Optional[float] = None
    response: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class VendorMetric(BaseModel):
    name: str
    totalRequests: int = 0
    successCount: int = 0
    errorCount: int = 0
    avgLatencyMs: float = 0.0
    successRatePct: float = 100.0
    errorRatePct: float = 0.0
    healthy: bool = True
    lastUsed: Optional[str] = None


class RoutingLogEntry(BaseModel):
    timestamp: str
    capability: str
    vendorUsed: Optional[str]
    strategy: str
    reason: str
    latencyMs: Optional[float]
    success: bool
