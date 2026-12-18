---
name: Hackathon Product Scoping
description: Use when turning HarvestAI's broad 55-route specification into a feasible hackathon MVP, prioritizing workflows and judging value.
---
# Hackathon Product Scoping

Prioritize a complete vertical slice over route count.

## MVP workflow
- Farmer registers/signs in and creates a perishable produce lot.
- Buyer discovers lots with crop/location/quantity/urgency filters and submits a request.
- Farmer accepts/rejects; order state is persisted and visible to both roles.
- Explainable matching scores candidate buyers and exposes why each match is recommended.
- At-risk surplus is highlighted with a concrete next action; show storage/transport only if provider/capacity data exists.
- Admin sees real database-backed demo activity and can distinguish seed data from live records.

## Prioritization test
Score each proposed feature by: impact on avoidable loss, demo clarity, feasibility, dependency risk and evidence/data availability. Build only features that support the main journey or materially improve its proof.

## Scope guardrails
- Keep the 55-route target as a full-product backlog, not a reason to make empty pages.
- Prefer 4 roles (farmer, buyer, logistics/storage provider, admin) for the first slice; expand roles later.
- Prefer simple explainable rules over an unjustified “AI” label.
- No live price/forecast claims without dated, sourced observations and evaluation.
- Every sprint slice must be runnable and demonstrable end-to-end.

## Required output
A prioritized Now/Next/Later list, one core demo journey, acceptance criteria, dependencies, risks and an explicit list of deferred requirements.
