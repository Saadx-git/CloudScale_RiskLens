# Commands

- venv: `.venv/bin/python` (3.12; numpy, pandas, fastapi, sqlalchemy, asyncpg, alembic, pytest, ruff installed)
- tests: `.venv/bin/python -m pytest -q` ; lint: `.venv/bin/ruff check .`
- local DB: `podman start risklens-pg` (user/db risklens, pw localdev, port 5433)
- terraform (infra/envs/dev): `terraform fmt -recursive .. && terraform validate && terraform plan -out=tfplan`
- git trailer on commits: Co-Authored-By line + Claude-Session line from the system reminder.
