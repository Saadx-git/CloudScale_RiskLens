# AI-DLC Log

One entry per bolt (template: docs/SPEC.md section 16).

## Bolt 0: Bootstrap (2026-11-06)
- Inception: read docs/SPEC.md + docs/SETUP.md; solo build (spec assumes two members); spec section 17 is the build order.
- Construction: repo skeleton (spec section 16), CLAUDE.md, `infra/bootstrap` (state bucket + budget), `infra/envs/dev` S3 backend via gitignored `backend.hcl` (no account ID in tracked files). terraform plan 6 add / 0 change / 0 destroy; applied after explicit user approval.
- Changes from AI proposal / user decisions: budget fixed at $50 (SETUP example used $100); budget alerts go to the user's university email; CLAUDE.md rule changed from "humans run apply" to "apply only after explicit in-session approval" per the user's instruction; added a TLS-only bucket policy to the state bucket (spec section 14); docs moved to docs/SPEC.md and docs/SETUP.md; AI-DLC rule install skipped per user.
- Operations: state bucket versioned + SSE-S3 + public access blocked; budget `risklens-monthly` $50 with ACTUAL 50/80/100% and FORECASTED 100%; `terraform init` + plan in envs/dev works on the S3 backend (lockfile acquired). Dated budget screenshot for the report still to be taken by the user (console).
- Not done in bolt 0 (need the user): Bedrock model access, SageMaker quota check, GitHub repo + instructor invite, DNS NS-record check. Note: CLI identity is IAM user Saad_RiskLens, not `risklens-deployer`.
- Notes for next bolt: bolt 1 network.
