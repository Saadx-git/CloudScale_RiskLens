"""Generate docs/architecture.svg (and a PNG via headless Chrome). Run: python3 scripts/make_diagram.py"""
import subprocess
from pathlib import Path

W, H = 1800, 1120
els = []
COL = {"edge": "#d98a00", "compute": "#c9572b", "data": "#2f7fd1", "storage": "#4f9d2d", "serverless": "#a35fd0",
       "msg": "#b4476b", "ml": "#0b6b5c", "ops": "#5b6778", "net": "#7d8b99"}


def box(x, y, w, h, label, kind="net", sub="", dashed=False, fill=None):
    c = COL[kind]
    els.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill or "#ffffff"}" stroke="{c}" stroke-width="2"'
               f'{" stroke-dasharray=\"6 4\"" if dashed else ""}/>')
    els.append(f'<rect x="{x}" y="{y}" width="{w}" height="6" rx="3" fill="{c}"/>')
    els.append(f'<text x="{x + w / 2}" y="{y + h / 2 + (0 if sub else 5)}" text-anchor="middle" font-size="14" font-weight="600" fill="#16202e">{label}</text>')
    if sub:
        els.append(f'<text x="{x + w / 2}" y="{y + h / 2 + 17}" text-anchor="middle" font-size="11" fill="#5b6778">{sub}</text>')


def zone(x, y, w, h, label, stroke="#98a2b3", fill="none", dashed=True):
    els.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2"'
               f'{" stroke-dasharray=\"8 5\"" if dashed else ""}/>')
    els.append(f'<text x="{x + 12}" y="{y + 22}" font-size="14" font-weight="700" fill="{stroke}">{label}</text>')


