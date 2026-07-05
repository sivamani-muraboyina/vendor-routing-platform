# Intelligent Vendor Routing Platform

A configuration-driven platform that exposes one unified API to clients and
routes each request to the best available third-party vendor (KYC, OCR,
payments, etc.) based on configurable rules and live performance signals —
without the client ever knowing which vendor served the request.

## Run locally

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Open http://127.0.0.1:8000/docs for interactive Swagger UI.

## Project structure

```
app/
  main.py            FastAPI app + all mandatory endpoints
  models.py          Pydantic schemas (Vendor, RoutingRule, RouteRequest/Response, etc.)
  storage.py          In-memory repository for rules/metrics/logs (swappable for a DB)
  routing_engine.py  Strategy implementations + failover logic
  mock_vendor.py     Simulated vendor calls (randomized latency/failure for demo)
  agent.py           Agentic AI bonus (NL->config, strategy recommendation, health detection)
configs/
  pan_verification.json   Sample vendor config (matches assignment example)
  ocr.json                Second sample config
requirements.txt
```

## Mandatory APIs

| Method | Path              | Purpose                                   |
|--------|-------------------|--------------------------------------------|
| POST   | /vendors          | Register/replace vendors + strategy for a capability |
| GET    | /vendors          | List configured capabilities/vendors      |
| POST   | /route            | Route a client request to the best vendor |
| GET    | /vendor-metrics   | Live per-vendor latency/success/error stats |
| GET    | /routing-logs     | Routing decision history                  |
| GET    | /health           | Liveness check                            |

## Routing strategies implemented (spec requires minimum 3)

1. **priority** – lowest `priority` number wins.
2. **weighted** – weighted-random selection from `weight`, e.g. 70/30 traffic split.
3. **latency** – vendor with the lowest observed average latency wins.
4. **cost** – vendor with lowest `costPerRequest` wins (used automatically when
   `preferLowCost: true` is set in a request's `requirements`).
5. **round_robin** – cycles evenly through configured vendors.

**Failover** is layered on top of every strategy: the engine builds a ranked
candidate list, always pushes unhealthy vendors to the back, skips vendors
that violate a hard `maxLatencyMs` requirement, and walks down the list on
call failure until one succeeds or all are exhausted. A vendor is marked
unhealthy once its error rate exceeds 20% over at least 5 requests.

## Health-based auto-switch triggers implemented

- Primary vendor down → failure caught, next candidate tried automatically.
- Latency crosses threshold → vendor skipped if avg latency > `maxLatencyMs`.
- Error rate is high → vendor flagged `healthy: false` and deprioritized.
- Vendor does not support required feature → filtered out via `requiredFeature`.

## Standardized response format

Every `/route` call returns the same shape regardless of vendor:

```json
{
  "status": "SUCCESS | FAILURE",
  "vendorUsed": "VendorB",
  "routingReason": "human-readable explanation",
  "latencyMs": 850,
  "cost": 1.2,
  "response": { "...vendor-specific payload, already normalized..." }
}
```

## Agentic AI bonus

`app/agent.py` implements, without requiring an external LLM key so it runs
fully offline for grading:

- **Generate routing config from plain English** — `POST /agent/generate-config`
- **Recommend the best routing strategy** from live metrics — `GET /agent/recommend-strategy/{capability}`
- **Detect unhealthy vendors** from logs/metrics — `GET /agent/unhealthy-vendors`
- **Suggest fallback ordering** — `GET /agent/suggest-fallback/{capability}`

The parsing logic is isolated so it can be swapped for a real Anthropic API
call later without touching the routing engine. See `AI_USAGE.md`.

## Design decisions & trade-offs

- **In-memory storage** was chosen over a database given the time constraint;
  the `Storage` class is written as a small repository so it can be swapped
  for Redis/Postgres without changing `routing_engine.py` or `main.py`.
- **Mock vendor client** (`mock_vendor.py`) simulates latency/failure so the
  platform is fully demoable without real vendor credentials, while keeping
  the interface identical to a real HTTP call — swapping in `httpx.post(...)`
  is a one-function change.
- **Failover is strategy-agnostic**: rather than writing separate failover
  code per strategy, every strategy produces an *ordered candidate list*,
  and one shared failover loop walks that list. This keeps the code
  extensible — adding a 6th strategy only means adding one ranking function.
- **Standardized response envelope** decouples the client from
  vendor-specific response shapes entirely.

## Sample vendor config

See `configs/pan_verification.json` (matches the example in the assignment)
and `configs/ocr.json`.
