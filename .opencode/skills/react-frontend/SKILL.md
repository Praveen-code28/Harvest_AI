---
name: React Frontend Engineering
description: Use when implementing or reviewing HarvestAI React, Vite, TypeScript, Tailwind, dashboards, forms, navigation or API integration.
---
# React Frontend Engineering

1. Inspect existing UI patterns, router, API client, package scripts and design tokens before changing architecture.
2. Use typed API contracts; do not invent endpoint paths or response fields. Ask the lead to resolve contract gaps.
3. Build reusable components and role-specific navigation without cloning whole page trees.
4. Forms need client validation plus backend validation, accessible labels, useful field errors and submission/loading states.
5. Every data view must include loading, empty, error and success states. Show demo-data labels where applicable.
6. No fake KPIs, random chart values, fabricated live status, dead controls or buttons that only show a toast.
7. Test responsive layouts at mobile/tablet/desktop sizes and verify keyboard/accessibility basics.
8. Use Playwright to exercise actual workflows and inspect console/network failures where available.
9. Run lint, typecheck, tests and production build; report exact results.
