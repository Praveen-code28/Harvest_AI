---
name: QA and Security Verification
description: Use when testing HarvestAI workflows, API contracts, role permissions, security, integrations or release readiness.
---
# QA and Security Verification

1. Derive tests from acceptance criteria and real user journeys, not only from code structure.
2. Cover farmer listing, buyer search/request, farmer accept/reject, order transitions, stock integrity and role boundaries.
3. Test unauthenticated access, cross-user access, wrong-role actions, invalid payloads, duplicate requests and concurrent stock/order changes.
4. Check UI loading/empty/error/success states, disabled controls, API/network errors and mobile layout.
5. Scan for secrets, unsafe file uploads, excessive CORS, weak password handling, SQL injection risks, missing authorization and sensitive data leakage.
6. Classify findings by severity and provide reproduction steps, file/line references and fixes.
7. Run the actual commands; distinguish not-run, failed, skipped and passed. Never claim “all tests pass” if any suite was not run.
