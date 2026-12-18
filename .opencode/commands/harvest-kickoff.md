---
description: Start or resume HarvestAI with an evidence-based audit and hackathon-first plan
agent: build
---
Load the relevant skills explicitly: @hackathon-product-scope and @repo-license-audit. Read AGENTS.md, docs/MASTER_PROMPT.md if present, the user's supplied HarvestAI master prompt, and the current repository state. If docs/MASTER_PROMPT.md is absent and no master prompt was supplied in the active request, report that specific missing input rather than guessing.

First inspect the existing codebase and report its real state. Do not assume a blank repository and do not overwrite working code. Launch the repository-auditor and product-demo-reviewer subagents for independent, read-only assessments. Then produce or update:
- REPOSITORY_AUDIT.md (verified URLs, licenses, evidence and limitations)
- PROJECT_STATUS.md (implemented, tested, partial, missing, blocked)
- docs/ARCHITECTURE.md (actual current architecture and agreed interfaces)
- docs/API_CONTRACT.md (first end-to-end workflow contracts)

Prioritize a working farmer listing → buyer discovery/request → farmer decision/order flow with explainable matching. Treat the 55-route list as the full-product target, not the first coding milestone. Do not start broad parallel coding until ownership boundaries and API contracts are defined. Finish with the first small implementation task and exact acceptance tests.

Additional constraints: $ARGUMENTS
