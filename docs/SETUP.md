# RiskLens: Claude Code, AWS CLI and Terraform Setup (Fedora)

Nov 6, 2026 · @Dua Lipa

## 1. How the Tools Fit Together

Claude Code writes the Terraform and application code and runs safe, read-only commands. You review its plan, then you run `terraform apply`. Terraform turns code into AWS resources using your AWS CLI credentials.

| Tool | Role in RiskLens | Runs where |
| --- | --- | --- |
| **Claude Code** | AI coding agent in the terminal: reads `docs/SPEC.md`, writes code, runs `terraform plan`, tests, read-only AWS CLI checks | Your laptop, inside the repo folder |
| **AWS CLI v2** | Holds credentials (profile `risklens`); used for checks, S3 sync, SSM sessions | Your laptop |
| **Terraform** | Declares every AWS resource as code; `plan` shows the diff, `apply` makes it real, `destroy` tears it down | Your laptop, state stored in S3 |
| **Session Manager plugin** | Shell / port-forward into private EC2 without SSH | Your laptop |
| **Git + GitHub** | Commit history per bolt = AI-DLC evidence | Your laptop + private repo |
| **AI-DLC rules** | AWS's open-source rule files that make Claude Code follow Inception -> Construction -> Operations with approval gates | Inside the repo (`CLAUDE.md` + rule details folder) |

**The loop for every change:** Claude Code proposes -> you approve the plan -> Claude Code writes code + runs `terraform plan` -> you read the plan -> **you** run `terraform apply` -> Claude Code verifies with read-only commands and drafts the log.

**Model provider:** sign Claude Code in with your Claude account. Do not point Claude Code at Amazon Bedrock as its model provider, since that would spend the project's AWS credit on development work.

## 2. Install Tools on Fedora

Every team member runs these once. They take about 15 minutes, and none of them touch AWS.

**Base packages** (Python 3.12 matches the Lambda runtime):

```bash
sudo dnf upgrade --refresh -y
sudo dnf install -y git curl unzip jq make python3.12 python3-pip nodejs npm podman dnf-plugins-core
```

**AWS CLI v2** (official installer; the `aws` from pip is v1 and lacks features):

```bash
cd /tmp
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o awscliv2.zip
unzip -q awscliv2.zip && sudo ./aws/install
aws --version   # expect aws-cli/2.x
```

**Session Manager plugin** (shell into private EC2 without SSH):

```bash
sudo dnf install -y https://s3.amazonaws.com/session-manager-downloads/plugin/latest/linux_64bit/session-manager-plugin.rpm
session-manager-plugin --version
```

