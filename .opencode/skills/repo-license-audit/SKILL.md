---
name: Repository and License Audit
description: Use when discovering, evaluating or reusing third-party GitHub repositories and dependencies for HarvestAI.
---
# Repository and License Audit

1. Verify the exact canonical repository URL, owner/organization and default branch. A project name alone is not enough.
2. Inspect README, directory tree, package manifests, backend/frontend entry points, database migrations/schema, API routes, tests, CI and deployment files. Do not call a README-only review a complete audit.
3. Find and read LICENSE (and relevant notices). If missing, ambiguous or incompatible, mark reuse as blocked pending review. Do not assume permissive licensing.
4. Check transitive dependencies and note obvious obsolete, vulnerable or abandoned packages; distinguish a quick scan from a formal security audit.
5. Summarize reusable product ideas separately from code that could legally/technically be reused.
6. Preserve copyright/attribution notices and record source paths/commit or tag inspected.
7. Produce a table: repository, verified URL, license, architecture, useful features, risks, reuse decision, evidence.
8. If URL, source or license cannot be verified, say so explicitly and implement independently.
