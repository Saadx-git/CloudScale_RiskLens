# AI-DLC Log

One entry per bolt (template: docs/SPEC.md section 16).

## Bolt 0: Bootstrap (2026-11-06)
- Inception: read docs/SPEC.md + docs/SETUP.md; solo build (spec assumes two members); spec section 17 is the build order.
- Construction: repo skeleton (spec section 16), CLAUDE.md, `infra/bootstrap` (state bucket + budget), `infra/envs/dev` S3 backend via gitignored `backend.hcl` (no account ID in tracked files). terraform plan 6 add / 0 change / 0 destroy; applied after explicit user approval.
- Changes from AI proposal / user decisions: budget fixed at $50 (SETUP example used $100); budget alerts go to the user's university email; CLAUDE.md rule changed from "humans run apply" to "apply only after explicit in-session approval" per the user's instruction; added a TLS-only bucket policy to the state bucket (spec section 14); docs moved to docs/SPEC.md and docs/SETUP.md; AI-DLC rule install skipped per user.
- Operations: state bucket versioned + SSE-S3 + public access blocked; budget `risklens-monthly` $50 with ACTUAL 50/80/100% and FORECASTED 100%; `terraform init` + plan in envs/dev works on the S3 backend (lockfile acquired). Dated budget screenshot for the report still to be taken by the user (console).
- Not done in bolt 0 (need the user): Bedrock model access, SageMaker quota check, GitHub repo + instructor invite, DNS NS-record check. Note: CLI identity is IAM user Saad_RiskLens, not `risklens-deployer`.
- Notes for next bolt: bolt 1 network.

## Bolt 1: Network (2026-11-06)
- Inception/Construction: `infra/modules/network` (VPC, 6 subnets, IGW, NAT instance, 3 route tables, S3 gateway endpoint, 5 SGs, `risklens-nat` role). Plan 43 add / 0 change / 0 destroy, applied by Claude after the user's explicit approval.
- Changes from AI proposal: first apply failed on `t4g.nano` ("not eligible for Free Tier" on this account); switched the NAT to `t4g.micro` (cheapest allowed arm64), re-planned (2 add) and applied. Also applied with `-target=module.network` so unfinished modules were not included.
- Operations: 6 subnets in 2 AZs; `rt-db` local route only; only `sg-alb` has a 0.0.0.0/0 ingress; `sg-db` no egress; NAT running (source/dest check off, IMDSv2 required) and Online in SSM. Throwaway-instance test in app-a deferred: the first ASG instances prove app-subnet egress.
- Notes for next bolt: this account only permits Free-Tier instance types (t3.micro, t4g.micro/small, t3.small, c7i-flex.large ...). RDS db.t4g.micro still to be confirmed.

## Bolt 2: Storage + IAM (2026-11-06)
- Construction: `modules/iam` (9 roles, explicit actions/ARNs, ARNs built from deterministic names so IAM precedes resources) and `modules/storage` (4 buckets). Targeted plan 45 add / 0 change / 0 destroy; applied by Claude after the user's explicit approval.
- Design notes: frontend/reports bucket policies (OAC + TLS-only) are deferred to the cdn module because a bucket has one policy; Bedrock statement is omitted until `bedrock_resource_arns` is set.
- Operations: versioning on uploads/reports/data; lifecycle rules present (uploads expire 7 d, reports tiering, data raw->IA); BPA on all 4; scan of all `risklens-*` role policies found no wildcard actions and no AdministratorAccess.