**Terraform** (HashiCorp's official repo):

```bash
# Fedora 41+ (dnf5):
sudo dnf config-manager addrepo --from-repofile=https://rpm.releases.hashicorp.com/fedora/hashicorp.repo
# Older Fedora (dnf4) instead:
# sudo dnf config-manager --add-repo https://rpm.releases.hashicorp.com/fedora/hashicorp.repo
sudo dnf install -y terraform
terraform -version   # must be 1.10 or newer (S3-native state locking)
```

If the repo has no build for your Fedora release yet, download the Linux zip from `releases.hashicorp.com/terraform`, unzip it, and move the binary to `/usr/local/bin/`.

**Claude Code** (native installer, no Node needed, auto-updates):

```bash
curl -fsSL https://claude.ai/install.sh | bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc && source ~/.bashrc
claude --version
claude          # first run opens the browser to sign in with your Claude account
```

Install docs: [code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup.md).

**Verify everything:**

```bash
git --version; python3.12 --version; node --version; podman --version
aws --version; session-manager-plugin --version; terraform -version; claude --version
```

## 3. AWS Account, Deployer Identity and CLI Profile

One team member (the account owner) does steps 1-4 in the AWS console. Every member then configures their own CLI profile (step 5).

**1. Confirm the account type.**

- Personal account with credits: follow this guide as written.
- AWS Academy Learner Lab: you cannot create IAM users or roles. Use the lab's temporary credentials (paste them into `~/.aws/credentials` each session) and the provided `LabRole` everywhere. Tell Claude Code this in `CLAUDE.md`.

**2. Region and model access.** Switch the console to **US East (N. Virginia) us-east-1**.

- Bedrock -> Model access (or Model catalog): enable the chosen Claude Haiku-class model and Amazon Nova Lite, and note the exact model ID / inference profile ID.
- Service Quotas -> SageMaker: check that `ml.m5.large for training job usage` and serverless endpoint quotas are above 0. Request an increase now if they are 0.

**3. Create the deployer policy** (IAM -> Policies -> Create -> JSON). Replace `ACCOUNT_ID` and name it `risklens-deployer-policy`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ProjectServices",
      "Effect": "Allow",
      "Action": [
        "ec2:*", "elasticloadbalancing:*", "autoscaling:*", "application-autoscaling:*",
        "rds:*", "s3:*", "cloudfront:*", "lambda:*", "apigateway:*",
        "sqs:*", "sns:*", "cognito-idp:*", "sagemaker:*", "bedrock:*",
        "route53:*", "acm:*", "cloudwatch:*", "logs:*", "budgets:*",
        "scheduler:*", "events:*", "ssm:*", "ce:Get*", "ce:Describe*",
        "kms:DescribeKey", "kms:ListAliases", "sts:GetCallerIdentity", "tag:GetResources"
      ],
      "Resource": "*"
    },
    {
      "Sid": "IamProjectOnly",
      "Effect": "Allow",
      "Action": [
        "iam:CreateRole", "iam:DeleteRole", "iam:GetRole", "iam:UpdateRole", "iam:TagRole", "iam:UntagRole",
        "iam:UpdateAssumeRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies",
        "iam:PutRolePolicy", "iam:GetRolePolicy", "iam:DeleteRolePolicy",
        "iam:AttachRolePolicy", "iam:DetachRolePolicy",
        "iam:CreateInstanceProfile", "iam:DeleteInstanceProfile", "iam:GetInstanceProfile",
        "iam:AddRoleToInstanceProfile", "iam:RemoveRoleFromInstanceProfile",
        "iam:TagInstanceProfile", "iam:ListInstanceProfilesForRole",
        "iam:CreatePolicy", "iam:DeletePolicy", "iam:GetPolicy", "iam:GetPolicyVersion",
        "iam:ListPolicyVersions", "iam:CreatePolicyVersion", "iam:DeletePolicyVersion", "iam:TagPolicy"
      ],
      "Resource": [
        "arn:aws:iam::ACCOUNT_ID:role/risklens-*",
        "arn:aws:iam::ACCOUNT_ID:instance-profile/risklens-*",
        "arn:aws:iam::ACCOUNT_ID:policy/risklens-*"
      ]
    },
    {
      "Sid": "PassProjectRolesOnly",
      "Effect": "Allow",
      "Action": "iam:PassRole",
      "Resource": "arn:aws:iam::ACCOUNT_ID:role/risklens-*"
    },
    {
      "Sid": "ServiceLinkedRoles",
      "Effect": "Allow",
      "Action": "iam:CreateServiceLinkedRole",
      "Resource": "*",
      "Condition": {"StringLike": {"iam:AWSServiceName": [
        "autoscaling.amazonaws.com", "elasticloadbalancing.amazonaws.com",
        "rds.amazonaws.com", "sagemaker.amazonaws.com"
      ]}}
    },
    {
      "Sid": "IamRead",
      "Effect": "Allow",
      "Action": ["iam:ListRoles", "iam:ListPolicies", "iam:GetAccountSummary"],
      "Resource": "*"
    }
  ]
}
```

This is the **human deploy identity**, not an application role. It can create resources across the project's services, but it can only create, modify or pass IAM roles named `risklens-*`. State this distinction in the report, and delete the user at teardown. Every application role stays tightly scoped per spec section 12.

**4. Create the deployer user.** Go to IAM -> Users -> Create `risklens-deployer` (no console access) and attach `risklens-deployer-policy`. Then Security credentials -> Create access key -> "Command Line Interface". Create one key per team member if each runs Terraform, or let one person run all applies (simpler for 2 days).

**5. Configure the CLI profile on each laptop:**

```bash
aws configure --profile risklens
# AWS Access Key ID:     <paste>
# AWS Secret Access Key: <paste>
# Default region name:   us-east-1
# Default output format: json

