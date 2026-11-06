# Decisions and deviations

- Solo build (spec assumes 2 people). Docs copied to `docs/SPEC.md`, `docs/SETUP.md`.
- Budget $50 (SETUP example said $100). Budget emails -> user's university email (kept in gitignored tfvars).
- CLAUDE.md: `terraform apply` / mutating AWS allowed ONLY after explicit in-session user approval. Destroy/import/state rm forbidden. AI-DLC rule install skipped.
- Account ID kept out of tracked files: `infra/envs/dev/backend.hcl` (gitignored) holds bucket + profile; init with `terraform init -backend-config=backend.hcl`.
- AWS CLI identity is IAM user `Saad_RiskLens` (not `risklens-deployer`): IAM perms may be insufficient - watch for AccessDenied.
- NAT instance role `risklens-nat` is created inside the network module (not iam module) for SSM access.
- Backend uses raw SQL via SQLAlchemy `text()` (no ORM `models.py`); schema in `backend/app/schema.sql` = spec section 7 verbatim; Alembic migration strips `--` comments.
- Presigned PUT cannot enforce 1 MB: size limit enforced in csv-ingest instead.
- Ad-hoc (unsaved) stress runs are not stored in `stress_results` (scenario_id is NOT NULL); only saved scenarios are.
- Auth: access tokens have no email claim -> backend calls Cognito GetUser once at first sign-in. `DEV_AUTH=1` (local only) accepts `Bearer dev:<sub>:<email>[:admin]`.
- TBILL has no feed: backfill/normalize + sample data must write TBILL = 100 for every date.
- Model split: Opus for hard design/planning when needed, Sonnet implements (user request).
