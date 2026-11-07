"""Inline-SVG diagram helpers for the architecture guide. Colors come from CSS classes (theme tokens), so diagrams follow light/dark."""

CAT = {"edge": "c-edge", "compute": "c-compute", "data": "c-data", "storage": "c-storage", "serverless": "c-fn",
       "msg": "c-msg", "ai": "c-ai", "ops": "c-ops", "net": "c-net", "user": "c-user"}


class Svg:
    def __init__(self, w, h, label):
        self.w, self.h, self.label, self.p = w, h, label, []

    def zone(self, x, y, w, h, title, kind="net", fill=False):
        self.p.append(f'<rect class="zone z-{kind}{" zf" if fill else ""}" x="{x}" y="{y}" width="{w}" height="{h}" rx="12"/>')
        self.p.append(f'<text class="zt t-{kind}" x="{x + 12}" y="{y + 20}">{title}</text>')

    def box(self, x, y, w, h, title, sub="", kind="net", dashed=False):
        self.p.append(f'<g class="bx {CAT[kind]}{" dash" if dashed else ""}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>'
                      f'<rect class="bar" x="{x}" y="{y}" width="{w}" height="5" rx="2"/>'
                      f'<text class="bt" x="{x + w / 2}" y="{y + h / 2 + (0 if sub else 5)}" text-anchor="middle">{title}</text>'
                      + (f'<text class="bs" x="{x + w / 2}" y="{y + h / 2 + 15}" text-anchor="middle">{sub}</text>' if sub else "")
                      + "</g>")

    def arrow(self, x1, y1, x2, y2, label="", n=None, dashed=False):
        self.p.append(f'<line class="ar{" ard" if dashed else ""}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" marker-end="url(#ah)"/>')
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        if label:
            self.p.append(f'<text class="al" x="{mx + 4}" y="{my - 5}">{label}</text>')
        if n is not None:
            self.p.append(f'<circle class="nb" cx="{mx}" cy="{my}" r="11"/><text class="nt" x="{mx}" y="{my + 4}" text-anchor="middle">{n}</text>')

    def text(self, x, y, s, cls="al"):
        self.p.append(f'<text class="{cls}" x="{x}" y="{y}">{s}</text>')

    def render(self):
        return (f'<figure class="dia"><div class="scroll"><svg viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" role="img" '
                f'aria-label="{self.label}"><defs><marker id="ah" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
                '<path d="M0,0 L10,4 L0,8 z" class="ahead"/></marker></defs>' + "".join(self.p) + "</svg></div>"
                f"<figcaption>{self.label}</figcaption></figure>")


def master() -> str:
    s = Svg(1160, 790, "The whole system: who talks to whom (numbers match the user-flow steps)")
    s.box(20, 20, 130, 54, "User's browser", "React app", "user")
    s.box(210, 20, 150, 54, "CloudFront", "HTTPS front door", "edge")
    s.box(420, 20, 130, 54, "S3 frontend", "site files", "storage")
    s.box(590, 20, 130, 54, "Cognito", "sign-in, tokens", "edge")
    s.box(760, 20, 150, 54, "API Gateway", "public GET /market", "edge")
    s.box(950, 20, 190, 54, "S3 reports", "PDF, signed links", "storage")
    s.arrow(150, 47, 210, 47, "", 1)
    s.arrow(360, 40, 420, 40)
    s.arrow(150, 30, 590, 30, "")
    s.zone(20, 100, 760, 670, "VPC 10.20.0.0/16 (private network)", "data")
    s.zone(40, 130, 340, 620, "Availability zone A", "net")
    s.zone(400, 130, 360, 620, "Availability zone B", "net")
    s.zone(55, 155, 310, 110, "public subnet", "edge", True)
    s.box(70, 188, 130, 56, "ALB node", "load balancer", "edge")
    s.box(215, 188, 135, 56, "NAT instance", "outbound only", "net")
    s.zone(415, 155, 330, 110, "public subnet", "edge", True)
    s.box(430, 188, 130, 56, "ALB node", "load balancer", "edge")
    s.zone(55, 285, 310, 200, "private app subnet", "compute", True)
    s.box(70, 318, 150, 70, "EC2 server", "FastAPI + risk engine", "compute")
    s.box(235, 318, 115, 70, "VPC Lambdas", "ingest, worker", "serverless")
    s.zone(415, 285, 330, 200, "private app subnet", "compute", True)
    s.box(430, 318, 150, 70, "EC2 server", "Auto Scaling 2 to 4", "compute")
    s.box(595, 318, 130, 70, "VPC Lambdas", "", "serverless")
    s.zone(55, 505, 310, 215, "isolated database subnet", "data", True)
    s.box(70, 545, 200, 80, "RDS PostgreSQL", "all app data, encrypted", "data")
    s.zone(415, 505, 330, 215, "isolated database subnet", "data", True)
    s.box(430, 545, 200, 80, "(standby slot, unused)", "single-AZ to save cost", "data", True)
    s.arrow(135, 74, 135, 188, "", None)
    s.arrow(285, 74, 135, 190, "/api/*", 2)
    s.arrow(135, 244, 135, 318, ":8000", 3)
    s.arrow(495, 244, 495, 318, ":8000")
    s.arrow(170, 388, 170, 545, "5432", 4)
    s.arrow(290, 388, 230, 548, "5432")
    s.zone(810, 100, 330, 670, "AWS services outside the VPC", "net")
    s.box(830, 135, 140, 56, "EventBridge", "schedule (paused)", "serverless")
    s.box(990, 135, 130, 56, "price-fetcher", "unused for PSX", "serverless")
    s.box(830, 225, 140, 56, "S3 data", "prices, ML, releases", "storage")
    s.box(990, 225, 130, 56, "S3 uploads", "holdings CSV", "storage")
    s.box(830, 315, 140, 56, "SQS + DLQ", "job queue", "msg")
    s.box(990, 315, 130, 56, "SNS", "alerts, alarms", "msg")
    s.box(830, 405, 140, 56, "Bedrock", "Nova 2 Lite / Nova Lite", "ai")
    s.box(990, 405, 130, 56, "SageMaker", "forecast endpoint", "ai")
    s.box(830, 495, 140, 56, "CloudWatch", "logs, alarms", "ops")
    s.box(990, 495, 130, 56, "SSM", "secrets, no SSH", "ops")
    s.box(830, 585, 140, 56, "IAM", "1 role / component", "ops")
    s.box(990, 585, 130, 56, "Budgets", "$50 cap", "ops")
    s.box(830, 675, 290, 56, "Terraform state in S3", "versioned + locked", "ops")
    s.arrow(970, 163, 990, 163)
    s.arrow(1055, 191, 920, 225, "daily CSV", 5)
    s.arrow(830, 250, 725, 330, "S3 event", 6)
    s.arrow(830, 343, 700, 360, "jobs", 7)
    s.arrow(830, 433, 585, 372, "NAT", 8)
    return s.render()


