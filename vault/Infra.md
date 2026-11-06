# Infra

Root: `infra/envs/dev` (init: `terraform init -backend-config=backend.hcl`). Profile `risklens`, us-east-1.
State bucket: `risklens-tfstate-<acct>` (bootstrap, local state in infra/bootstrap, gitignored).
Apply order: network -> iam -> storage -> database -> auth -> messaging -> compute -> lambdas -> scheduler -> ml -> api_gateway -> cdn -> dns -> monitoring.

| Module | Code | Applied |
|---|---|---|
| bootstrap | yes | YES (6 resources) |
| network | yes (43 resources) | YES, verified |
| iam, storage | written, wired | no (next) |
| others | empty (.gitkeep) | no |

Network outputs: vpc_id, public/app/db_subnet_ids, sg_{alb,app,lambda,db,nat}_id, nat_instance_id, rt_db_id.
Cost while running: NAT t4g.nano + public IPv4 ~ $0.01/h. `make pause` stops it (not yet implemented).
