.PHONY: build-lambdas release-backend deploy-frontend train evaluate nightly pause resume test
build-lambdas:
	.venv/bin/python scripts/build_lambdas.py
release-backend:
	.venv/bin/python scripts/build_release.py
pause:
	./scripts/pause.sh
resume:
	./scripts/resume.sh
deploy-frontend:
	cd frontend && npm ci && npm run build
	./scripts/deploy_frontend.sh
train:
	.venv/bin/python ml/build_dataset.py --upload && .venv/bin/python ml/train.py
evaluate:
	.venv/bin/python ml/evaluate.py
nightly:
	@echo "$@: not implemented yet (see docs/SPEC.md section 16/17)"; exit 1
test:
	python3.12 -m pytest tests backend/tests

# Operational drills (docs/RUNBOOK.md). Add ARGS=--dry-run to preview; each needs the stack resumed.
.PHONY: drill-load drill-dlq drill-crash
drill-load:
	.venv/bin/python scripts/drills/load_test.py $(ARGS)
drill-dlq:
	.venv/bin/python scripts/drills/dlq_drill.py $(ARGS)
drill-crash:
	.venv/bin/python scripts/drills/crash_day.py $(ARGS)
