"""Build the architecture guide. Usage: python3 scripts/build_architecture_guide.py <artifact_body_output.html>
Writes docs/ARCHITECTURE.html (standalone) and the body-only artifact version to the given path."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arch_diagrams as D  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

LIGHT = ("--bg:#f6f7f8;--card:#ffffff;--fg:#17212b;--muted:#5b6876;--line:#e1e6ea;--accent:#0b6b5c;--code:#eef2f4;"
         "--k-edge:#d98a00;--k-compute:#c9572b;--k-data:#2f7fd1;--k-storage:#4f9d2d;--k-fn:#8a4fd0;--k-msg:#b4476b;"
         "--k-ai:#0b8a76;--k-ops:#5b6876;--k-net:#7d8b99;--k-user:#17212b;--zone:#c3ccd4;--ok:#1a7f4b;--warn:#a86a00;--bad:#b3362f")
DARK = ("--bg:#0e141a;--card:#151d25;--fg:#e6ecf1;--muted:#9aa8b5;--line:#25313c;--accent:#3cc3a8;--code:#1b252f;"
        "--k-edge:#f0a92b;--k-compute:#ef7d57;--k-data:#6aa8f0;--k-storage:#7bc255;--k-fn:#b58af0;--k-msg:#e07a9c;"
        "--k-ai:#3cc3a8;--k-ops:#9aa8b5;--k-net:#8896a4;--k-user:#e6ecf1;--zone:#3a4856;--ok:#4cc38a;--warn:#f0b24d;--bad:#f07b73")

CSS = f"""
  :root {{ {LIGHT}; }}
  @media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ {DARK}; color-scheme: dark; }} }}
  :root[data-theme="dark"] {{ {DARK}; color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  body {{ background: var(--bg); color: var(--fg); font: 16px/1.65 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }}
  .wrap {{ max-width: 980px; margin: 0 auto; padding-block: 28px 64px; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }}
  h1 {{ font-size: clamp(26px, 5vw, 38px); line-height: 1.15; margin: 0 0 8px; text-wrap: balance; }}
  h2 {{ font-size: 24px; margin: 52px 0 10px; padding-top: 14px; border-top: 1px solid var(--line); text-wrap: balance; }}
  h3 {{ font-size: 18px; margin: 28px 0 6px; }}
  h4 {{ font-size: 15px; margin: 18px 0 4px; color: var(--muted); text-transform: uppercase; letter-spacing: .06em; }}
  p {{ margin: 8px 0; max-width: 72ch; }} li {{ margin: 4px 0; max-width: 78ch; }}
  .lead {{ color: var(--muted); font-size: 18px; max-width: 70ch; }}
  code, pre {{ font: 13.5px/1.5 ui-monospace, SFMono-Regular, Menlo, monospace; background: var(--code); border-radius: 6px; }}
  code {{ padding: 1px 5px; }} pre {{ padding: 12px 14px; overflow-x: auto; }}
  nav.toc {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 4px 18px; background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 14px 18px; margin: 22px 0; font-size: 14px; }}
  nav.toc a {{ color: var(--accent); text-decoration: none; }} nav.toc a:hover {{ text-decoration: underline; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 16px 18px; margin: 14px 0; }}
  .card h3 {{ margin-top: 0; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap: 14px; }} .grid > * {{ min-width: 0; }}
  .tag {{ display: inline-block; font-size: 12px; font-weight: 600; padding: 1px 9px; border-radius: 99px; border: 1px solid currentColor; margin-right: 6px; }}
  .t-fn {{ color: var(--k-fn); }} .t-ok {{ color: var(--ok); }} .t-warn {{ color: var(--warn); }} .t-bad {{ color: var(--bad); }}
  table {{ border-collapse: collapse; width: 100%; font-size: 14.5px; }} .tw {{ overflow-x: auto; margin: 10px 0; border: 1px solid var(--line); border-radius: 10px; background: var(--card); }}
  th, td {{ text-align: left; padding: 8px 12px; border-top: 1px solid var(--line); vertical-align: top; }} th {{ border-top: 0; font-size: 12px; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); }}
  td:first-child {{ white-space: nowrap; font-weight: 600; }}
  .step {{ counter-increment: s; display: grid; grid-template-columns: 34px 1fr; gap: 10px; margin: 10px 0; }}
  .step::before {{ content: counter(s); display: grid; place-items: center; width: 28px; height: 28px; border-radius: 50%; background: var(--accent); color: var(--bg); font-weight: 700; font-size: 14px; }}
  .steps {{ counter-reset: s; }} .step > div {{ min-width: 0; }}
  .note {{ border-left: 4px solid var(--warn); background: var(--card); padding: 10px 14px; border-radius: 0 8px 8px 0; margin: 14px 0; }}
  .good {{ border-left-color: var(--ok); }}
  figure.dia {{ margin: 18px 0; }} figure.dia figcaption {{ color: var(--muted); font-size: 13.5px; margin-top: 6px; }}
  .scroll {{ overflow-x: auto; background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 6px; }}
  svg {{ display: block; width: 100%; min-width: 900px; height: auto; font-family: ui-sans-serif, system-ui, sans-serif; }}
  svg .zone {{ fill: none; stroke: var(--zone); stroke-width: 1.6; stroke-dasharray: 7 5; }} svg .zone.zf {{ stroke-dasharray: none; fill: color-mix(in srgb, var(--zone) 14%, transparent); }}
  svg .zt {{ font-size: 13px; font-weight: 700; fill: var(--muted); }}
  svg .bx rect:first-child {{ fill: var(--card); stroke: var(--k-net); stroke-width: 2; }} svg .bx.dash rect:first-child {{ stroke-dasharray: 5 4; }}
  svg .bt {{ font-size: 13.5px; font-weight: 700; fill: var(--fg); }} svg .bs {{ font-size: 11px; fill: var(--muted); }}
  svg .c-edge rect:first-child {{ stroke: var(--k-edge); }} svg .c-edge .bar {{ fill: var(--k-edge); }}
  svg .c-compute rect:first-child {{ stroke: var(--k-compute); }} svg .c-compute .bar {{ fill: var(--k-compute); }}
  svg .c-data rect:first-child {{ stroke: var(--k-data); }} svg .c-data .bar {{ fill: var(--k-data); }}
  svg .c-storage rect:first-child {{ stroke: var(--k-storage); }} svg .c-storage .bar {{ fill: var(--k-storage); }}
  svg .c-fn rect:first-child {{ stroke: var(--k-fn); }} svg .c-fn .bar {{ fill: var(--k-fn); }}
  svg .c-msg rect:first-child {{ stroke: var(--k-msg); }} svg .c-msg .bar {{ fill: var(--k-msg); }}
  svg .c-ai rect:first-child {{ stroke: var(--k-ai); }} svg .c-ai .bar {{ fill: var(--k-ai); }}
  svg .c-ops rect:first-child {{ stroke: var(--k-ops); }} svg .c-ops .bar {{ fill: var(--k-ops); }}
  svg .c-user rect:first-child {{ stroke: var(--k-user); }} svg .c-user .bar {{ fill: var(--k-user); }}
  svg .c-net .bar {{ fill: var(--k-net); }}
  svg .ar {{ stroke: var(--muted); stroke-width: 2; }} svg .ard {{ stroke-dasharray: 6 4; }} svg .ahead {{ fill: var(--muted); }}
  svg .al {{ font-size: 11.5px; fill: var(--muted); }} svg .nb {{ fill: var(--accent); }} svg .nt {{ font-size: 12px; font-weight: 700; fill: var(--bg); }}
  svg .life {{ stroke: var(--line); stroke-width: 2; stroke-dasharray: 3 4; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 8px 16px; font-size: 13px; color: var(--muted); }}
  .legend span::before {{ content: ""; display: inline-block; width: 11px; height: 11px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; background: var(--c); }}
