"""E3: PDF risk report with reportlab (charts drawn with reportlab.graphics, no matplotlib)."""
import io

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PALETTE = ["#0b6b5c", "#2f7fd1", "#d98a00", "#b4476b", "#6a5acd", "#2aa198", "#c9572b", "#7d8b99", "#4f9d2d", "#a35fd0"]


def pkr(v) -> str:
    return "-" if v is None else f"Rs {float(v):,.0f}"


def _table(rows, widths=None):
    t = Table(rows, colWidths=widths, hAlign="LEFT")
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef2")),
                           ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c5ced6")), ("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
    return t


def _pie(weights: dict) -> Drawing:
    d = Drawing(220, 150)
    p = Pie()
    p.x, p.y, p.width, p.height = 20, 15, 120, 120
    items = sorted(weights.items(), key=lambda kv: -kv[1])[:8]
    p.data = [v for _, v in items]
    p.labels = [f"{k} {v * 100:.0f}%" for k, v in items]
    for i in range(len(items)):
        p.slices[i].fillColor = colors.HexColor(PALETTE[i % len(PALETTE)])
    d.add(p)
    return d


def _bars(rc: dict) -> Drawing:
    d = Drawing(440, 170)
    items = sorted(rc.items(), key=lambda kv: -kv[1]["risk_share"])[:8]
    b = VerticalBarChart()
    b.x, b.y, b.width, b.height = 30, 30, 390, 115
    b.data = [[v["weight"] * 100 for _, v in items], [v["risk_share"] * 100 for _, v in items]]
    b.categoryAxis.categoryNames = [k for k, _ in items]
    b.bars[0].fillColor, b.bars[1].fillColor = colors.HexColor("#2f7fd1"), colors.HexColor("#b4476b")
    b.valueAxis.valueMin = 0
    d.add(b)
    return d


def build_pdf(portfolio_name: str, risk: dict, stress_rows: list[dict], narrative: str, mc: dict | None) -> bytes:
    ss = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                            title=f"RiskLens report - {portfolio_name}")
    v = risk["var"]
    story = [Paragraph(f"RiskLens risk report: {portfolio_name}", ss["Title"]),
             Paragraph(f"Prices as of {risk['as_of']} | Market value {pkr(risk['allocation']['market_value'])}"
                       f" | Regime: {(risk.get('regime') or {}).get('regime', 'n/a')}", ss["Normal"]), Spacer(1, 10),
             _table([["Metric", "Value"],
                     ["Annual volatility", f"{risk['ann_vol'] * 100:.1f}%"], ["Sharpe ratio", f"{risk['sharpe']:.2f}"],
                     ["Beta vs KSE-100", f"{risk['beta_kse100']:.2f}"], ["Max drawdown (1y)", f"{risk['max_drawdown'] * 100:.1f}%"],
                     ["1-day VaR 95%", pkr(v["var95_1d"])], ["1-day VaR 99%", pkr(v["var99_1d"])],
                     ["Expected shortfall 95%", pkr(v["es95_1d"])], ["Concentration (HHI)", f"{risk['concentration']['hhi']:.3f}"]] +
                    ([["Monte Carlo 21-day VaR 95%", pkr(mc["var95"])], ["Monte Carlo 21-day VaR 99%", pkr(mc["var99"])]] if mc else []),
                    [8 * cm, 5 * cm]),
             Spacer(1, 10), Paragraph("Allocation by sector", ss["Heading3"]), _pie(risk["allocation"]["sector"]),
             Paragraph("Share of money (blue) vs share of risk (red)", ss["Heading3"]), _bars(risk["risk_contribution"])]
    if stress_rows:
        story += [Paragraph("Recent stress tests", ss["Heading3"]),
                  _table([["Scenario", "P&L", "% of value"]] + [[r["name"], pkr(r["pnl"]), f"{float(r['pnl_pct']):.2f}%"] for r in stress_rows],
                         [8 * cm, 4 * cm, 3 * cm])]
    story += [Paragraph("AI narrative", ss["Heading3"])]
    story += [Paragraph(line.replace("&", "&amp;") or "&nbsp;", ss["Normal"]) for line in narrative.split("\n")]
    story += [Spacer(1, 12), Paragraph("<i>Analytical output, not investment advice.</i>", ss["Normal"])]
    doc.build(story)
    return buf.getvalue()