echo 'export AWS_PROFILE=risklens' >> ~/.bashrc && source ~/.bashrc
aws sts get-caller-identity   # should show .../user/risklens-deployer
```

Keys live only in `~/.aws/credentials`. Never paste them into the repo, chat, Claude Code prompts, screenshots or the video. If a key leaks, deactivate it in IAM immediately and create a new one.

## 4. Terraform Essentials and the Bootstrap Stage

Terraform reads `.tf` files that describe the infrastructure you want, compares them with what exists (recorded in the **state** file), and makes AWS match. You need eight concepts.

| Concept | Meaning | RiskLens example |
| --- | --- | --- |
| Provider | Plugin that talks to a cloud API | `hashicorp/aws` |
| Resource | One thing to create | `aws_vpc.main`, `aws_db_instance.main` |
| Data source | Read something that already exists | `data.aws_caller_identity.me` |
| Variable | Input value | `var.region`, `var.ops_emails` |
| Output | Value exported after apply | ALB DNS name, bucket names |
| Module | Folder of resources reused as one unit | `infra/modules/network` |
| State | Record mapping code to real resource IDs | `s3://risklens-tfstate-<acct>/dev/terraform.tfstate` |
| Plan / apply / destroy | Preview diff / make it real / delete everything | Plan reviewed by a human before every apply |

**Core commands (run inside a Terraform folder):**

```bash
terraform init                 # download providers, connect to state backend
terraform fmt -recursive       # format code
terraform validate             # syntax and reference check
terraform plan -out=tfplan     # preview; read every line marked + ~ -
terraform apply tfplan         # apply exactly the reviewed plan
terraform output               # show outputs
terraform destroy              # delete everything this folder manages
```

In plan output, `+` means create, `~` means update in place, `-/+` means replace (destroy then create), and `-` means destroy. **Stop and ask** before applying any `-/+` or `-` on RDS or S3, since those lose data.

### Bootstrap stage (bolt 0, applied once with local state)

The state bucket must exist before other stages can store state in it, so `infra/bootstrap/` keeps its own state locally and creates the bucket and the budget.

`infra/bootstrap/main.tf`:

```hcl
terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = { source = "hashicorp/aws", version = ">= 5.0" }
  }
}

provider "aws" {
  region = var.region
  default_tags { tags = { Project = "risklens", Env = "dev", ManagedBy = "terraform" } }
}

variable "region"     { default = "us-east-1" }
variable "budget_usd" { type = number }        # your available credit, e.g. 100
variable "ops_emails" { type = list(string) }  # team emails for alerts

data "aws_caller_identity" "me" {}

resource "aws_s3_bucket" "tfstate" {
  bucket = "risklens-tfstate-${data.aws_caller_identity.me.account_id}"
}

resource "aws_s3_bucket_versioning" "tfstate" {
  bucket = aws_s3_bucket.tfstate.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "tfstate" {
  bucket = aws_s3_bucket.tfstate.id
  rule { apply_server_side_encryption_by_default { sse_algorithm = "AES256" } }
}

resource "aws_s3_bucket_public_access_block" "tfstate" {
  bucket                  = aws_s3_bucket.tfstate.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_budgets_budget" "monthly" {
  name         = "risklens-monthly"
  budget_type  = "COST"
  limit_amount = var.budget_usd
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  dynamic "notification" {
    for_each = [50, 80, 100]
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = "ACTUAL"
      subscriber_email_addresses = var.ops_emails
    }
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = var.ops_emails
  }
}

output "state_bucket" { value = aws_s3_bucket.tfstate.bucket }
```

Run it:

```bash
cd infra/bootstrap
cat > terraform.tfvars <<'EOF'
budget_usd = 100
ops_emails = ["you@example.com", "teammate@example.com"]
EOF
terraform init && terraform plan -out=tfplan   # review: 5 to add
terraform apply tfplan
```

Then screenshot Billing -> Budgets showing `risklens-monthly` (rubric evidence that the budget existed from day one). `terraform.tfvars` is gitignored; commit `terraform.tfvars.example` instead. The bootstrap `terraform.tfstate` stays local and gitignored. Keep it until teardown, because destroying the bootstrap later needs it.

### Main stage backend (`infra/envs/dev/`)

`backend.tf`, with the bucket name from the bootstrap output (backend blocks cannot use variables):

```hcl
terraform {
  backend "s3" {
    bucket       = "risklens-tfstate-<ACCOUNT_ID>"
    key          = "dev/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true   # S3-native lock, needs Terraform >= 1.10
  }
}
```