"""


def table(head, rows):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def steps(items):
    return '<div class="steps">' + "".join(f'<div class="step"><div>{x}</div></div>' for x in items) + "</div>"


def lam(name, trigger, where, size, does, writes, fails):
    return (f'<div class="card"><h3><span class="tag t-fn">Lambda</span><code>{name}</code></h3>'
            f"<p><b>Trigger:</b> {trigger}<br><b>Runs:</b> {where}, {size}</p><h4>What it does</h4>{steps(does)}"
            f"<h4>Reads and writes</h4><p>{writes}</p><h4>If something goes wrong</h4><p>{fails}</p></div>")


SECTIONS = []
add = SECTIONS.append

add("""
<h1>RiskLens architecture guide</h1>
<p class="lead">A portfolio risk and forecast lab for Pakistani investors, built on AWS. This guide explains what is deployed, what every service and every Lambda function does, and how a user's click travels through the system. Everything described here is deployed and running in the account as of 7 November 2026, including the SageMaker forecast endpoint.</p>
<nav class="toc"><a href="#big">1. The big picture</a><a href="#flow">2. One user, start to finish</a><a href="#blocks">3. The building blocks</a><a href="#lambdas">4. The five Lambda functions</a>
<a href="#daily">5. The daily data pipeline</a><a href="#jobs">6. Background jobs and alerts</a><a href="#ai">7. The AI parts</a><a href="#engine">8. The risk engine</a>
<a href="#data">9. The database</a><a href="#net">10. Network and security</a><a href="#scale">11. Scaling and failure handling</a><a href="#ops">12. Monitoring and cost</a><a href="#iac">13. How it is built and deployed</a><a href="#limits">14. Trade-offs and known limits</a></nav>
""")

add(f"""
<h2 id="big">1. The big picture</h2>
<p>RiskLens answers one question for a retail investor: <i>"if I hold these PSX stocks, how much could I lose, and why?"</i> The user enters holdings, the system loads daily PSX prices, and the <b>risk engine</b> (plain Python with numpy and pandas) computes volatility, drawdown, value at risk, beta and correlations, runs stress scenarios such as a rupee crash, and explains the result in plain language through Amazon Bedrock. Every number comes from the risk engine, never from the language model.</p>
<p>The system has four moving parts that you can keep in your head:</p>
<ul><li><b>A website</b> (React, served by CloudFront from S3) that the user sees.</li><li><b>An API</b> (FastAPI on two or more EC2 servers behind a load balancer) that does the calculations on demand and talks to the database.</li>
<li><b>Five small Lambda functions</b> that react to events: new price file, uploaded holdings CSV, queued background job, public market request, daily schedule.</li><li><b>Shared services</b>: RDS for data, SQS and SNS for messaging, Cognito for identity, Bedrock for language, CloudWatch for watching it all.</li></ul>
<div class="legend"><span style="--c:var(--k-edge)">edge / entry points</span><span style="--c:var(--k-compute)">servers</span><span style="--c:var(--k-fn)">Lambda</span><span style="--c:var(--k-data)">database</span><span style="--c:var(--k-storage)">storage</span><span style="--c:var(--k-msg)">messaging</span><span style="--c:var(--k-ai)">AI / ML</span><span style="--c:var(--k-ops)">operations</span></div>
{D.master()}
<p>Read the numbered arrows as a story: <b>1</b> the browser loads the site from CloudFront; <b>2</b> API calls go to the same CloudFront address under <code>/api/*</code> and are passed to the load balancer; <b>3</b> the load balancer picks a healthy server in a private subnet; <b>4</b> the server reads and writes the database. On the right, <b>5</b> a daily price file lands in S3, <b>6</b> which fires a Lambda, which fills the database and queues a nightly job (<b>7</b>); servers and workers reach Bedrock through the NAT instance (<b>8</b>).</p>
""")

add(f"""
<h2 id="flow">2. One user, start to finish</h2>
<h3>2.1 Signing in and opening the dashboard</h3>
{D.request_flow()}
{steps([
  "<b>The site loads.</b> The browser asks CloudFront for the page. CloudFront serves static files from the <code>frontend</code> S3 bucket and rewrites any address without a file extension to <code>index.html</code>, so the React router can handle <code>/portfolios/123</code>. The app then fetches <code>/config.json</code> (written by Terraform) to learn the Cognito details.",
  "<b>Sign-in.</b> The app redirects to Cognito's managed login (v2, dark RiskLens branding) using the OAuth <i>authorization code with PKCE</i> flow, so no password ever touches RiskLens code. The requested scope includes <code>aws.cognito.signin.user.admin</code>, so the backend can read the user's email. Cognito sends the browser back with a code, which the app swaps for an access token. Tokens live in the tab's session storage only.",
  "<b>Every API call carries the token</b> in an <code>Authorization: Bearer</code> header. CloudFront forwards <code>/api/*</code> to the load balancer over HTTP inside AWS (this is why the site never makes a blocked 'HTTPS page calls HTTP API' request).",
  "<b>The server checks the token.</b> FastAPI downloads Cognito's public signing keys once, verifies the token signature, issuer, expiry and client, and reads the user's id and groups. The first time it sees a user it creates a row in <code>users</code> (asking Cognito for the email, because access tokens do not carry it).",
  "<b>Ownership is enforced on every route.</b> A portfolio id in the URL only works if the portfolio belongs to the caller; otherwise the API answers 404 as if it did not exist. The <code>admin</code> group unlocks the upload page.",
  "<b>The numbers.</b> The server loads the holdings and the price history (cached in memory for an hour), the risk engine computes everything as of the latest date, a snapshot row is saved for the history chart, and the JSON goes back to the browser, which draws the donut, bars, heatmap and cards."])}
<h3>2.2 Importing holdings from a CSV</h3>
{steps([
  "The user picks a file. The browser asks the API for an upload permission: <code>POST /portfolios/{{id}}/uploads</code>.",
  "The API creates a <code>csv_import</code> job row and returns a <b>presigned S3 URL</b>, a one-time address that lets the browser <code>PUT</code> exactly one file into the <code>uploads</code> bucket for five minutes. The file goes straight to S3, never through the server.",
  "S3 announces the new object; the <code>csv-ingest</code> Lambda wakes up, validates the rows and replaces the holdings in one database transaction, then marks the job <i>done</i> or <i>failed</i> with row-level errors.",
  "Meanwhile the browser polls <code>GET /jobs/{{id}}</code> every two seconds and shows the result, normally within a few seconds."])}
<h3>2.3 Asking a what-if question</h3>
{steps([
  "The user types 'Rupee falls 25% and KSE drops 10%'. The API checks the daily AI limit (20 per user) and sends the text to Bedrock.",
  "Bedrock must answer by calling one tool, <code>set_scenario</code>, with numbers only (KSE-100 change, USD/PKR change, gold, interest rate, sector shocks). Text that tries to change the instructions cannot produce anything except those bounded numbers.",
  "The API validates every number against hard limits (for example the index shock must be between -60% and +60%). Invalid or missing output becomes a clean error, not a crash.",
  "The risk engine, not the model, applies the shocks to the portfolio and returns the profit and loss per holding. The scenario is saved with the original sentence so the user can run it again."])}
<h3>2.4 Running a heavy job (Monte Carlo, report)</h3>
<p>Described in <a href="#jobs" style="color:var(--accent)">section 6</a>: the API queues the work and answers immediately; a Lambda does it in the background; the page polls for the result.</p>
""")

add(f"""
<h2 id="blocks">3. The building blocks</h2>
<p>Each service below is in use. The <i>why</i> column is the reasoning you can quote in the report.</p>
{table(["Service", "What it is here", "Why this choice"], [
 ["CloudFront", "The single public address for the site, <code>/api/*</code> and <code>/reports/*</code>. HTTPS everywhere. A tiny function rewrites page URLs to index.html. Report downloads need a signed URL.", "Gives HTTPS without owning a domain, caches the site globally, and keeps the browser on one origin (no cross-site API calls)."],
 ["S3 (four buckets)", "<b>frontend</b> (site files), <b>uploads</b> (holdings CSVs, deleted after 7 days), <b>reports</b> (PDFs, archived after 30/90 days), <b>data</b> (prices, raw PSX pages, backend releases, ML files). All private, encrypted, TLS-only, versioned where it matters.", "Cheap, durable and event-capable: a new file can trigger code."],
 ["Cognito", "User pool with email sign-in (self sign-up with email verification), a web app client (PKCE), managed login v2 with dark RiskLens branding, and an <code>admin</code> group.", "Managed identity: no password storage or reset flow to build."],
 ["Application Load Balancer", "Public entry for the API in two public subnets. Health check <code>GET /healthz</code> every 15 s. Sends traffic only to healthy servers on port 8000.", "Spreads load and hides server failures from users."],
 ["EC2 Auto Scaling group", "2 to 4 <code>t3.micro</code> servers in private subnets running the FastAPI backend (uvicorn, 2 workers). Adds a server when average CPU stays above 50%.", "Meets the scaling requirement; replaces any failed server automatically."],
 ["RDS PostgreSQL 16", "One <code>db.t4g.micro</code> in an isolated subnet. Holds every table. Encrypted, SSL required, no public access, 1-day backups.", "Prices, holdings and snapshots are relational data with joins and window functions."],
 ["Lambda (5 functions)", "Event handlers; see section 4.", "Pay per use, no servers to patch, perfect for 'when X happens, do Y'."],
 ["SQS + dead-letter queue", "<code>analysis-jobs</code> holds background work. A message that fails three times moves to the dead-letter queue and raises an alarm.", "Decouples slow work from the API and survives failures."],
 ["SNS", "<code>risk-alerts</code> sends one email per user, filtered by user id. <code>ops-alarms</code> emails the team about CloudWatch alarms and budgets.", "Simple, reliable fan-out to email."],
 ["Bedrock", "Amazon Nova 2 Lite (<code>us.amazon.nova-2-lite-v1:0</code>), with Amazon Nova Lite as a fallback. Turns plain-language scenarios into numbers and explains results.", "Language is the one job a statistical model cannot do reliably."],
 ["SageMaker", "Live serverless endpoint <code>risklens-forecast</code> (Terraform module <code>ml</code>) serving an XGBoost model on the built-in container 1.7-1. The nightly worker calls it and stores 36 forecasts.", "Learns numeric patterns from price history; serverless means no idle cost."],
 ["EventBridge Scheduler", "Cron at 18:00 PKT Monday to Friday. Its Terraform target is still the price-fetcher Lambda, which is not used for PSX, and the schedule is kept disabled during testing (<code>scripts/schedule_state.py</code>); see section 5.", "Reliable scheduled trigger with retries."],
 ["API Gateway", "A public HTTP API exposing <code>GET /market</code> (10 requests per second limit).", "Shows a public serverless endpoint separate from the authenticated API."],
 ["CloudWatch", "Logs for every component, a dashboard, 12 alarms, and custom metrics (ingest status, risk compute time, Bedrock tokens).", "You cannot run what you cannot see."],
 ["SSM Parameter Store", "Database password, load-test key, CloudFront signing key. Also the only way into servers (Session Manager, no SSH).", "Secrets stay out of code and out of Git."],
 ["IAM", "One role per component with explicit actions on explicit resources; no administrator access, no wildcard actions.", "Least privilege: a compromised piece can do very little."],
 ["Terraform", "Every resource is code in <code>infra/</code>; state is in a versioned, locked S3 bucket.", "Repeatable, reviewable, and removable with one teardown."],
 ["AWS Budgets", "$50 cap with alerts at 50%, 80%, 100% and a forecast alert.", "The project has a hard spending limit."]])}
""")

add(f"""
<h2 id="lambdas">4. The five Lambda functions</h2>
<p>All five run Python 3.12 on arm64 (cheaper). Four live inside the VPC so they can reach the database; the price fetcher stays outside because it only needs the internet (it is no longer used for PSX, see section 5). They share a small <code>shared/</code> package (database helper, the list of tickers) and the analysis worker also carries the risk engine.</p>
{lam("price-fetcher", "EventBridge Scheduler, 18:00 PKT Monday to Friday (schedule disabled; not used for PSX)", "outside the VPC", "256 MB, 60 s",
 ["Load the PSX homepage and read two things from it: the page token (<code>window.__ps._k</code>, which the site's own script sends as the <code>X-Req-Id</code> header) and the <b>real market date and KSE-100 value</b> from the index panel.",
  "Stop early if today's session may still be open (index last updated before 16:30 PKT) or if <code>prices/daily/DATE.csv</code> already exists. This makes weekends, holidays and double runs harmless.",
  "Request <code>/market-watch</code> with the token, save the raw page to <code>raw/DATE/market-watch.html</code> for audit, and parse the table: for each of the 15 stocks take open, high, low, close and volume from the <code>data-order</code> attributes (clean numbers, no commas).",
  "Fetch USD/PKR and gold (converted to PKR per ounce) from the Frankfurter API; add a constant T-bill row.",
  "Write the normalized file <code>prices/daily/DATE.csv</code> (columns date, ticker, open, high, low, close, volume). That write triggers the next Lambda."],
 "Reads PSX and Frankfurter. Writes the raw page and the CSV to the <b>data</b> bucket. Can read the SSM FX key as a fallback.",
 "Retries each web request three times, and the scheduler retries the whole function twice. <b>Known issue:</b> PSX refuses connections from AWS addresses, so this Lambda still exists but is not used for PSX. The same logic runs as <code>scripts/fetch_daily.py</code> on your laptop (section 5), which uploads the same file.")}
{lam("prices-ingest", "S3 event: any <code>.csv</code> created under <code>prices/</code> in the data bucket", "inside the VPC", "1024 MB, 300 s",
 ["Check the file header and every row (valid date, positive close, known ticker). Bad rows are counted and rejected individually.",
  "For a daily file: if more than 20% of the 19 series are missing for the date, reject the whole file and keep the last good data.",
  "<b>Corporate-action guard:</b> any stock whose close moved more than 11% from the previous close is stored with <code>suspect = true</code>. Splits and bonus issues look like crashes; flagged days are excluded from every return and risk calculation.",
  "Insert everything in one statement using <code>INSERT ... ON CONFLICT DO UPDATE</code>, and count only brand-new rows. Running the same file twice therefore inserts zero new rows.",
  "Record the run in <code>ingest_runs</code>, publish CloudWatch metrics (<code>IngestStatus</code>, <code>IngestRowsInserted</code>), and, for daily or manual files that added rows, create a system <i>nightly</i> job and send it to SQS."],
 "Reads the CSV from S3. Writes <code>prices</code>, <code>ingest_runs</code>, <code>jobs</code>; sends one SQS message.",
 "A rejected file is recorded with the reason and changes nothing. A crash makes Lambda retry the event; the upsert makes retries safe. The Lambda error alarm emails the team.")}
{lam("csv-ingest", "S3 event: any object created under <code>uploads/</code> in the uploads bucket", "inside the VPC", "512 MB, 30 s",
 ["Take the owner and portfolio from the object's path (<code>uploads/USER/PORTFOLIO/uuid.csv</code>) and confirm that portfolio really belongs to that user.",
  "Reject files over 1 MB (a presigned PUT cannot enforce size, so the check is here) and more than 100 rows.",
  "Parse <code>ticker,quantity,avg_cost</code>: tickers must exist, quantity must be positive, no duplicates; every problem is reported with its line number.",
  "If everything is valid, delete the old holdings and insert the new ones in <b>one transaction</b>, so a portfolio is never left half-imported.",
  "Update the job row to <i>done</i> (with the count) or <i>failed</i> (with the list of errors) using the job id carried in the upload's metadata."],
 "Reads the CSV from S3. Writes <code>holdings</code> and the <code>jobs</code> row.",
 "Invalid input never touches the holdings. The page shows the line-by-line errors.")}
{lam("analysis-worker", "SQS queue <code>analysis-jobs</code> (one message at a time, up to 3 running in parallel)", "inside the VPC", "2048 MB, 300 s, bundles its own numpy and pandas (34 MB package)",
 ["Read the job row, mark it <i>running</i>, and branch on the job type.",
  "<b>nightly</b> (created by the ingest Lambda): compute the market regime and store it, compute a risk snapshot for <i>every</i> portfolio, then compare each snapshot with the user's alert limits. A breach sends an SNS email (at most one per limit per 24 hours) and logs it.",
  "<b>montecarlo</b>: simulate 10,000 correlated 21-day paths (the covariance is scaled up in volatile or stressed regimes), store VaR 95/99, expected shortfall and a 50-bin loss histogram, and fill the snapshot's Monte Carlo columns.",
  "<b>stress_all</b>: run every preset and every saved user scenario and store the results.",
  "<b>report</b>: compute fresh risk numbers, reuse or generate the AI narrative, draw a PDF with charts (reportlab), save it under <code>reports/USER/JOB.pdf</code>, and email the user that it is ready."],
 "Reads prices and holdings from RDS. Writes snapshots, regime, stress results, job results, PDFs to the <b>reports</b> bucket, SNS messages, Bedrock calls.",
 "Reports failures per message (partial batch response), so only the failing job is retried. After three failed receives the message moves to the dead-letter queue and an alarm emails the team. The job row records the error text.")}
{lam("market-api", "API Gateway HTTP API, <code>GET /market</code> (public, no login)", "inside the VPC", "256 MB, 10 s",
 ["Find the latest price date and the previous day's closes in one SQL query.",
  "Return the KSE-100 close and daily change, the latest market regime, the five biggest gainers and decliners among the stocks, and the 21-day forecast medians from the <code>forecasts</code> table. If the database is unavailable (for example while the stack is paused) it answers 503.",
  "Send the answer with a 60-second cache header. The landing page uses it for the 'Market today' card."],
 "Reads RDS only.", "If the database has no prices yet it returns an empty, valid JSON object instead of an error.")}
""")

add(f"""
<h2 id="daily">5. The daily data pipeline</h2>
{D.daily_pipeline()}
<p><b>The sequence:</b> a CSV for one trading day lands in <code>prices/daily/</code>; <code>prices-ingest</code> validates and upserts it and queues a nightly job; the <code>analysis-worker</code> recomputes the market regime, saves a fresh risk snapshot for every portfolio and sends alert emails; the dashboard's history chart and the public market card pick up the new data.</p>
<p><b>Where the daily file comes from.</b> The PSX portal refuses AWS addresses, so <code>scripts/fetch_daily.py</code> runs on the user's laptop from cron at 17:30, 19:30 and 21:30 PKT, Monday to Friday (repeats are harmless because an existing file is skipped), and uploads <code>prices/daily/DATE.csv</code>. While the stack is paused (RDS not available) the file is parked under <code>pending/daily/</code>, and <code>scripts/resume.sh</code> moves it into <code>prices/daily/</code> once RDS is up, which triggers <code>prices-ingest</code>. The price-fetcher Lambda and its EventBridge schedule still exist but are not used for PSX.</p>
<p>There are three ways a price file can arrive, all ending in the same Lambda:</p>
{table(["Source", "Path in S3", "Triggers the nightly job?"], [
 ["Daily fetch from the laptop (<code>scripts/fetch_daily.py</code>)", "<code>prices/daily/DATE.csv</code>, or <code>pending/daily/DATE.csv</code> while paused", "Yes"],
 ["Historical backfill (one file per year)", "<code>prices/backfill/YEAR.csv</code>", "No (send one nightly message afterwards)"],
 ["Admin upload page (fallback)", "<code>prices/manual/DATE.csv</code>", "Yes"]])}
<div class="note"><b>Current data:</b> the live database holds your real PSX history, 2 Jan 2017 to 6 Nov 2026: 15 stocks, the KSE-100, gold and USD/PKR, 46,322 rows. The gold and FX history comes from the Frankfurter API; the index comes from your KSE-100 file. The synthetic test data used during integration testing has been deleted.</div>
""")

add(f"""
<h2 id="jobs">6. Background jobs and alerts</h2>
{D.jobs_pipeline()}
<p>Work that takes more than a moment never runs inside a web request. The API writes a <code>jobs</code> row, sends a small message to SQS and returns <b>202 Accepted</b> with the job id. The worker picks it up, does the work and updates the row. The page polls <code>GET /jobs/{{id}}</code>.</p>
<h3>Alerts</h3>
<p>A user sets limits on the Alerts page: 1-day VaR as a percent of value, maximum drawdown, concentration (HHI), or the largest single holding. After each nightly run the worker compares the new snapshot with those limits. A breach publishes to the <code>risk-alerts</code> topic with the user's id as a message attribute; each user's email subscription has a per-user filter policy on that id, so people only receive their own alerts. A 24-hour rule prevents repeats. Opting in always re-subscribes the user's <i>current</i> email (a changed email gets a fresh subscription, a pending one gets its confirmation re-sent); <code>GET /me</code> exposes the <code>alert_subscription</code> status and the Alerts page has a resend button. AWS asks each user to confirm the email once.</p>
<h3>Deleting an account</h3>
<p><code>DELETE /api/v1/me</code> (with an explicit confirmation) removes the user's SNS subscription, their S3 prefixes, their database rows (portfolios, holdings, snapshots and so on via cascade) and finally the Cognito user.</p>
<h3>PDF report</h3>
<p>The <code>report</code> job builds a 7-page PDF with charts using reportlab (<code>lambdas/shared/report_pdf.py</code>) and the user downloads it through a signed CloudFront URL.</p>
<h3>Why a queue and not a direct call?</h3>
<p>Monte Carlo can take several seconds and the PDF longer; a web request should not hold a server worker that long. The queue also buffers bursts, retries failures automatically and gives you a dead-letter queue to inspect when something is genuinely broken.</p>
""")

add("""
<h2 id="ai">7. The AI parts</h2>
<div class="grid">
<div class="card"><h3>What-if parser</h3><p>Uses Bedrock's <b>forced tool use</b>: the model must call <code>set_scenario</code> with a fixed set of numeric fields. It never writes free text into the calculation. Output is validated against hard ranges. Temperature 0, 400 token cap.</p></div>
<div class="card"><h3>Risk narrative</h3><p>The saved risk snapshot (value, volatility, VaR, top risk contributors, sector weights, recent stress results) is passed as JSON; the model may only use those numbers. The text is cached per snapshot, so asking again costs nothing. 700 token cap.</p></div>
<div class="card"><h3>Model fallback</h3><p>The primary model is Amazon Nova 2 Lite (<code>us.amazon.nova-2-lite-v1:0</code>). If a call to it fails, the code retries with Amazon Nova Lite automatically. Both are permitted in IAM by exact ARN.</p></div>
<div class="card"><h3>Limits and tracking</h3><p>20 AI requests per user per day, 500-character prompts. Input and output tokens are saved with every report and published as CloudWatch metrics so cost is visible.</p></div>
</div>
<h3>SageMaker forecast (live)</h3>
<p>A <b>serverless endpoint</b>, <code>risklens-forecast</code> (Terraform module <code>infra/modules/ml</code>), serves an XGBoost model on the SageMaker built-in XGBoost container 1.7-1, so nothing bills while it is idle. The model (<code>xgb-v2</code>) predicts each asset's forward return over 5 and 21 trading days from 17 features (past returns, volatility, moving-average gaps, market context; <code>ml/features.py</code>). It was trained <b>locally</b> with the same training script because the account's SageMaker training quota is 0; the model file goes to S3. The forecast ranges (low, likely, high) come from the model's own measured errors on held-out data.</p>
<p><b>Nightly use.</b> A step at the end of the nightly worker job calls the endpoint once and writes 36 forecasts (18 series, 2 horizons); a failure there is logged and never blocks snapshots or alerts. The backend serves them at <code>/portfolios/{id}/forecast</code>, with <code>/forecasts/backtest</code> (out-of-sample dates only) and <code>/forecasts/evaluation</code> feeding the Forecast and Backtest pages.</p>
<p><b>Honest evaluation.</b> A walk-forward test (13 monthly folds, 56 variants) chose a 6-month window with shrinkage 0.22. Accuracy is about equal to the no-change baseline; the 21-day direction is right 62.6% of the time, and the bands cover 84 to 89% of outcomes for an 80% band. The forecast is an aid, not a trading signal.</p>
""")

add(f"""
<h2 id="engine">8. The risk engine</h2>
<p>A pure Python package (<code>risk_engine/</code>, numpy and pandas only, no AWS code). The backend and the worker import the same code, which is why both give the same answers. It has <b>unit tests</b> that check results against hand-computed values and statistical theory.</p>
{table(["Feature", "How it is computed"], [
 ["Volatility, Sharpe", "Daily log returns of the portfolio at today's weights, annualized with the square root of 252. Sharpe subtracts a configured risk-free rate."],
 ["Max drawdown", "Worst peak-to-trough fall of the portfolio value over the past year."],
 ["Beta vs KSE-100", "Covariance of portfolio returns with index returns divided by index variance."],
 ["Concentration (HHI)", "Sum of squared weights; effective number of holdings is 1 divided by HHI."],
 ["Risk contribution", "Each holding's share of total variance next to its share of money, so you can see which stock really drives the risk."],
 ["Correlation heatmap", "Pearson matrix of daily returns."],
 ["Historical VaR / expected shortfall", "The 5th and 1st percentile of past portfolio returns over about two years, times portfolio value; ES is the average loss beyond the 95% VaR."],
 ["Monte Carlo VaR", "10,000 correlated normal paths over 21 days using the covariance matrix (Cholesky), scaled by the market regime; revalue and take percentiles."],
 ["Stress tests", "Equities move with their beta times the index shock plus sector and interest-rate effects; gold moves with the dollar price and the rupee together; cash does not move."],
 ["Market regime", "KSE-100's 20-day volatility compared with the terciles of its own five-year history: calm, volatile or stressed (rule-based, no model)."],
 ["VaR backtest (Kupiec)", "Counts how often real losses beat the predicted VaR over 250 days and tests whether that count is statistically plausible."]])}
<div class="note good"><b>Two safeguards worth knowing.</b> Every function takes an <code>as_of</code> date and never reads prices after it, so backtests cannot cheat (tested by poisoning future prices). And the data hygiene rules protect results from bad data: suspect (corporate-action) days are excluded; a return across a hole of more than 10 calendar days is ignored; and a missing price is carried forward at most 5 rows, so a gap in the data never looks like zero volatility.</div>
""")

add(f"""
<h2 id="data">9. The database</h2>
<p>PostgreSQL with 16 tables, created by an Alembic migration at server start (under a database lock so only one server migrates). Key tables:</p>
{table(["Table", "Holds", "Written by"], [
 ["users", "One row per Cognito user, email, alert opt-in", "API on first sign-in"],
 ["assets", "The 19 series: 15 stocks, KSE100, GOLD, USDPKR, TBILL, with sector and class", "Seed script"],
 ["prices", "Daily OHLCV per asset, <code>suspect</code> flag, source (daily, backfill, manual)", "prices-ingest"],
 ["ingest_runs", "Every file ever ingested: status, rows inserted or rejected", "prices-ingest"],
 ["portfolios, holdings", "What each user owns", "API, csv-ingest"],
 ["risk_snapshots", "One row per portfolio per day: value, vol, VaR, drawdown, beta, regime, full metrics JSON", "API, analysis-worker"],
 ["regime_history", "Daily calm / volatile / stressed label", "analysis-worker"],
 ["scenarios, stress_results", "Preset, custom and AI scenarios; their results per portfolio", "API, worker"],
 ["jobs", "Every background job with status, result, error and report location", "API, Lambdas"],
 ["alert_limits, alert_events", "User limits and the alerts actually sent", "API, worker"],
 ["ai_reports", "Cached narratives with token counts (also the daily-limit ledger)", "API, worker"],
 ["forecasts, model_evals", "Forecast ranges (p10, p50, p90 per asset and horizon) and model scores", "analysis-worker, ml scripts"]])}
""")

add(f"""
<h2 id="net">10. Network and security</h2>
{D.network()}
{table(["Subnet", "Range", "What lives there"], [
 ["public-a, public-b", "10.20.0.0/24, 10.20.1.0/24", "Load balancer; the NAT instance (zone A)"],
 ["app-a, app-b", "10.20.10.0/24, 10.20.11.0/24", "EC2 servers and the VPC Lambdas. Route to the internet only through the NAT instance."],
 ["db-a, db-b", "10.20.20.0/24, 10.20.21.0/24", "RDS. Isolated: no route out at all."]])}
<h3>Layers of protection</h3>
<ul><li><b>Identity:</b> Cognito tokens verified on every call; ownership checks per portfolio; an <code>admin</code> group for upload routes.</li>
<li><b>Network:</b> the database is unreachable from the internet and from anything except the app and Lambda security groups; there is no SSH; servers are managed through SSM Session Manager.</li>
<li><b>Permissions:</b> 9 IAM roles, each limited to the exact buckets, queue, topic, endpoint and parameters it needs. No administrator policy and no wildcard actions anywhere.</li>
<li><b>Data:</b> everything encrypted at rest; S3 buckets block public access and deny non-TLS requests; the site and reports are readable only through CloudFront; report links are signed and expire after 15 minutes; RDS requires SSL.</li>
<li><b>Secrets:</b> generated by Terraform, stored in SSM Parameter Store, read at runtime, never in code or Git.</li></ul>
<div class="note"><b>One honest shortcut:</b> traffic from CloudFront to the load balancer is plain HTTP over AWS's network, because the load balancer has no certificate yet (that needs a custom domain). Visitors are still on HTTPS end to end from their side.</div>
""")

add(f"""
<h2 id="scale">11. Scaling and failure handling</h2>
{table(["What can go wrong", "What happens", "Evidence"], [
 ["A server dies", "The load balancer stops sending it traffic within about 30 s; Auto Scaling launches a replacement that installs, migrates and starts itself.", "Tested: replacement healthy in 138 s; one failed health check out of seven."],
 ["Traffic spikes", "Average CPU above 50% for a short time adds a server (up to 4); it scales back in after cooling down.", "Load test passed: 21k requests, 0.07% errors, CPU 98%, 2 to 4 to 2 instances."],
 ["A Lambda throws", "Retried automatically; writes are idempotent (upserts, one transaction), so a retry is safe.", "Duplicate-ingest test inserts 0 rows."],
 ["A background job fails", "Retried up to 3 times, then moved to the dead-letter queue; the alarm emails you.", "Dead-letter queue drill passed; alarm email path proven."],
 ["Bad data arrives", "Rejected with a reason, or stored but flagged suspect; the previous good data stays.", "Ingest tests and real corporate-action days flagged."],
 ["The AI model is unavailable", "Falls back from Nova 2 Lite to Nova Lite; if both fail the API answers a clean 503.", "Fallback unit test."],
 ["A zone fails", "Servers run in two zones; the database is single-zone (and the NAT is single) to save money: a documented trade-off.", "See limits."]])}
<h3>Pause and resume</h3>
<p><code>make pause</code> sets the servers to zero, stops RDS and the NAT instance, and disables the schedule; <code>make resume</code> reverses it (RDS takes about five minutes). Only the load balancer keeps billing while paused.</p>
""")

add(f"""
<h2 id="ops">12. Monitoring and cost</h2>
<p><b>Dashboard</b> (CloudWatch, <code>RiskLens</code>): server CPU, servers in service versus desired, healthy hosts, request count, response time p50 and p95, 5xx errors, Lambda invocations, errors, duration and throttles, queue depth and age, dead-letter queue, RDS CPU, connections and storage, ingest metrics, risk compute time and Bedrock tokens.</p>
<p><b>Alarms</b> (all email the ops topic): server CPU high, load-balancer 5xx, unhealthy hosts, errors on each of the five Lambdas, dead-letter queue not empty, no successful ingest in two days, RDS CPU and low storage (12 alarms in total). The email you already received about the worker was this system working as designed.</p>
<h3>What costs money</h3>
{table(["Item", "Roughly", "Notes"], [
 ["ALB", "$0.03 / hour", "Always on, even when paused"],
 ["2 x t3.micro servers", "$0.02 / hour", "Zero when paused"],
 ["RDS db.t4g.micro", "$0.02 / hour + storage", "Zero compute when stopped"],
 ["NAT instance (t4g.micro) + public IP", "$0.014 / hour", "Stopped when paused"],
 ["CloudFront, Lambda, SQS, SNS, S3", "Cents", "Pay per use"],
 ["Bedrock", "Per token", "Capped by 20 requests per user per day and token limits"],
 ["CloudWatch alarms and logs", "About $1.5 / month", "7-day log retention"]])}
<p>The $50 budget alerts at $25, $40 and $50 actual spend, and on a forecast to exceed it.</p>
""")

add(f"""
<h2 id="iac">13. How it is built and deployed</h2>
<ul><li><b>Terraform</b> modules in <code>infra/modules</code>: network, iam, storage, database, auth, messaging, compute, lambdas, scheduler, api_gateway, cdn, monitoring, ml (the SageMaker endpoint) and dns (written and validated but gated on <code>domain_name</code>, so not applied: there is no domain yet). <code>infra/envs/dev</code> wires them together; state lives in a versioned S3 bucket with a lock file. Every change is <i>format, validate, plan, read, apply</i>.</li>
<li><b>Backend release:</b> <code>make release-backend</code> builds a zip (app, risk engine, config, seeds, and all Python dependencies pre-installed), it is uploaded to S3, and the launch template points at it. New servers download and start it without running pip.</li>
<li><b>Lambdas:</b> <code>make build-lambdas</code> builds one zip per function for arm64 with pinned dependencies; Terraform uploads them.</li>
<li><b>Frontend look:</b> a dark trading-terminal UI (React, Vite, TypeScript, framer-motion) with a sidebar on desktop and bottom tabs on phones, a scrolling ticker tape, and a story homepage ("Meet Ayesha") with scroll-linked slides.</li>
<li><b>Frontend:</b> <code>make deploy-frontend</code> builds the React app, syncs it to S3 and invalidates CloudFront. <code>config.json</code> is owned by Terraform.</li>
<li><b>CI</b> (GitHub Actions): Python lint and the automated tests (65 in total, backend and risk engine) against a real Postgres, Terraform format check, frontend build.</li>
<li><b>Process:</b> built with Claude Code under the AI-DLC approach; every step is a commit and an entry in <code>AI-DLC-LOG.md</code>, including the mistakes and how they were fixed.</li></ul>
<h3>Tools you can run</h3>
{table(["Command", "Does"], [
 ["<code>make pause</code> / <code>make resume</code>", "Stop or start the billable pieces"],
 ["<code>scripts/fetch_daily.py</code>", "Daily PSX fetch from your laptop (cron); uploads the CSV, or parks it under pending/ while paused"],
 ["<code>scripts/integration_check.py</code>", "27 end-to-end checks through the live site (all 27 pass)"],
 ["<code>scripts/resume.sh</code>", "Starts the stack and moves parked <code>pending/daily/</code> files into <code>prices/daily/</code>"],
 ["<code>scripts/simulate_day.py</code>", "Writes a crash-day price file to trigger the alert demo"],
 ["<code>scripts/backfill/*</code>", "Normalize, merge and extend historical data"]])}
""")

add("""
<h2 id="limits">14. Trade-offs and known limits</h2>
<div class="grid">
<div class="card"><h3><span class="tag t-warn">Open</span>PSX and AWS</h3><p>PSX refuses requests from AWS addresses, so the daily fetch runs from your laptop. Everything after the file lands in S3 is automatic.</p></div>
<div class="card"><h3><span class="tag t-ok">Done</span>Forecast model</h3><p>The endpoint is live. The model was trained locally (training quota is 0) and performs about like the no-change baseline; its value is the calibrated range and a 62.6% 21-day direction hit rate.</p></div>
<div class="card"><h3><span class="tag t-warn">Open</span>Custom domain</h3><p>Not applied. The <code>dns</code> module exists but is gated on <code>domain_name</code>. The site uses its CloudFront address; with a domain, Route 53 and a certificate would give <code>risklens.&lt;domain&gt;</code> and HTTPS to the load balancer.</p></div>
<div class="card"><h3><span class="tag t-warn">Limit</span>Single points</h3><p>One NAT instance and a single-zone database. Chosen to stay inside the budget; a NAT gateway and Multi-AZ RDS would remove them.</p></div>
<div class="card"><h3><span class="tag t-warn">Limit</span>Corporate actions</h3><p>Prices are not adjusted for splits and bonuses; large one-day moves are flagged and excluded instead. This is documented in the report.</p></div>
<div class="card"><h3><span class="tag t-warn">Limit</span>Alarm window</h3><p>The 'no ingest for 2 days' alarm counts calendar days, so a quiet weekend can trigger it.</p></div>
<div class="card"><h3><span class="tag t-ok">Done</span>Verified results</h3><p>27 of 27 end-to-end checks, 65 automated tests, load test PASS (21k requests, 0.07% errors, CPU 98%, 2 to 4 to 2 instances), dead-letter queue drill PASS, crash-day alert PASS, instance replacement in 138 s. Spend was $0.22 month to date on 7 November 2026.</p></div>
<div class="card"><h3><span class="tag t-ok">Done</span>Lessons built in</h3><p>Bad data is flagged not trusted; every write is safe to repeat; heavy work is queued; secrets live in SSM; everything is code; every failure has an alarm.</p></div>
</div>
""")


def build(out_artifact: str) -> None:
    body = "\n".join(SECTIONS)
    head = ('<title>RiskLens Architecture</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n'
            f"<style>{CSS}</style>\n")
    Path(out_artifact).write_text(head + f'<div class="wrap">{body}</div>\n')
    standalone = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                  f"<title>RiskLens Architecture</title><style>{CSS}</style></head><body><div class=\"wrap\">{body}</div></body></html>")
    (ROOT / "docs" / "ARCHITECTURE.html").write_text(standalone)
    print("wrote", out_artifact, f"{len(body) // 1024} KB body; docs/ARCHITECTURE.html")


if __name__ == "__main__":
    build(sys.argv[1])
