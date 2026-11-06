# RiskLens memory map (read this first)

Compact working memory for Claude Code. Read **[[Status]]** then only the notes you need; open `docs/SPEC.md` sections on demand (see [[Spec-Map]]) instead of the whole 990-line spec. Update [[Status]] at the end of every step.

- [[Status]] - what is done / in progress / next / waiting on user
- [[Decisions]] - deviations from the spec and user choices
- [[Spec-Map]] - which SPEC.md lines hold what
- [[Infra]] - Terraform modules, apply state, resource names
- [[Backend]] - FastAPI routes, services, how to run/test
- [[Risk-Engine]] - function signatures and conventions
- [[Data-Model]] - tables and gotchas
- [[Commands]] - copy-paste commands
- [[Gotchas]] - things that bit us

Rules in short: apply/mutating AWS only after explicit user approval; never destroy; no secrets/account IDs in tracked files; IAM explicit actions; cheapest option; deadline Sun 2026-11-08 12:00 PKT; budget $50.
