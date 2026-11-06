"""Turn docs/progress.html into the body-only, theme-aware page the Artifact viewer publishes.
Usage: python3 scripts/build_artifact.py <output.html>"""
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src = (root / "docs/progress.html").read_text()
data = re.search(r'<script type="application/json" id="data">.*?</script>', src, re.S).group(0)
js = re.search(r"<script>\n(.*?)</script>", src, re.S).group(1)
js = re.sub(r"// fetch gives.*", 'render(JSON.parse($("data").textContent));', js, flags=re.S)  # no fetch in the viewer
body = re.search(r"<main>(.*?)</main>", src, re.S).group(1)

light = "--bg:#f6f7f9;--card:#fff;--text:#1c2430;--muted:#667085;--line:#e4e7ec;--done:#1a9f5c;--wip:#b97500;--todo:#7b8798;--wait:#3b6fd9;--ready:#0f8fa8;--bar:#e9ecf1"
dark = "--bg:#0f141b;--card:#171e28;--text:#e8ecf2;--muted:#98a2b3;--line:#27303d;--done:#35c07a;--wip:#f0a92b;--todo:#8592a3;--wait:#6c9bff;--ready:#3cc3dd;--bar:#242d3a"
css = re.search(r"<style>(.*?)</style>", src, re.S).group(1)
css = re.sub(r"\s*:root \{.*?\}\n\s*@media.*?\}\s*\}\n", "\n", css, count=1, flags=re.S)
css = css.replace("main { max-width:960px; margin:0 auto; padding:24px 16px 48px; }",
                  "main { max-width:960px; margin:0 auto; padding-block:24px 48px; padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); }")
css += """
  .grid > *, .row > * { min-width:0; }
  .grid { grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); }
  @media (max-width:520px) { .row { grid-template-columns:28px 1fr; } .row > .tag { grid-column:2; justify-self:start; } }
"""
page = f"""<title>RiskLens Progress</title>
<meta name="claude:viewport-fit-sides" content="cover">
<style>
  :root {{ {light}; }}
  @media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ {dark}; color-scheme: dark; }} }}
  :root[data-theme="dark"] {{ {dark}; color-scheme: dark; }}
{css}</style>
<main>{body}</main>
{data}
<script>
{js}</script>
"""
Path(sys.argv[1]).write_text(page)
print("wrote", sys.argv[1], len(page), "bytes")
