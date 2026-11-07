# Gotchas

- SQLAlchemy `text()` treats `:word` as bind params: strip SQL comments containing JSON (done in migration).
- Terraform S3 backend needs `profile` in backend.hcl or it tries IMDS.
- `git grep` the account ID before commit; `grep -r` previously gave misleading empty output.
- Run `terraform fmt -recursive infra` (the whole infra folder; `..` from envs/dev misses modules) before committing: CI fails on fmt.
- pandas 3: use `pd.concat(..., sort=False)`.
- Cognito access token has no email claim.
- Security groups with circular refs: use standalone `aws_vpc_security_group_*_rule` resources.
- pg8000 native: cast params explicitly (`CAST(:d AS date) - 10`), else date arithmetic is typed integer.
- pytest: two `conftest.py` files clash in default import mode; use `--import-mode=importlib` (set) and shared helpers via pythonpath (`tests/`, `backend/tests`).
- Cognito managed login branding (aws_cognito_managed_login_branding) always shows a 1-change plan (settings/settings_all read-back quirk); harmless. Logo asset must be 1:1..4:1; Cognito rejects unknown settings properties (e.g. input.darkMode.hover).
