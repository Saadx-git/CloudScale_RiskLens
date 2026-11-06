# RiskLens

Portfolio risk and forecast lab for Pakistani retail investors (CS-4075 CloudScale project) on AWS.
Full specification: [docs/SPEC.md](docs/SPEC.md). Tooling guide: [docs/SETUP.md](docs/SETUP.md).

## Architecture
See docs/SPEC.md section 4 (diagram to be added at `docs/architecture.png`).

## Setup
1. AWS CLI profile `risklens` (us-east-1), Terraform >= 1.10, Python 3.12, Node.
2. `cd infra/bootstrap && cp terraform.tfvars.example terraform.tfvars` then edit; `terraform init && terraform apply`.
3. Further stages: `infra/envs/dev`.

## Deploy
`make` targets: see Makefile.

## Data sources
PSX Market Watch (daily), historical dataset (TBD), Frankfurter API (gold, FX).

## Bedrock model
Model ID: TBD (recorded in bolt 0 / 9).

## Teardown
See docs/SPEC.md section 19.

*Analytical output, not investment advice.*
