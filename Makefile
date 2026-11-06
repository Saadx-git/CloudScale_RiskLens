.PHONY: build-lambdas release-backend deploy-frontend train nightly pause resume test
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
train nightly:
	@echo "$@: not implemented yet (see docs/SPEC.md section 16/17)"; exit 1
test:
	python3.12 -m pytest tests backend/tests
