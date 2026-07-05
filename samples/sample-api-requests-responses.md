# Sample API Requests & Responses

All samples below were captured from an actual run of the server
(`uvicorn app.main:app`), not hand-written.

---

## 1. Register vendors — POST /vendors

**Request** (body = `configs/pan_verification.json`):
```bash
curl -X POST http://127.0.0.1:8000/vendors \
  -H "Content-Type: application/json" \
  -d @configs/pan_verification.json
```

**Response**
```json
{"message": "Vendors registered", "capability": "PAN_VERIFICATION"}
```

---

## 2. Route a request — POST /route

**Request**
```json
{
  "capability": "PAN_VERIFICATION",
  "payload": {"pan": "ABCDE1234F", "name": "Rahul Sharma"},
  "requirements": {"maxLatencyMs": 2000, "preferLowCost": true}
}
```

**Response**
```json
{
  "status": "SUCCESS",
  "vendorUsed": "VendorB",
  "routingReason": "VendorB selected by 'cost' strategy",
  "latencyMs": 1572.33,
  "cost": 1.2,
  "response": {"panStatus": "VALID", "nameMatch": true}
}
```

---

## 3. Vendor metrics — GET /vendor-metrics?capability=PAN_VERIFICATION

```json
{
  "VendorA": {
    "name": "VendorA", "totalRequests": 3, "successCount": 3, "errorCount": 0,
    "avgLatencyMs": 1074.25, "successRatePct": 100.0, "errorRatePct": 0.0,
    "healthy": true, "lastUsed": "2026-07-05T03:13:34Z"
  },
  "VendorB": {
    "name": "VendorB", "totalRequests": 3, "successCount": 3, "errorCount": 0,
    "avgLatencyMs": 1195.70, "successRatePct": 100.0, "errorRatePct": 0.0,
    "healthy": true, "lastUsed": "2026-07-05T03:13:34Z"
  }
}
```

---

## 4. Routing logs — GET /routing-logs?capability=PAN_VERIFICATION&limit=3

```json
[
  {
    "timestamp": "2026-07-05T03:13:33Z", "capability": "PAN_VERIFICATION",
    "vendorUsed": "VendorB", "strategy": "weighted",
    "reason": "VendorB selected by 'weighted' strategy",
    "latencyMs": 949.24, "success": true
  },
  {
    "timestamp": "2026-07-05T03:13:34Z", "capability": "PAN_VERIFICATION",
    "vendorUsed": "VendorA", "strategy": "weighted",
    "reason": "VendorA selected by 'weighted' strategy",
    "latencyMs": 747.29, "success": true
  },
  {
    "timestamp": "2026-07-05T03:13:34Z", "capability": "PAN_VERIFICATION",
    "vendorUsed": "VendorB", "strategy": "weighted",
    "reason": "VendorB selected by 'weighted' strategy",
    "latencyMs": 2403.81, "success": true
  }
]
```

---

## 5. Agentic AI — recommend best strategy

**Request:** `GET /agent/recommend-strategy/PAN_VERIFICATION`

**Response**
```json
{
  "recommendation": "weighted",
  "reason": "Vendors are performing similarly; weighted routing balances load/cost while preserving redundancy."
}
```

---

## 6. Agentic AI — generate routing config from plain English

**Request**
```json
POST /agent/generate-config
{
  "text": "Use Vendor A for 70% traffic, Vendor B for 30%, but switch to Vendor C if latency crosses 2 seconds or error rate is above 5%."
}
```

**Response**
```json
{
  "capability": "UNSPECIFIED_CAPABILITY",
  "strategy": "weighted",
  "vendors": [
    {"name": "VendorA", "weight": 70, "priority": 1},
    {"name": "VendorB", "weight": 30, "priority": 2},
    {"name": "VendorC", "weight": 0, "priority": 3}
  ],
  "failoverThresholds": {"latencyMs": 2000, "errorRatePct": 5},
  "note": "Auto-generated from natural language input by the routing agent. Review vendor names/capability before use."
}
```

---

## 7. Agentic AI — detect unhealthy vendors

**Request:** `GET /agent/unhealthy-vendors`

**Response**
```json
[]
```
(No vendor has crossed the 20% error-rate threshold yet in this run.)