`providers.tf` uses the same `terraform {}` and `provider "aws"` blocks as bootstrap, plus a second aliased provider for CloudFront certificates (already us-east-1 here, so the alias is optional). Run `terraform init` once, commit `.terraform.lock.hcl`, and every later bolt adds a module and wires it in `main.tf`.

## 5. Repo, AI-DLC Rules and Claude Code Configuration

The repo carries three things Claude Code reads automatically: `CLAUDE.md` (AI-DLC workflow rules + project rules), `docs/SPEC.md` (the build spec), and `.claude/settings.json` (what Claude Code may run without asking).

**1. Create and clone the repo**

- GitHub -> New repository -> `risklens`, **Private**, no template
- Settings -> Collaborators -> add Dr. Basharat / TA now (acceptance can take days)

```bash
mkdir -p ~/projects && cd ~/projects
git clone git@github.com:<you>/risklens.git   # or the https URL
cd risklens
mkdir -p docs/bolts docs/screenshots infra/bootstrap infra/envs/dev infra/modules .claude
```

**2. Add the spec.** Open the "RiskLens: Project Spec & Build Plan v2" doc -> export as Markdown -> save it as `docs/SPEC.md`. Re-export whenever the spec changes.

**3. Install the AWS AI-DLC rules.** The official source is [awslabs/aidlc-workflows](https://github.com/awslabs/aidlc-workflows/releases); v1.0.1 is the latest stable release in the rules format.

```bash
git clone --depth 1 --branch v1.0.1 https://github.com/awslabs/aidlc-workflows.git /tmp/aidlc-workflows
ls /tmp/aidlc-workflows   # read the README's Claude Code section for the exact file paths
```

The README's Claude Code instructions copy the core workflow rules into `CLAUDE.md` and the rule-detail files into a hidden folder in the repo. The quickest way is to let Claude Code do it. Start `claude` in the repo and send:

```text
Install the AI-DLC v1 rules for Claude Code from /tmp/aidlc-workflows into this repo,
following that repo's README instructions for Claude Code exactly. Put the core workflow
rules in CLAUDE.md and the rule details where the README says. Do not change anything else.
Show me the resulting file list.
```

AI-DLC then keeps its own working files (requirements, plans, state) in an `aidlc-docs/` folder. Commit that folder, because it is the strongest AI-DLC evidence for the rubric.

**4. Append the project rules to the end of `CLAUDE.md`:**

```markdown
# RiskLens project rules

## Context
- Project: RiskLens, portfolio risk + stress-testing platform (CS-4075 CloudScale semester project).
- The full specification is docs/SPEC.md. Read the relevant sections before every bolt. The spec wins over assumptions; if something is missing or conflicts, ask instead of guessing.
- Build order and acceptance criteria: docs/SPEC.md section 15. Work on one bolt at a time.
- AWS region us-east-1. AWS CLI profile: risklens. Terraform root: infra/envs/dev. Modules: infra/modules/<name>.

## Hard rules
- NEVER run terraform apply, terraform destroy, terraform import, terraform state rm, or any AWS CLI command that creates, modifies or deletes resources. Humans run those. You may run terraform fmt/validate/plan and read-only aws describe/list/get commands.
- NEVER write secrets, access keys, passwords, or account IDs into tracked files. Use SSM Parameter Store, random_password, and *.tfvars (gitignored) with a committed *.tfvars.example.
- IAM: explicit actions and exact resource ARNs only. Never "Action": "*", never AdministratorAccess, Resource "*" only where AWS requires it, with a comment why.
- Every resource named risklens-<thing>; buckets add -<account_id>. Tags via provider default_tags.
- Prefer the cheapest option the spec allows (NAT instance, t3.micro/t4g.micro, single-AZ RDS, serverless inference).
- Python 3.12, FastAPI, SQLAlchemy 2, Pydantic v2; risk_engine uses numpy + pandas only. Frontend React + Vite + TypeScript.
- Write tests for risk_engine and backend services; run them before saying a task is done.

## AI-DLC evidence
- Commit messages: inception(<phase>): ... / construction(<phase>): ... / operations(<phase>): ...
- After a human applies, verify the bolt's acceptance criteria with read-only commands, then draft the AI-DLC-LOG.md entry (template in docs/SPEC.md section 14) and the PR description.
- Record in the log anything the human changed or rejected from your proposal.
```

**5. Create `.claude/settings.json`** (permission rules; check them inside Claude Code with `/permissions`):

```json
{
  "permissions": {
    "allow": [
      "Bash(terraform fmt:*)",
      "Bash(terraform validate:*)",
      "Bash(terraform init:*)",
      "Bash(terraform plan:*)",
      "Bash(terraform output:*)",
      "Bash(aws sts get-caller-identity:*)",
      "Bash(pytest:*)",
      "Bash(npm run build:*)",
      "Bash(git status:*)",
      "Bash(git diff:*)",
      "Bash(git log:*)"
    ],
    "deny": [
      "Bash(terraform apply:*)",
      "Bash(terraform destroy:*)",
      "Bash(terraform import:*)",
      "Bash(terraform state rm:*)",
      "Read(./.env)",
      "Read(./.env.*)",
      "Read(~/.aws/**)"
    ]
  }
}
```

Read-only AWS commands (`aws ec2 describe-...`) are left off the allow list on purpose, so Claude Code asks each time and you see what it queries. Allow specific ones in-session as you get comfortable.

**6. First commit:**

```bash
# create .gitignore first with the entries listed in docs/SPEC.md section 14
git add CLAUDE.md docs/SPEC.md .claude/settings.json .gitignore
git add -A   # include the AI-DLC rule-details folder
git status   # confirm no .env, tfvars, tfstate, or keys are staged
git commit -m "inception(bootstrap): spec, AI-DLC rules, Claude Code config"
git push -u origin main
```

## 6. Running a Bolt with Claude Code

Each bolt is three prompts with two human approval gates between them, plus one human apply. Start every bolt on a fresh branch and a fresh context.

**Controls you will use:**

| Control | What it does |
| --- | --- |
| `claude` (in repo root) | Start a session; it loads `CLAUDE.md` automatically |
| Shift+Tab | Cycle permission modes; use **plan mode** for proposals so nothing is edited until you approve |
| Esc | Stop Claude Code mid-action |
| `/clear` | Fresh context; use it at the start of each bolt |
| `/permissions` | View and edit what may run without asking |

**Step 0: branch**

```bash
git checkout main && git pull
git checkout -b bolt/01-network
claude
```

**Step 1: Inception prompt** (team reads the output together, edits it, then approves)

```text
Using AI-DLC, start Bolt 1: Network.
Read docs/SPEC.md section 4 and the Bolt 1 entry in section 15.
Inception only: write the requirements, acceptance criteria and open questions for this bolt,
then stop for our review. Do not write code yet.
```

**Step 2: Construction prompt** (switch to plan mode first)

```text
Inception approved with these changes: <list, or "none">.
Construction: propose a file-by-file plan for infra/modules/network and the wiring in
infra/envs/dev (resources, variables, outputs). Stop for approval before editing.
```

After you approve the plan:

```text
Plan approved. Implement it. Then in infra/envs/dev run terraform fmt -recursive,
terraform validate, and terraform plan -out=tfplan. Summarize: resources to add/change/destroy,
anything destructive, every security group rule and IAM permission created.
```

**Step 3: Human apply** (in your own terminal, not Claude Code)

```bash
cd infra/envs/dev
terraform show tfplan | less    # read it yourself
terraform apply tfplan
```

**Step 4: Operations prompt**

```text
I applied the plan successfully. Operations: verify every acceptance criterion for Bolt 1
with read-only commands and report pass/fail with evidence. Then update README.md, draft the
AI-DLC-LOG.md entry, and write the PR description. Do not commit.
```

**Step 5: commit + PR**

```bash
git add -A && git status          # no secrets, no tfstate, no tfvars
git commit -m "construction(network): VPC, subnets, NAT instance, security groups"
git push -u origin bolt/01-network  # open PR, teammate reviews, merge
```

Split commits by AI-DLC phase where possible (`inception(...)`, `construction(...)`, `operations(...)`). The rubric reads this history.

**Which spec sections to name in each bolt prompt:**

| Bolt | Spec sections |
| --- | --- |
| 0 Bootstrap | 13 (cost controls), 14, 15 |
| 1 Network | 4 |
| 2 Storage + IAM | 2, 10 (bucket paths), 12 |
| 3 Risk engine + backend (local) | 5, 6, 7 |
| 4 Database + Auth | 5, 7 (auth), 12 |
| 5 Compute | 7 (runtime config), 13 (auto scaling) |
| 6 Messaging + Lambdas | 10, 12 |
| 7 SageMaker | 8, 10 |
| 8 Bedrock | 9 |
| 9 Frontend + CDN + DNS | 11, 3 (flows) |
| 10 Monitoring + tests | 13, 17 (demo) |
| 11 Docs | 17 |

**Bolts with no Terraform** (3, the app parts of 8 and 9): replace the plan/apply steps with "run the tests and start the app locally", for example `pytest` and `uvicorn app.main:app --reload`.

**Team rule:** only one person (role A) runs `terraform apply`. Others work on their branches with their own Claude Code sessions and send plans to role A.

## 7. Daily Commands, Safety Rules and Troubleshooting

**Start / end of every work session:**

```bash
# start
export AWS_PROFILE=risklens && aws sts get-caller-identity
git checkout main && git pull
make resume                     # ASG back to 2, start RDS + NAT (after bolt 5 exists)

# end
make pause                      # ASG to 0, stop RDS + NAT instance
git push
```

**Useful commands:**

```bash
# shell into a private EC2 instance (no SSH)
aws ssm start-session --target i-0123456789abcdef0

# backend logs on that instance
sudo journalctl -u risklens -n 100 --no-pager
sudo tail -n 100 /var/log/cloud-init-output.log

# reach private RDS from your laptop through an instance (needs: sudo dnf install postgresql)
aws ssm start-session --target i-0123456789abcdef0 \
  --document-name AWS-StartPortForwardingSessionToRemoteHost \
  --parameters '{"host":["<rds-endpoint>"],"portNumber":["5432"],"localPortNumber":["15432"]}'
psql -h localhost -p 15432 -U risklens risklens

# daily spend so far this month
aws ce get-cost-and-usage --time-period Start=2026-11-01,End=2026-11-10 \
  --granularity DAILY --metrics UnblendedCost

# everything tagged for the project (teardown check)
aws resourcegroupstaggingapi get-resources --tag-filters Key=Project,Values=risklens
```

**Safety rules:**

- Only role A runs `terraform apply`, and only a plan file they have read
- Never apply a plan with `-/+` or `-` on RDS or S3 without the team agreeing
- Before every commit: `git diff --staged` and check for keys, passwords, account IDs, `.tfstate`, `.tfvars`, `.env`
- If a secret was ever committed: deactivate the key in IAM immediately (removing it from Git history is not enough)
- Blur account ID, emails and ARNs in screenshots and the video
- Run `make pause` whenever nobody is working; check Cost Explorer each morning

**Troubleshooting:**

| Symptom | Fix |
| --- | --- |
| `claude: command not found` | Add `~/.local/bin` to PATH (section 2), open a new terminal |
| `Error acquiring the state lock` | Someone else is running Terraform; wait. Use `terraform force-unlock <ID>` only if you are sure no run is active |
| `AccessDenied` on `iam:CreateRole` | Role name must start with `risklens-` (deployer policy scope) |
| Bedrock `AccessDeniedException` or "model not found" | Model access not enabled in us-east-1, or the model needs its inference profile ID instead of the base model ID |
| SageMaker `ResourceLimitExceeded` | Quota for that instance type is 0; request an increase in Service Quotas, or use a smaller listed type |
| Lambda in VPC times out calling AWS APIs | `rt-app` missing the 0.0.0.0/0 route to the NAT instance, NAT `source_dest_check` not disabled, or sg-lambda egress 443 missing |
| ALB targets unhealthy | SSM into the instance; check `cloud-init-output.log` and `journalctl -u risklens`; confirm `/healthz` on port 8000 and sg-app allows 8000 from sg-alb |
| ACM certificate stuck "Pending validation" | DNS validation CNAMEs must be in the hosted zone, and the domain's registrar must use the hosted zone's 4 name servers |
| `terraform destroy` fails with `BucketNotEmpty` | Versioned objects remain; set `force_destroy = true`, apply, then destroy |
| HashiCorp dnf repo 404 on a new Fedora release | Install Terraform from the official zip (section 2) |
