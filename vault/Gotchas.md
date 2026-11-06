# Gotchas

- SQLAlchemy `text()` treats `:word` as bind params: strip SQL comments containing JSON (done in migration).
- Terraform S3 backend needs `profile` in backend.hcl or it tries IMDS.
- `git grep` the account ID before commit; `grep -r` previously gave misleading empty output.
- pandas 3: use `pd.concat(..., sort=False)`.
- Cognito access token has no email claim.
- Security groups with circular refs: use standalone `aws_vpc_security_group_*_rule` resources.
