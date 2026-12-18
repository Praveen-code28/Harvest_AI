---
description: Run HarvestAI verification and request an independent QA/security review
agent: build
---
Load the skills explicitly: @qa-security and @demo-readiness. Inspect git diff/status and the current PROJECT_STATUS.md. Run the relevant backend tests, frontend lint/typecheck/tests, production build and available end-to-end Playwright journey. Launch qa-security-engineer as a read-only subagent to independently review the implementation.

Report exact commands and results. Separate passed, failed, skipped and not-run checks. Fix only clearly bounded issues that do not require an API/schema redesign; otherwise report the issue and proposed patch. Verify farmer listing → buyer search/request → farmer accept/reject → order status. Check that demo data, forecasts and unavailable integrations are labelled honestly. Update PROJECT_STATUS.md with evidence.

Scope: $ARGUMENTS
