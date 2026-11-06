# RiskLens project rules

## Context
- Project: RiskLens, portfolio risk + stress-testing platform (CS-4075 CloudScale semester project). Solo build.
- The full specification is docs/SPEC.md. Read the relevant sections before every bolt. The spec wins over assumptions; if something is missing or conflicts, ask instead of guessing.
- Build order and acceptance criteria: docs/SPEC.md section 17. Work on one bolt at a time.
- AWS region us-east-1. AWS CLI profile: risklens. Terraform root: infra/envs/dev. Modules: infra/modules/<name>.
- Deadline: Sunday 8 Nov 2026 12:00 PKT. Total AWS spend under $50.

## Memory map (save tokens)
- Start every session by reading `vault/00-Index.md` and `vault/Status.md` (Obsidian vault, plain markdown). Read `docs/SPEC.md` only by section via `vault/Spec-Map.md`.
- At the end of every step update `vault/Status.md` (and Decisions/Gotchas when relevant).

## Hard rules
- NEVER run terraform destroy, terraform import, terraform state rm. `terraform apply` and any AWS CLI command that creates, modifies or deletes resources run ONLY after the user explicitly approves that specific action in-session (show a plan summary first). Read-only describe/list/get commands, fmt, validate and plan are fine.
- NEVER write secrets, access keys, passwords, or account IDs into tracked files. Use SSM Parameter Store, random_password, and *.tfvars (gitignored) with a committed *.tfvars.example.
- IAM: explicit actions and exact resource ARNs only. Never "Action": "*", never AdministratorAccess, Resource "*" only where AWS requires it, with a comment why.
- Every resource named risklens-<thing>; buckets add -<account_id>. Tags via provider default_tags.
- Prefer the cheapest option the spec allows (NAT instance, t3.micro/t4g.micro, single-AZ RDS, serverless inference).
- Python 3.12, FastAPI, SQLAlchemy 2, Pydantic v2; risk_engine uses numpy + pandas only. Frontend React + Vite + TypeScript.
- Write tests for risk_engine and backend services; run them before saying a task is done.

## AI-DLC evidence
- Commit messages: inception(<phase>): ... / construction(<phase>): ... / operations(<phase>): ... (or "<phase>: ..." for small steps).
- After an apply, verify the bolt's acceptance criteria with read-only commands, then append to AI-DLC-LOG.md (template in docs/SPEC.md section 16).
- Record in the log anything the user changed or rejected from your proposal.