def request_flow() -> str:
    s = Svg(1160, 560, "One dashboard request, end to end (sign-in, then the risk page)")
    cols = [("Browser", 80), ("CloudFront", 260), ("Cognito", 430), ("ALB", 590), ("EC2 / FastAPI", 770), ("RDS", 960), ("Risk engine", 1090)]
    for name, x in cols:
        s.box(x - 62, 15, 124, 40, name, "", "user" if name == "Browser" else "compute")
        s.p.append(f'<line class="life" x1="{x}" y1="55" x2="{x}" y2="540"/>')
    def msg(y, a, b, text, back=False):
        xa, xb = dict(cols)[a], dict(cols)[b]
        s.p.append(f'<line class="ar{" ard" if back else ""}" x1="{xa}" y1="{y}" x2="{xb}" y2="{y}" marker-end="url(#ah)"/>')
        s.p.append(f'<text class="al" x="{min(xa, xb) + 8}" y="{y - 6}">{text}</text>')
    msg(85, "Browser", "CloudFront", "1 GET / (index.html + config.json)")
    msg(110, "CloudFront", "Browser", "page shell from S3", True)
    msg(140, "Browser", "Cognito", "2 redirect to managed login v2 (PKCE)")
    msg(165, "Cognito", "Browser", "login, then code, then access token", True)
    msg(200, "Browser", "CloudFront", "3 GET /api/v1/portfolios/{id}/risk + Bearer token")
    msg(225, "CloudFront", "ALB", "/api/* forwarded (HTTP)")
    msg(250, "ALB", "EC2 / FastAPI", "picks a healthy server")
    msg(285, "EC2 / FastAPI", "Cognito", "4 verify JWT with the pool's public keys (cached)")
    msg(320, "EC2 / FastAPI", "RDS", "5 holdings + price history")
    msg(345, "RDS", "EC2 / FastAPI", "rows", True)
    msg(380, "EC2 / FastAPI", "Risk engine", "6 vol, VaR, beta, drawdown, heatmap")
    msg(405, "Risk engine", "EC2 / FastAPI", "numbers (as of the latest date)", True)
    msg(440, "EC2 / FastAPI", "RDS", "7 save today's risk snapshot")
    msg(480, "EC2 / FastAPI", "Browser", "8 JSON, charts render (back through ALB + CloudFront)", True)
    s.text(20, 530, "Prices are cached in the server process for an hour, so most risk calls skip the first database read.", "al")
    return s.render()


