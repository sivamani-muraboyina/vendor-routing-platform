"""
Simple in-memory storage layer.
Swappable for Redis/Postgres later without touching routing logic (Repository pattern).
"""
from __future__ import annotations
from typing import Dict, List, Optional
from datetime import datetime, timezone

from .models import RoutingRule, VendorMetric, RoutingLogEntry


class Storage:
    def __init__(self) -> None:
        self.rules: Dict[str, RoutingRule] = {}
        self.metrics: Dict[str, Dict[str, VendorMetric]] = {}  # capability -> vendorName -> metric
        self.logs: List[RoutingLogEntry] = []

    # ---- Rules ----
    def upsert_rule(self, rule: RoutingRule) -> None:
        self.rules[rule.capability] = rule
        self.metrics.setdefault(rule.capability, {})
        for v in rule.vendors:
            self.metrics[rule.capability].setdefault(
                v.name, VendorMetric(name=v.name)
            )

    def get_rule(self, capability: str) -> Optional[RoutingRule]:
        return self.rules.get(capability)

    def list_rules(self) -> List[RoutingRule]:
        return list(self.rules.values())

    # ---- Metrics ----
    def record_result(
        self, capability: str, vendor: str, latency_ms: float, success: bool
    ) -> None:
        bucket = self.metrics.setdefault(capability, {})
        m = bucket.setdefault(vendor, VendorMetric(name=vendor))
        m.totalRequests += 1
        if success:
            m.successCount += 1
        else:
            m.errorCount += 1
        # running average latency
        m.avgLatencyMs = (
            (m.avgLatencyMs * (m.totalRequests - 1)) + latency_ms
        ) / m.totalRequests
        m.successRatePct = round(100 * m.successCount / m.totalRequests, 2)
        m.errorRatePct = round(100 * m.errorCount / m.totalRequests, 2)
        m.lastUsed = datetime.now(timezone.utc).isoformat()
        # simple health rule: unhealthy if error rate > 20% after >=5 calls
        m.healthy = not (m.totalRequests >= 5 and m.errorRatePct > 20)

    def get_metrics(self, capability: Optional[str] = None):
        if capability:
            return self.metrics.get(capability, {})
        return self.metrics

    # ---- Logs ----
    def add_log(self, entry: RoutingLogEntry) -> None:
        self.logs.append(entry)

    def get_logs(self, capability: Optional[str] = None) -> List[RoutingLogEntry]:
        if capability:
            return [l for l in self.logs if l.capability == capability]
        return self.logs


storage = Storage()
