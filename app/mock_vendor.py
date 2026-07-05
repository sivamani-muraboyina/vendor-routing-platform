"""
Mock vendor client.
Simulates calling a real third-party vendor (bank/KYC/OCR provider) so the
platform can be demoed without real credentials. Latency and failures are
randomized within realistic bounds per vendor to exercise the routing logic
(failover, latency-based routing, etc).
"""
from __future__ import annotations
import random
import time
from typing import Dict, Any

from .models import Vendor


def call_vendor(vendor: Vendor, capability: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Simulates an HTTP call to a vendor. Returns a dict with:
      success, latency_ms, response / error
    """
    start = time.perf_counter()

    # Simulate network latency proportional to vendor's configured timeout budget
    simulated_latency = random.uniform(50, min(vendor.timeoutMs, 2500))
    time.sleep(min(simulated_latency, 300) / 1000)  # capped sleep for demo speed

    latency_ms = (time.perf_counter() - start) * 1000 + simulated_latency - min(simulated_latency, 300)

    # Unhealthy vendors fail more often (for demoing failover)
    failure_chance = 0.35 if not vendor.healthy else 0.05
    if random.random() < failure_chance:
        return {
            "success": False,
            "latency_ms": round(latency_ms, 2),
            "error": f"{vendor.name} timeout/error while processing {capability}",
        }

    # Build a plausible mock response per capability
    if capability == "PAN_VERIFICATION":
        resp = {"panStatus": "VALID", "nameMatch": True}
    elif capability == "AADHAAR_VERIFICATION":
        resp = {"aadhaarStatus": "VALID"}
    elif capability == "OCR":
        resp = {"extractedText": "MOCK_OCR_TEXT", "confidence": 0.97}
    else:
        resp = {"result": "OK"}

    return {"success": True, "latency_ms": round(latency_ms, 2), "response": resp}
