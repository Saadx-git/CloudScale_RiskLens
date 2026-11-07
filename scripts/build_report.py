"""Build docs/REPORT.pdf from docs/REPORT.md (markdown -> styled HTML -> headless Chrome)."""
import pathlib
import re
import subprocess

import markdown

D = pathlib.Path(__file__).resolve().parent.parent / "docs"
md = (D / "REPORT.md").read_text()
md = re.sub(r"^# .*\n", "", md, count=1)  # cover page carries the title
md = re.sub(r"^CS-4075 CloudScale semester project.*\n", "", md, count=1, flags=re.M)
md = re.sub(r"^([^|\n][^\n]*)\n(\|)", r"\1\n\n\2", md, flags=re.M)  # python-markdown needs a blank line before tables
md = re.sub(r"^(\|[^\n]*)\n([^|\n])", r"\1\n\n\2", md, flags=re.M)
body = markdown.markdown(md, extensions=["tables", "fenced_code", "md_in_html"])
# section numbers come from the headings themselves ("## 1. Description")
toc = "".join(f'<li><a href="#s{i}">{t}</a></li>' for i, t in enumerate(re.findall(r"<h2>(.*?)</h2>", body), 1))
body = re.sub(r"<h2>", lambda m, c=iter(range(1, 99)): f'<h2 id="s{next(c)}">', body)
css = """
@page{size:A4;margin:20mm 18mm 20mm 18mm;@bottom-center{content:counter(page);font:9pt sans-serif;color:#666}}
@page:first{@bottom-center{content:""}}
body{font:10.5pt/1.5 Georgia,'DejaVu Serif',serif;color:#1b1f24}
h1,h2,h3,th{font-family:'Helvetica Neue',Arial,'DejaVu Sans',sans-serif}
h2{font-size:17pt;color:#0b3d5c;border-bottom:2px solid #0b3d5c;padding-bottom:3px;margin-top:18px;break-after:avoid}
#s1,#s2,#s5,#s7,#s8{break-before:page}
h3{break-after:avoid}
.cover{height:240mm;display:flex;flex-direction:column;justify-content:center;font-family:Arial,'DejaVu Sans',sans-serif;border-left:8px solid #0b3d5c;padding-left:14mm}
.cover h1{font-size:30pt;color:#0b3d5c;margin:0 0 14mm}.cover p{font-size:13pt;margin:3px 0;color:#333}
.toc{break-before:page;font-family:Arial,'DejaVu Sans',sans-serif}.toc h2{break-before:avoid}.toc ol{list-style:none;padding:0;line-height:2;font-size:12pt}.toc a{color:#1b1f24;text-decoration:none}
table{border-collapse:collapse;width:100%;margin:8px 0;font-size:9pt;break-inside:avoid}
th,td{border:1px solid #9aa5b1;padding:4px 6px;text-align:left;vertical-align:top}
th{background:#0b3d5c;color:#fff}tr:nth-child(even) td{background:#eef2f6}
img{max-width:100%;max-height:80mm;display:block;margin:8px auto}
code{font:8.5pt 'DejaVu Sans Mono',monospace;background:#f1f3f5;padding:0 2px;word-break:break-word}
.placeholder{border:2px dashed #8a97a5;background:#f6f8fa;color:#556;text-align:center;padding:14mm 8mm;margin:8px 0;font:italic 10pt Arial,sans-serif;break-inside:avoid}
li{margin:2px 0}
"""
cover = """<div class="cover"><h1>RiskLens: Portfolio Risk and Stress Testing on AWS</h1>
<p>CS-4075 Cloud Computing — CloudScale Project</p><p>Solo project</p><p>Live: https://app.risklens.dpdns.org</p><p>Repository: github.com/Saadx-git/CloudScale_RiskLens (private)</p><p>Demo video: https://youtu.be/LqD3E42H8Ls</p><p>8 November 2026</p></div>"""
html = f'<!doctype html><html><head><meta charset="utf-8"><title>RiskLens report</title><style>{css}</style></head><body>{cover}<div class="toc"><h2>Contents</h2><ol>{toc}</ol></div>{body}</body></html>'
(D / "REPORT.html").write_text(html)
subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                f"--print-to-pdf={D/'REPORT.pdf'}", f"file://{D/'REPORT.html'}"], check=True)
