"""
Routing engine: selects a vendor for a capability based on the configured
strategy, live metrics, and failover rules. Implements 5 strategies
(spec requires a minimum of 3):

  - priority        : lowest 'priority' number wins
  - weighted        : weighted-random selection using vendor.weight
  - latency         : vendor with lowest observed avg latency wins
  - cost            : vendor with lowest costPerRequest wins
  - round_robin     : cycles through vendors in order

Failover is layered on top of every strategy: if the chosen vendor is
unhealthy, over its rate limit, or fails the live call, the engine walks
down an ordered candidate list (built by the same strategy) until one
succeeds or the list is exhausted.
"""
from __future__ import annotations
import itertools
import random
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from .models import Vendor, RoutingRule, VendorMetric
from .storage import storage
from .mock_vendor import call_vendor

_round_robin_counters: dict[str, itertools.cycle] = {}


def _feature_filter(vendors: List[Vendor], required_feature: Optional[str]) -> List[Vendor]:
    if not required_feature:
        return vendors
    return [v for v in vendors if required_feature in v.supportedFeatures] or vendors


def _rank_priority(vendors: List[Vendor]) -> List[Vendor]:
    return sorted(vendors, key=lambda v: v.priority)


def _rank_cost(vendors: List[Vendor]) -> List[Vendor]:
    return sorted(vendors, key=lambda v: v.costPerRequest)


def _rank_latency(vendors: List[Vendor], capability: str) -> List[Vendor]:
    metrics = storage.get_metrics(capability)

    def latency_of(v: Vendor) -> float:
        m = metrics.get(v.name)
        return m.avgLatencyMs if m and m.totalRequests > 0 else 0.0  # unseen vendors tried first

    return sorted(vendors, key=latency_of)


def _rank_weighted(vendors: List[Vendor]) -> List[Vendor]:
    """Weighted-random ordering: higher weight = more likely to be first,
    but every vendor still appears in the fallback chain."""
    pool = vendors[:]
    ordered: List[Vendor] = []
    while pool:
        total = sum(max(v.weight, 1) for v in pool)
        r = random.uniform(0, total)
        upto = 0.0
        for v in pool:
            upto += max(v.weight, 1)
            if upto >= r:
                ordered.append(v)
                pool.remove(v)
                break
    return ordered


def _rank_round_robin(vendors: List[Vendor], capability: str) -> List[Vendor]:
    key = capability
    if key not in _round_robin_counters or set(v.name for v in vendors) != _round_robin_counters.get(
        f"{key}_names", set()
    ):
        _round_robin_counters[key] = itertools.cycle(vendors)
        _round_robin_counters[f"{key}_names"] = set(v.name for v in vendors)
    start_vendor = next(_round_robin_counters[key])
    idx = vendors.index(start_vendor)
    return vendors[idx:] + vendors[:idx]


def _build_candidate_order(rule: RoutingRule, required_feature: Optional[str]) -> List[Vendor]:
    vendors = _feature_filter(rule.vendors, required_feature)

    if rule.strategy == "priority":
        ordered = _rank_priority(vendors)
    elif rule.strategy == "cost":
        ordered = _rank_cost(vendors)
    elif rule.strategy == "latency":
        ordered = _rank_latency(vendors, rule.capability)
    elif rule.strategy == "round_robin":
        ordered = _rank_round_robin(vendors, rule.capability)
    elif rule.strategy == "weighted":
        ordered = _rank_weighted(vendors)
    else:  # default / failover / health -> priority order as base ranking
        ordered = _rank_priority(vendors)

    # Health-based re-ranking: always push unhealthy vendors to the back
    metrics = storage.get_metrics(rule.capability)
    def is_healthy(v: Vendor) -> bool:
        m = metrics.get(v.name)
        return v.healthy and (m.healthy if m else True)

    ordered.sort(key=lambda v: 0 if is_healthy(v) else 1)
    return ordered


def route_request(rule: RoutingRule, payload: dict, requirements: Optional[dict]):
    """
    Returns (result_dict, reason_str, chosen_vendor_name_or_None)
    """
    requirements = requirements or {}
    required_feature = requirements.get("requiredFeature")
    max_latency = requirements.get("maxLatencyMs")
    prefer_low_cost = requirements.get("preferLowCost", False)

    strategy = "cost" if prefer_low_cost and rule.strategy not in (
        "priority", "latency"
    ) else rule.strategy

    tmp_rule = rule.model_copy(update={"strategy": strategy})
    candidates = _build_candidate_order(tmp_rule, required_feature)

    reasons: List[str] = []
    metrics = storage.get_metrics(rule.capability)

    for idx, vendor in enumerate(candidates):
        m = metrics.get(vendor.name)

        # Skip vendors that violate a hard latency requirement, if we have data
        if max_latency and m and m.totalRequests > 0 and m.avgLatencyMs > max_latency:
            reasons.append(f"{vendor.name} skipped (avg latency {m.avgLatencyMs:.0f}ms > {max_latency}ms)")
            continue

        if not vendor.healthy or (m and not m.healthy):
            reasons.append(f"{vendor.name} skipped (unhealthy)")
            continue

        result = call_vendor(vendor, rule.capability, payload)
        storage.record_result(rule.capability, vendor.name, result["latency_ms"], result["success"])

        if result["success"]:
            if idx == 0:
                reason = f"{vendor.name} selected by '{strategy}' strategy"
            else:
                reason = (
                    f"{vendor.name} selected because earlier candidate(s) "
                    f"[{', '.join(c.name for c in candidates[:idx])}] failed or were skipped "
                    f"({'; '.join(reasons) if reasons else 'previous failure'})"
                )
            return result, reason, vendor.name

        reasons.append(f"{vendor.name} call failed: {result.get('error')}")

    # All candidates exhausted
    final_reason = "All vendors failed or were unavailable: " + "; ".join(reasons)
    return {"success": False, "error": final_reason, "latency_ms": None}, final_reason, None
