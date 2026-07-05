# AI_USAGE.md

AI assistance (Claude) was used in building this submission, in the following ways:

1. **Scaffolding**: Generating the initial project structure (models, storage,
   routing engine, mock vendor client, FastAPI routes) from the written
   requirements, given the compressed timeline.
2. **Routing strategy design**: Discussing how to implement failover in a
   strategy-agnostic way (ranked candidate list + shared failover loop)
   rather than duplicating failover logic per strategy.
3. **Agent module**: Writing the rule-based natural-language parser for the
   "generate routing config from plain English" bonus feature.
4. **Documentation**: Drafting the README, architecture explanation, and this
   file.

All code was reviewed and tested by running the live FastAPI server and
exercising every endpoint (see Sample API Requests/Responses in the report)
before submission. Business logic decisions — which strategies to implement,
how health/failover thresholds work, and the response envelope shape — were
made by the author based on the assignment spec.