def daily_pipeline() -> str:
    s = Svg(1160, 330, "Daily data pipeline: from PSX to the nightly risk snapshot and alert email")
    xs = [20, 190, 360, 530, 700, 870]
    names = [("PSX portal", "Market Watch page", "user"), ("Your laptop", "fetch_daily.py (cron)", "serverless"),
             ("S3 data", "prices/daily/DATE.csv", "storage"), ("prices-ingest", "validate + upsert", "serverless"),
             ("RDS", "prices table", "data"), ("SQS 'nightly'", "starts the job", "msg")]
    for x, (a, b, k) in zip(xs, names):
        s.box(x, 40, 150, 70, a, b, k)
    for i in range(5):
        s.arrow(xs[i] + 150, 75, xs[i + 1], 75, "", i + 1)
    s.box(870, 170, 150, 70, "analysis-worker", "nightly job", "serverless")
    s.arrow(945, 110, 945, 170, "", 6)
    s.box(1030, 170, 110, 70, "SNS", "alert email", "msg")
    s.arrow(1020, 205, 1030, 205)
    s.box(700, 170, 150, 70, "RDS", "regime, snapshots", "data")
    s.arrow(870, 205, 850, 205)
    s.box(530, 170, 150, 70, "Dashboard", "history chart, regime badge", "user")
    s.arrow(700, 205, 680, 205, "", 7)
    s.text(20, 280, "PSX refuses AWS IPs, so the laptop uploads the file; while the stack is paused it is parked under pending/daily/ and resume.sh moves it in. Holiday safe: the fetcher reads the real market date from the portal and skips a day already loaded. Bad files are rejected, never half-loaded.", "al")
    s.text(20, 300, "A one-day move beyond 11% on a stock is flagged 'suspect' (likely a split or bonus) and left out of every return calculation.", "al")
    return s.render()


def jobs_pipeline() -> str:
    s = Svg(1160, 330, "Background jobs: Monte Carlo, all-scenario stress, PDF report")
    s.box(20, 40, 150, 70, "Browser", "'Run Monte Carlo'", "user")
    s.box(210, 40, 150, 70, "EC2 / FastAPI", "POST /jobs", "compute")
    s.box(400, 40, 150, 70, "RDS", "jobs row: queued", "data")
    s.box(590, 40, 150, 70, "SQS", "job message", "msg")
    s.box(780, 40, 170, 70, "analysis-worker", "runs the job", "serverless")
    s.box(990, 40, 150, 70, "RDS / S3", "result or PDF", "data")
    s.arrow(170, 75, 210, 75, "", 1); s.arrow(360, 75, 400, 75, "", 2)  # noqa: E702
    s.arrow(360, 60, 590, 60, "", None, True)
    s.arrow(740, 75, 780, 75, "", 3); s.arrow(950, 75, 990, 75, "", 4)  # noqa: E702
    s.box(780, 170, 170, 70, "SQS dead-letter", "after 3 failed tries", "msg")
    s.arrow(865, 110, 865, 170, "fails", None, True)
    s.box(990, 170, 150, 70, "CloudWatch alarm", "email to ops", "ops")
    s.arrow(950, 205, 990, 205)
    s.box(20, 170, 150, 70, "Browser polls", "GET /jobs/{id} every 2 s", "user")
    s.arrow(170, 205, 400, 110, "status", 5, True)
    s.text(20, 280, "The browser never waits on the heavy work: the API answers '202 queued' at once and the page polls until the job is done.", "al")
    s.text(20, 300, "Reports are PDFs in S3; the download link is a 15-minute CloudFront signed URL.", "al")
    return s.render()


def network() -> str:
    s = Svg(1160, 330, "Network: what can reach what")
    s.box(20, 30, 150, 60, "Internet", "", "user")
    s.box(220, 30, 150, 60, "sg-alb", "80/443 from anywhere", "edge")
    s.box(420, 30, 150, 60, "sg-app", "8000 from ALB only", "compute")
    s.box(620, 30, 150, 60, "sg-db", "5432 from app + lambda", "data")
    s.box(820, 30, 150, 60, "sg-lambda", "no inbound", "serverless")
    s.box(1010, 30, 130, 60, "sg-nat", "80/443 from app", "net")
    s.arrow(170, 60, 220, 60); s.arrow(370, 60, 420, 60); s.arrow(570, 60, 620, 60); s.arrow(820, 60, 770, 60)  # noqa: E702
    s.text(20, 140, "Route tables: public = internet gateway; app = NAT instance + free S3 gateway endpoint; database = local only (no route out).", "al")
    s.text(20, 165, "No SSH anywhere: server access is AWS Systems Manager Session Manager only. Servers require IMDSv2 and have encrypted disks.", "al")
    s.text(20, 190, "Security groups reference each other (not IP ranges), so the rules stay correct when servers are replaced.", "al")
    s.text(20, 215, "The price-fetcher Lambda runs outside the VPC (it only needs the internet and S3). Everything that touches the database runs inside.", "al")
    return s.render()