def arrow(x1, y1, x2, y2, label="", color="#5b6778"):
    els.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2" marker-end="url(#a)"/>')
    if label:
        els.append(f'<text x="{(x1 + x2) / 2 + 4}" y="{(y1 + y2) / 2 - 5}" font-size="11" fill="{color}">{label}</text>')


els.append('<text x="30" y="36" font-size="24" font-weight="800" fill="#16202e">RiskLens on AWS (us-east-1)</text>')
els.append('<text x="30" y="58" font-size="13" fill="#5b6778">Orange = edge, red = compute, blue = data, green = storage, purple = serverless, pink = messaging, teal = AI/ML, grey = operations</text>')

# edge row
box(40, 90, 150, 60, "Browser", "net")
box(260, 90, 170, 60, "Route 53 (optional)", "edge", "custom names, after a domain", dashed=True)
box(500, 90, 190, 60, "CloudFront", "edge", "HTTPS; /, /api/*, /reports/*")
box(780, 90, 150, 60, "S3 frontend", "storage", "OAC")
box(960, 90, 150, 60, "S3 reports", "storage", "signed URLs")
box(1160, 90, 150, 60, "Cognito", "edge", "sign-in, admin group")
box(1360, 90, 190, 60, "API Gateway", "edge", "public GET /market")
arrow(190, 120, 260, 120); arrow(430, 120, 500, 120); arrow(690, 110, 780, 110, "site"); arrow(690, 135, 960, 135, "reports")
arrow(1110, 120, 1160, 120, "")

# VPC
zone(40, 190, 1130, 850, "VPC 10.20.0.0/16 (DNS hostnames on)", "#2f7fd1")
zone(70, 225, 540, 790, "us-east-1a", "#7d8b99")
zone(630, 225, 520, 790, "us-east-1b", "#7d8b99")
# public row
zone(90, 255, 500, 170, "public-a 10.20.0.0/24", "#d98a00", "#fff8ea", False)
box(110, 290, 150, 70, "ALB node", "edge", "sg-alb: 80/443 from anywhere")
box(290, 290, 150, 70, "NAT instance", "net", "t4g.micro, iptables", fill="#ffffff")
box(460, 290, 110, 70, "IGW", "net")
zone(650, 255, 480, 170, "public-b 10.20.1.0/24", "#d98a00", "#fff8ea", False)
box(670, 290, 150, 70, "ALB node", "edge")
# app row
zone(90, 450, 500, 250, "app-a 10.20.10.0/24 (route: NAT + S3 endpoint)", "#c9572b", "#fff3ee", False)
box(110, 490, 170, 80, "EC2 t3.micro", "compute", "FastAPI + risk engine :8000")
box(310, 490, 150, 80, "VPC Lambdas", "serverless", "ingest, csv, worker, market", fill="#ffffff")
box(110, 600, 350, 70, "sg-app: 8000 from ALB; 443 out; 5432 to DB", "ops")
zone(650, 450, 480, 250, "app-b 10.20.11.0/24", "#c9572b", "#fff3ee", False)
box(670, 490, 170, 80, "EC2 t3.micro", "compute", "Auto Scaling 2-4, CPU 50%")
box(860, 490, 150, 80, "VPC Lambdas", "serverless", fill="#ffffff")
# db row
zone(90, 730, 500, 240, "db-a 10.20.20.0/24 (isolated, no route out)", "#2f7fd1", "#eef5fd", False)
box(110, 780, 200, 90, "RDS PostgreSQL 16", "data", "db.t4g.micro, encrypted, SSL only")
box(340, 780, 220, 90, "sg-db: 5432 from app/lambda", "ops")
zone(650, 730, 480, 240, "db-b 10.20.21.0/24 (subnet-group requirement)", "#2f7fd1", "#eef5fd", False)
box(670, 780, 200, 90, "(standby not enabled)", "data", dashed=True)

arrow(560, 150, 200, 292, "/api/* (HTTP)", "#c9572b")
arrow(185, 360, 185, 490, ":8000", "#c9572b")
arrow(745, 360, 745, 490, ":8000", "#c9572b")
arrow(195, 570, 200, 780, "5432", "#2f7fd1")
arrow(385, 570, 280, 790, "5432", "#2f7fd1")
arrow(365, 360, 365, 490, "egress", "#7d8b99")

# right column: regional services
zone(1200, 190, 570, 850, "Regional services (outside the VPC)", "#98a2b3")
box(1230, 235, 250, 60, "EventBridge Scheduler", "serverless", "cron 18:00 PKT Mon-Fri")
box(1510, 235, 230, 60, "Lambda price-fetcher", "serverless", "no VPC, PSX + Frankfurter")
box(1230, 335, 250, 60, "S3 data", "storage", "raw/ prices/ releases/ ml/")
box(1510, 335, 230, 60, "S3 uploads", "storage", "holdings CSV, 7-day expiry")
box(1230, 435, 250, 60, "SQS analysis-jobs", "msg", "visibility 1800 s, DLQ after 3")
box(1510, 435, 230, 60, "SNS risk-alerts / ops-alarms", "msg", "per-user filter policy")
box(1230, 535, 250, 60, "SageMaker serverless", "ml", "XGBoost forecast endpoint (planned)")
box(1510, 535, 230, 60, "Bedrock Converse", "ml", "Claude Haiku 4.5: what-if, narrative")
box(1230, 635, 250, 60, "CloudWatch", "ops", "dashboard + 14 alarms")
box(1510, 635, 230, 60, "AWS Budgets", "ops", "$50 cap, alerts 50/80/100%")
box(1230, 735, 250, 60, "SSM Parameter Store", "ops", "DB password, keys, no SSH")
box(1510, 735, 230, 60, "IAM", "ops", "one least-privilege role per component")
box(1230, 835, 510, 60, "Terraform state in S3 (versioned, locked)", "ops", "bootstrap stack + envs/dev")
arrow(1480, 265, 1510, 265); arrow(1625, 295, 1480, 345, "daily CSV")
arrow(1230, 375, 1010, 505, "S3 events", "#a35fd0")
arrow(1230, 460, 1010, 530, "jobs", "#b4476b")
arrow(1230, 560, 840, 540, "invoke", "#0b6b5c")
arrow(1510, 560, 1010, 545, "", "#0b6b5c")

# bottom legend flows
flows = ["1 Page load: Browser -> CloudFront -> S3 frontend", "2 Sign-in: Cognito hosted login -> JWT on every API call",
         "3 API: CloudFront /api/* -> ALB -> EC2 -> RDS", "4 Daily data: Scheduler -> price-fetcher -> S3 -> ingest -> RDS -> SQS -> worker -> SNS",
         "5 Holdings CSV: presigned PUT -> S3 uploads -> csv-ingest -> RDS", "6 AI: EC2/worker -> NAT -> Bedrock / SageMaker"]
for i, t in enumerate(flows):
    els.append(f'<text x="40" y="{1060 + (i % 3) * 0}" font-size="0"></text>')
for i, t in enumerate(flows):
    els.append(f'<text x="{40 + (i // 3) * 880}" y="{1062 + (i % 3) * 16}" font-size="12" fill="#5b6778">{t}</text>')

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Inter, Arial, sans-serif">'
       '<defs><marker id="a" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="#5b6778"/></marker></defs>'
       f'<rect width="{W}" height="{H}" fill="#f8fafb"/>' + "".join(els) + "</svg>")
out = Path(__file__).resolve().parent.parent / "docs"
(out / "architecture.svg").write_text(svg)
subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", f"--window-size={W},{H}", "--hide-scrollbars",
                f"--screenshot={out / 'architecture.png'}", f"file://{out / 'architecture.svg'}"], check=False,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("wrote", out / "architecture.svg", (out / "architecture.png").exists())
