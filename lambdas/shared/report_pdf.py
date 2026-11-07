"""E3: multi-page A4 PDF risk report with reportlab (charts drawn with reportlab.graphics, no matplotlib).

build_pdf(name, risk, stress_rows, narrative, mc, extra=None): `extra` carries the optional extras gathered by the report job
(owner_email, holdings, history, stress, backtest, alerts, forecasts, eval, coverage). Every section degrades to
"not available yet" when its data is missing."""
import io
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

NAVY, TEAL, INK, MUTED = "#0f2a43", "#0b8a7a", "#1f2d3a", "#6b7a89"
GRID, ZEBRA, PANEL = "#d5dde4", "#f3f6f8", "#eaf3f2"
RED, AMBER, GREEN = "#c0392b", "#d98a00", "#2e8b57"
PALETTE = ["#0b8a7a", "#2f7fd1", "#d98a00", "#b4476b", "#6a5acd", "#2aa198", "#c9572b", "#7d8b99", "#4f9d2d", "#a35fd0"]
W = A4[0] - 3.6 * cm  # usable width in points
PKT = timezone(timedelta(hours=5))
H = colors.HexColor

METRIC_HELP = {
    "Annual volatility": "How much the portfolio value swings in a typical year; higher means a bumpier ride.",
    "Sharpe ratio": "Return earned per unit of risk after the risk-free rate; above 1 is generally considered good.",
    "Beta vs KSE-100": "How strongly the portfolio moves with the market; 1.0 moves like the index, above 1 amplifies it.",
    "Max drawdown (1y)": "The worst peak-to-trough fall over the last year, i.e. the deepest hole you would have sat in.",
    "1-day VaR 95%": "On 95 of 100 days the one-day loss should be smaller than this amount (historical method).",
    "1-day VaR 99%": "Same idea at 99%: a loss beyond this is expected on about 1 day in 100.",
    "Expected shortfall 95%": "The average loss on the worst 5% of days, i.e. how bad it gets once VaR is exceeded.",
    "Concentration (HHI)": "Sum of squared weights. 1.0 means one holding; lower means better diversified.",
    "Effective holdings": "The number of equally sized positions that would give the same concentration.",
    "Monte Carlo 21-day VaR 95%": "Simulated 21-trading-day loss exceeded only 5% of the time, scaled for the current market regime.",
    "Monte Carlo 21-day VaR 99%": "Simulated 21-trading-day loss exceeded only 1% of the time.",
}


def pkr(v) -> str:
    return "-" if v is None else f"Rs {float(v):,.0f}"


def _sg(v) -> str:
    """Signed PKR amount."""
    return "-" if v is None else f"{'-' if float(v) < 0 else '+'}Rs {abs(float(v)):,.0f}"


def _pct(v, d=1, sign=False) -> str:
    return "-" if v is None else f"{float(v):{'+' if sign else ''}.{d}f}%"


def _styles():
    ss = getSampleStyleSheet()
    base = ParagraphStyle("b", parent=ss["Normal"], fontName="Helvetica", fontSize=9, leading=12.5, textColor=H(INK))
    return {
        "b": base,
        "small": ParagraphStyle("s", parent=base, fontSize=7.5, leading=10, textColor=H(MUTED)),
        "cell": ParagraphStyle("c", parent=base, fontSize=8, leading=10),
        "cellr": ParagraphStyle("cr", parent=base, fontSize=8, leading=10, alignment=TA_RIGHT),
        "h1": ParagraphStyle("h1", parent=base, fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=H(NAVY), spaceBefore=4),
        "h2": ParagraphStyle("h2", parent=base, fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=H(NAVY), spaceBefore=8, spaceAfter=3),
        "note": ParagraphStyle("n", parent=base, fontSize=8, leading=11, textColor=H(MUTED), fontName="Helvetica-Oblique"),
        "bullet": ParagraphStyle("bl", parent=base, leftIndent=12, bulletIndent=2, spaceAfter=3),
    }


ST = _styles()


def _p(text, style="b"):
    return Paragraph(escape(str(text)), ST[style])


def _section(title, sub=None):
    out = [Paragraph(escape(title), ST["h1"])]
    rule = Table([[""]], colWidths=[W], rowHeights=[2])
    rule.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.6, H(TEAL))]))
    out += [rule, Spacer(1, 4)]
    if sub:
        out += [Paragraph(escape(sub), ST["note"]), Spacer(1, 4)]
    return out


def _table(rows, widths, right_from=1, left_cols=(), extra_style=()):
    """rows[0] is the header. Strings are wrapped in Paragraphs so long text wraps."""
    data = []
    for i, r in enumerate(rows):
        out = []
        for j, c in enumerate(r):
            if isinstance(c, str):
                s = ParagraphStyle("t", parent=ST["cellr" if j >= right_from and j not in left_cols else "cell"],
                                   textColor=colors.white if i == 0 else H(INK), fontName="Helvetica-Bold" if i == 0 else "Helvetica")
                c = Paragraph(escape(c), s)
            out.append(c)
        data.append(out)
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    style = [("BACKGROUND", (0, 0), (-1, 0), H(NAVY)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
             ("LINEBELOW", (0, -1), (-1, -1), 0.6, H(GRID))]
    style += [("BACKGROUND", (0, i), (-1, i), H(ZEBRA)) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(style + list(extra_style)))
    return t


def _coloured(text, good: bool | None, style="cellr"):
    c = {True: GREEN, False: RED, None: INK}[good]
    return Paragraph(f'<font color="{c}"><b>{escape(text)}</b></font>', ST[style])


def _missing(what):
    return [Paragraph(f"{escape(what)} is not available yet. It will appear once the data exists "
                      "(for example after the nightly job or the relevant analysis job has run).", ST["note"])]


# ---------------------------------------------------------------- charts
def _axis_label(d, x, y, text, anchor="start", size=7, fill=MUTED):
    d.add(String(x, y, text, fontName="Helvetica", fontSize=size, fillColor=H(fill), textAnchor=anchor))


def _donut(weights: dict, title: str) -> Drawing:
    d = Drawing(W / 2 - 4, 170)
    items = sorted(weights.items(), key=lambda kv: -kv[1])
    if len(items) > 7:
        items = items[:6] + [("Other", sum(v for _, v in items[6:]))]
    p = Pie()
    p.x, p.y, p.width, p.height = 6, 22, 110, 110
    p.data = [max(v, 1e-9) for _, v in items]
    p.labels = None
    p.innerRadiusFraction = 0.58
    p.slices.strokeColor, p.slices.strokeWidth = colors.white, 1
    for i in range(len(items)):
        p.slices[i].fillColor = H(PALETTE[i % len(PALETTE)])
    d.add(p)
    _axis_label(d, 61, 74, "Total", "middle", 7)
    _axis_label(d, 61, 64, "100%", "middle", 9, NAVY)
    d.add(String(0, 155, title, fontName="Helvetica-Bold", fontSize=9, fillColor=H(NAVY)))
    for i, (k, v) in enumerate(items):
        y = 136 - i * 15
        d.add(Rect(128, y - 1, 8, 8, fillColor=H(PALETTE[i % len(PALETTE)]), strokeColor=None))
        d.add(String(141, y, f"{k[:16]}  {v * 100:.1f}%", fontName="Helvetica", fontSize=7.5, fillColor=H(INK)))
    return d


def _line_chart(history, drawdown) -> Drawing:
    """Two stacked panels: portfolio value (top) and drawdown (bottom), shared x axis."""
    d = Drawing(W, 250)
    x0, x1 = 52, W - 8
    n = len(history)

    def px(i):
        return x0 + (x1 - x0) * i / max(n - 1, 1)

    vals = [v for _, v in history]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or hi * 0.01 or 1
    lo, hi = lo - pad, hi + pad
    top_y, top_h = 120, 105  # value panel: y from 120 to 225
    py = lambda v: top_y + top_h * (v - lo) / (hi - lo)  # noqa: E731
    d.add(String(0, 238, "Portfolio value at today's holdings (last year)", fontName="Helvetica-Bold", fontSize=9, fillColor=H(NAVY)))
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        d.add(Line(x0, py(v), x1, py(v), strokeColor=H(GRID), strokeWidth=0.4))
        _axis_label(d, x0 - 4, py(v) - 2.5, f"{v / 1e6:.2f}M", "end")
    pts = [(px(i), py(v)) for i, v in enumerate(vals)]
    d.add(Polygon([x0, top_y] + [c for p in pts for c in p] + [x1, top_y], fillColor=H("#cfe9e5"), strokeColor=None))
    d.add(PolyLine([c for p in pts for c in p], strokeColor=H(TEAL), strokeWidth=1.4))
    # drawdown panel: y from 22 to 92
    dd = [x for x in drawdown] if drawdown else []
    d.add(String(0, 103, "Drawdown from running peak", fontName="Helvetica-Bold", fontSize=9, fillColor=H(NAVY)))
    if dd:
        m = min(min(dd), -0.01)
        dy = lambda v: 92 - 70 * (v / m)  # noqa: E731
        d.add(Line(x0, 92, x1, 92, strokeColor=H(MUTED), strokeWidth=0.6))
        for frac in (0, 0.5, 1):
            d.add(Line(x0, dy(m * frac), x1, dy(m * frac), strokeColor=H(GRID), strokeWidth=0.4))
            _axis_label(d, x0 - 4, dy(m * frac) - 2.5, f"{m * frac * 100:.0f}%", "end")
        m_n = len(dd)
        pts = [(x0 + (x1 - x0) * i / max(m_n - 1, 1), dy(v)) for i, v in enumerate(dd)]
        d.add(Polygon([x0, 92] + [c for p in pts for c in p] + [x1, 92], fillColor=H("#f3d3cf"), strokeColor=None))
        d.add(PolyLine([c for p in pts for c in p], strokeColor=H(RED), strokeWidth=1.1))
    for i in sorted({0, n // 4, n // 2, 3 * n // 4, n - 1}):
        _axis_label(d, px(i), 8, history[i][0], "middle")
    return d


def _bar_pairs(var_rows) -> Drawing:
    """Grouped vertical bars: method x (95%, 99%)."""
    d = Drawing(W / 2 - 4, 170)
    d.add(String(0, 155, "VaR by method (Rs)", fontName="Helvetica-Bold", fontSize=9, fillColor=H(NAVY)))
    top = max(max(a or 0, b or 0) for _, a, b in var_rows) * 1.12 or 1
    x0, base, hgt = 40, 30, 105
    for k in range(4):
        y = base + hgt * k / 3
        d.add(Line(x0, y, W / 2 - 10, y, strokeColor=H(GRID), strokeWidth=0.4))
        _axis_label(d, x0 - 3, y - 2.5, f"{top * k / 3 / 1000:,.0f}k", "end", 6.5)
    gw = (W / 2 - 10 - x0) / len(var_rows)
    for i, (label, a, b) in enumerate(var_rows):
        gx = x0 + gw * i + gw * 0.15
        for j, (v, c) in enumerate(((a, TEAL), (b, NAVY))):
            if v is None:
                continue
            bh = hgt * v / top
            d.add(Rect(gx + j * gw * 0.34, base, gw * 0.32, bh, fillColor=H(c), strokeColor=None))
            _axis_label(d, gx + j * gw * 0.34 + gw * 0.16, base + bh + 2, f"{v / 1000:,.0f}k", "middle", 6.5, INK)
        _axis_label(d, x0 + gw * i + gw / 2, base - 11, label, "middle", 7, INK)
    d.add(Rect(x0, 143, 7, 7, fillColor=H(TEAL), strokeColor=None))
    _axis_label(d, x0 + 10, 143, "95%", size=7, fill=INK)
    d.add(Rect(x0 + 40, 143, 7, 7, fillColor=H(NAVY), strokeColor=None))
    _axis_label(d, x0 + 50, 143, "99%", size=7, fill=INK)
    return d


def _hbars(items, title, fmt, height_per=15, width=W, label_w=150) -> Drawing:
    """Diverging horizontal bars around zero. items = [(label, value)]."""
    n = len(items)
    h = 24 + n * height_per
    d = Drawing(width, h)
    d.add(String(0, h - 11, title, fontName="Helvetica-Bold", fontSize=9, fillColor=H(NAVY)))
    lo, hi = min(0, min(v for _, v in items)), max(0, max(v for _, v in items))
    span = (hi - lo) or 1
    x0, x1 = label_w, width - 40
    zx = x0 + (x1 - x0) * (-lo) / span
    d.add(Line(zx, 4, zx, h - 20, strokeColor=H(MUTED), strokeWidth=0.6))
    for i, (label, v) in enumerate(items):
        y = h - 24 - (i + 1) * height_per + 4
        x = x0 + (x1 - x0) * (v - lo) / span
        d.add(Rect(min(zx, x), y, abs(x - zx), height_per - 5, fillColor=H(RED if v < 0 else GREEN), strokeColor=None))
        _axis_label(d, 0, y + 1.5, label[:30], size=7.5, fill=INK)
        if v < 0:
            _axis_label(d, min(zx, x) - 3, y + 1.5, fmt(v), "end", 7, INK)
        else:
            _axis_label(d, max(zx, x) + 3, y + 1.5, fmt(v), "start", 7, INK)
    return d


def _range_chart(rows) -> Drawing:
    """21-day P10-P90 range per holding as % change from the last price, P50 marked."""
    n = len(rows)
    h = 40 + n * 16
    d = Drawing(W, h)
    d.add(String(0, h - 11, "21-day forecast range vs last price (P10 - P50 - P90)", fontName="Helvetica-Bold", fontSize=9, fillColor=H(NAVY)))
    lo = min(r[1] for r in rows)
    hi = max(r[3] for r in rows)
    lo, hi = min(lo, -1.0), max(hi, 1.0)
    x0, x1 = 70, W - 20
    X = lambda v: x0 + (x1 - x0) * (v - lo) / (hi - lo)  # noqa: E731
    d.add(Line(X(0), 16, X(0), h - 22, strokeColor=H(MUTED), strokeWidth=0.6, strokeDashArray=[2, 2]))
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        _axis_label(d, X(v), 4, f"{v:+.0f}%", "middle", 6.5)
    for i, (t, a, m, b) in enumerate(rows):
        y = h - 26 - (i + 1) * 16 + 10
        _axis_label(d, 0, y - 2.5, t, size=7.5, fill=INK)
        d.add(Rect(X(a), y - 3, X(b) - X(a), 6, fillColor=H("#cfe9e5"), strokeColor=H(TEAL), strokeWidth=0.5))
        d.add(Circle(X(m), y, 2.6, fillColor=H(NAVY), strokeColor=None))
    return d


def _side_by_side(a, b):
    t = Table([[a, b]], colWidths=[W / 2, W / 2])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return t


# ---------------------------------------------------------------- page chrome
class _NumberedCanvas(rl_canvas.Canvas):
    """Second pass so every page can say 'Page X of Y'."""

    def __init__(self, *a, portfolio_name="", **kw):
        super().__init__(*a, **kw)
        self._saved, self._name = [], portfolio_name

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved)
        for state in self._saved:
            self.__dict__.update(state)
            if self._pageNumber > 1:
                self._chrome(total)
            super().showPage()
        super().save()

    def _chrome(self, total):
        w, h = A4
        self.setFillColor(H(NAVY))
        self.rect(0, h - 1.1 * cm, w, 1.1 * cm, stroke=0, fill=1)
        self.setFillColor(H(TEAL))
        self.rect(0, h - 1.1 * cm, 0.45 * cm, 1.1 * cm, stroke=0, fill=1)
        self.setFillColor(colors.white)
        self.setFont("Helvetica-Bold", 9)
        self.drawString(1.8 * cm, h - 0.72 * cm, "RiskLens")
        self.setFont("Helvetica", 8)
        self.drawRightString(w - 1.8 * cm, h - 0.72 * cm, self._name[:60])
        self.setStrokeColor(H(GRID))
        self.line(1.8 * cm, 1.35 * cm, w - 1.8 * cm, 1.35 * cm)
        self.setFillColor(H(MUTED))
        self.setFont("Helvetica", 7.5)
        self.drawString(1.8 * cm, 0.9 * cm, f"{self._name[:50]}  |  Confidential: prepared for the portfolio owner only")
        self.drawRightString(w - 1.8 * cm, 0.9 * cm, f"Page {self._pageNumber} of {total}")


def _cover_page(c, doc):
    w, h = A4
    c.saveState()
    c.setFillColor(H(NAVY))
    c.rect(0, h - 7.2 * cm, w, 7.2 * cm, stroke=0, fill=1)
    c.setFillColor(H(TEAL))
    c.rect(0, h - 7.2 * cm, w, 0.28 * cm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 26)
    c.drawString(1.8 * cm, h - 2.6 * cm, "RiskLens")
    c.setFont("Helvetica", 11)
    c.setFillColor(H("#9fd8d0"))
    c.drawString(1.8 * cm, h - 3.3 * cm, "Portfolio risk and stress-testing report")
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 19)
    c.drawString(1.8 * cm, h - 5.4 * cm, doc.portfolio_name[:48])
    c.setFont("Helvetica", 9.5)
    c.drawString(1.8 * cm, h - 6.3 * cm, doc.cover_line[:110])
    c.setFillColor(H(MUTED))
    c.setFont("Helvetica", 7.5)
    c.drawString(1.8 * cm, 0.9 * cm, "Confidential: prepared for the portfolio owner only. Analytical output, not investment advice.")
    c.restoreState()


# ---------------------------------------------------------------- content
def _kpi_strip(risk, regime):
    v = risk["var"]
    tiles = [("MARKET VALUE", pkr(risk["allocation"]["market_value"])), ("1-DAY VaR 95%", pkr(v["var95_1d"])),
             ("ANNUAL VOLATILITY", _pct(risk["ann_vol"] * 100)), ("MAX DRAWDOWN (1Y)", _pct(risk["max_drawdown"] * 100))]
    cw = W / 4
    cells = [[Paragraph(f'<font size="7" color="{MUTED}">{k}</font><br/><font size="13" color="{NAVY}"><b>{escape(val)}</b></font>',
                        ParagraphStyle("k", parent=ST["b"], leading=18)) for k, val in tiles]]
    t = Table(cells, colWidths=[cw] * 4, rowHeights=[46])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), H(PANEL)), ("LINEABOVE", (0, 0), (-1, 0), 2.5, H(TEAL)),
                           ("LINEAFTER", (0, 0), (-2, -1), 1.5, colors.white), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10)]))
    return t


def _regime_badge(regime):
    label = (regime or {}).get("regime")
    if not label:
        return Paragraph("Market regime: not available yet", ST["note"])
    col = {"calm": GREEN, "volatile": AMBER, "stressed": RED}.get(label, MUTED)
    vol = (regime or {}).get("kse_vol_20")
    t = Table([[Paragraph(f'<font color="white"><b>REGIME: {label.upper()}</b></font>', ParagraphStyle("rb", parent=ST["b"], alignment=1)),
                Paragraph(f"KSE-100 20-day annualised volatility "
                          f"{(vol or 0) * 100:.1f}%. Regime compares it with the last five years (calm / volatile / stressed).",
                          ST["small"])]], colWidths=[3.6 * cm, W - 3.6 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), H(col)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (1, 0), (1, 0), 10)]))
    return t


def _takeaways(risk, holdings, stress, alerts, bt):
    out = []
    w = risk["allocation"]["ticker"]
    top = max(w.items(), key=lambda kv: kv[1])
    out.append(f"Largest position: {top[0]} at {top[1] * 100:.1f}% of the portfolio.")
    c = risk["concentration"]
    level = "highly concentrated" if c["hhi"] > 0.25 else "moderately concentrated" if c["hhi"] > 0.15 else "reasonably diversified"
    out.append(f"Concentration (HHI) is {c['hhi']:.3f} (about {c['effective_n']:.1f} equal-sized positions): {level}.")
    rc = risk.get("risk_contribution") or {}
    if rc:
        t, r = max(rc.items(), key=lambda kv: kv[1]["risk_share"])
        out.append(f"{t} contributes the most risk ({r['risk_share'] * 100:.0f}% of portfolio variance vs {r['weight'] * 100:.0f}% of the money).")
    if stress:
        s = min(stress, key=lambda r: float(r["pnl"]))
        out.append(f"Worst stress scenario: {s['name']} would change value by {_sg(s['pnl'])} ({_pct(float(s['pnl_pct']), 1, True)}).")
    if alerts and alerts.get("limits"):
        b = [x for x in alerts["limits"] if x.get("breached")]
        out.append(f"{len(b)} of {len(alerts['limits'])} alert limits are currently breached." if b
                   else f"All {len(alerts['limits'])} alert limits are currently within bounds.")
    elif bt:
        out.append(f"VaR model backtest: {bt['breaches']} breaches in {bt['days']} days vs {bt['expected']:.1f} expected "
                   f"({'accepted' if bt['accepted'] else 'rejected'} by the Kupiec test).")
    return out[:5]


def _holdings_table(holdings):
    if not holdings:
        return _missing("The holdings table")
    rows = [["Ticker", "Sector", "Qty", "Avg cost", "Last price", "Market value", "Wt", "Unreal. P&L", "P&L %", "Risk %"]]
    tv, tcost, known = 0.0, 0.0, True
    for h in holdings:
        pnl, pp = h.get("pnl"), h.get("pnl_pct")
        col = None if pnl is None else pnl >= 0
        rows.append([h["ticker"], h.get("sector") or "-", f"{h['qty']:,.0f}" if float(h['qty']).is_integer() else f"{h['qty']:,.2f}", f"{h['avg_cost']:,.2f}" if h.get("avg_cost") else "-",
                     f"{h['price']:,.2f}", f"{h['value']:,.0f}", _pct(h["weight"] * 100), _coloured(_sg(pnl), col) if pnl is not None else "-",
                     _coloured(_pct(pp, 1, True), col) if pp is not None else "-",
                     _pct(h["risk_share"] * 100, 0) if h.get("risk_share") is not None else "-"])
        tv += h["value"]
        if h.get("avg_cost"):
            tcost += h["avg_cost"] * h["qty"]
        else:
            known = False
    tp = tv - tcost if tcost and known else None
    rows.append(["Total", "", "", "", "", f"{tv:,.0f}", "100%", _coloured(_sg(tp), tp >= 0) if tp is not None else "-",
                 _coloured(_pct(tp / tcost * 100, 1, True), tp >= 0) if tp is not None else "-", "100%"])
    cw = [1.9, 2.0, 1.2, 2.1, 2.1, 2.1, 1.2, 2.4, 1.5, 1.2]
    scale = W / (sum(cw) * cm)
    return _table(rows, [c * cm * scale for c in cw], right_from=2,
                  extra_style=[("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("LINEABOVE", (0, -1), (-1, -1), 0.8, H(NAVY)),
                               ("BACKGROUND", (0, -1), (-1, -1), H(PANEL))])


def _stress_section(stress):
    if not stress:
        return _missing("Stress test results (run 'Stress all' on the Stress page)")
    stress = sorted(stress, key=lambda r: float(r["pnl"]))
    out = [_hbars([(r["name"], float(r["pnl"])) for r in stress[:12]], "Portfolio P&L by scenario (Rs)", _sg), Spacer(1, 6)]
    rows = [["Scenario", "P&L", "% of value", "Top 3 contributors (P&L)"]]
    for r in stress:
        by = r.get("by_asset") or {}
        top = [kv for kv in sorted(by.items(), key=lambda kv: abs(kv[1]["pnl"]), reverse=True)[:3] if abs(kv[1]["pnl"]) >= 0.5]
        rows.append([r["name"], _coloured(_sg(r["pnl"]), float(r["pnl"]) >= 0), _pct(float(r["pnl_pct"]), 2, True),
                     "; ".join(f"{t} {_sg(v['pnl'])}" for t, v in top) or "-"])
    out.append(_table(rows, [4.2 * cm, 3 * cm, 2.1 * cm, W - 9.3 * cm], right_from=1, left_cols=(3,)))
    out.append(Spacer(1, 3))
    out.append(Paragraph("Stress P&L applies the scenario's shocks through each holding's beta, sector and currency exposure. "
                         "It is a what-if estimate, not a forecast.", ST["note"]))
    return out


def _backtest_section(bt):
    if not bt:
        return _missing("The VaR backtest (needs about 2 years of price history)")
    ok = bt["accepted"]
    verdict = Table([[Paragraph(f'<font color="white"><b>{"PASS" if ok else "FAIL"}</b></font>', ParagraphStyle("v", parent=ST["b"], alignment=1, fontSize=12)),
                      Paragraph(f"Over the last {bt['days']} trading days the 95% VaR was breached {bt['breaches']} times; "
                                f"{bt['expected']:.1f} breaches are expected by chance. Kupiec test p-value {bt['p_value']:.3f} "
                                f"(LR {bt['kupiec_lr']:.2f}, critical value 3.84). "
                                + ("The model's loss estimates are statistically consistent with what happened."
                                   if ok else "The model under- or over-states risk for this portfolio; treat VaR with extra caution."), ST["b"])]],
                    colWidths=[2.2 * cm, W - 2.2 * cm])
    verdict.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), H(GREEN if ok else RED)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                 ("BOX", (0, 0), (-1, -1), 0.5, H(GRID)), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                                 ("LEFTPADDING", (1, 0), (1, 0), 10)]))
    out = [verdict, Spacer(1, 5)]
    rows = [["Window (days)", "Breaches", "Expected", "Breach rate", "Kupiec p-value", "Result"],
            [str(bt["days"]), str(bt["breaches"]), f"{bt['expected']:.1f}", _pct(bt["breaches"] / bt["days"] * 100, 1),
             f"{bt['p_value']:.3f}", _coloured("Pass" if ok else "Fail", ok)]]
    out.append(_table(rows, [W / 6] * 6))
    if bt.get("breach_dates"):
        out += [Spacer(1, 4), Paragraph("Most recent breach dates: " + ", ".join(bt["breach_dates"][-8:]), ST["small"])]
    return out


def _forecast_section(fc, ev):
    if not fc:
        return _missing("Forecasts")
    out = []
    ver = fc[0].get("model_version", "")
    rows = [["Ticker", "Last price", "5d P10", "5d P50", "5d P90", "21d P10", "21d P50", "21d P90", "21d P50 chg"]]
    rng = []
    for f in fc:
        a, b = f.get(5), f.get(21)
        last = f["last"]
        rows.append([f["ticker"], f"{last:,.2f}"] + [f"{a[k]:,.2f}" if a else "-" for k in ("p10", "p50", "p90")]
                    + [f"{b[k]:,.2f}" if b else "-" for k in ("p10", "p50", "p90")] + [_pct((b["p50"] / last - 1) * 100, 1, True) if b else "-"])
        if b:
            rng.append((f["ticker"], (b["p10"] / last - 1) * 100, (b["p50"] / last - 1) * 100, (b["p90"] / last - 1) * 100))
    if rng:
        out += [_range_chart(rng), Spacer(1, 6)]
    cw = [1.7, 2, 1.8, 1.8, 1.8, 1.9, 1.9, 1.9, 2.1]
    out.append(_table(rows, [c * cm * W / (sum(cw) * cm) for c in cw], right_from=1))
    out += [Spacer(1, 4), Paragraph(f"P10 / P50 / P90 are the 10th, 50th and 90th percentile of the model's price forecast"
                                    f"{' (model ' + escape(ver) + ')' if ver else ''}; the true price should land inside P10-P90 about 80% of the time.", ST["small"])]
    if ev and ev.get("horizons"):
        h5, h21 = ev["horizons"].get("5", {}), ev["horizons"].get("21", {})
        txt = ("<b>Honest accuracy note.</b> On a 12-month walk-forward test the model performs about as well as a simple "
               "no-change baseline: ")
        parts = []
        for lab, h in (("5-day", h5), ("21-day", h21)):
            if h.get("mae_vs_zero"):
                parts.append(f"{lab} MAE is {h['mae_vs_zero']:.3f}x the no-change baseline (1.0 = identical), direction accuracy "
                             f"{h.get('direction_accuracy', 0) * 100:.0f}%, P10-P90 band coverage {h.get('band_coverage', 0) * 100:.0f}% (target 80%)")
        out += [Spacer(1, 5), Paragraph(txt + "; ".join(parts) + ". Treat forecasts as uncertainty ranges, not predictions to act on.", ST["b"])]
    else:
        out += [Spacer(1, 5), Paragraph("<b>Honest accuracy note.</b> Short-horizon price forecasts are inherently noisy; expect the model to "
                                        "perform about as well as a no-change baseline. Treat these as ranges, not predictions.", ST["b"])]
    return out


def _alerts_section(al):
    if not al or not al.get("limits"):
        return _missing("Alert limits (none have been configured for this portfolio)")
    rows = [["Metric", "Limit", "Current value", "Status"]]
    for x in al["limits"]:
        rows.append([x["label"], x["threshold"], x["value"], _coloured("BREACHED" if x["breached"] else "OK", not x["breached"])])
    out = [_table(rows, [7 * cm, 3 * cm, 3.5 * cm, W - 13.5 * cm], right_from=1)]
    ev = al.get("events") or []
    out.append(Paragraph("Recent breaches", ST["h2"]))
    if ev:
        out.append(_table([["When (PKT)", "Metric", "Value at breach"]] + [[e["when"], e["label"], e["value"]] for e in ev[:10]],
                          [4.5 * cm, 8 * cm, W - 12.5 * cm], right_from=2))
    else:
        out.append(Paragraph("No alert has fired for this portfolio yet.", ST["note"]))
    return out


METHODS = [
    ("Historical VaR / expected shortfall", "Percentiles of the portfolio's daily returns over the last two years of prices, applied to today's weights."),
    ("Monte Carlo VaR", "10,000 simulated 21-day paths drawn from the covariance of the last year's returns, with volatility scaled up in volatile or stressed regimes."),
    ("Volatility, Sharpe, beta, drawdown", "Calculated on the last 252 trading days of log returns; the risk-free rate is a configured T-bill proxy; beta is measured against the KSE-100."),
    ("Risk contribution", "Each holding's share of portfolio variance, from the covariance matrix and current weights."),
    ("Stress tests", "Preset and custom shocks to the KSE-100, USD/PKR, gold and interest rates, mapped to each holding by beta, sector and currency exposure."),
    ("Regime", "KSE-100 20-day volatility ranked against its last five years: calm, volatile or stressed."),
    ("Forecasts", "Gradient-boosted trees (XGBoost) on price and volatility features, served via Amazon SageMaker; P10/P50/P90 bands calibrated on past folds."),
    ("AI narrative", "Written by Amazon Nova (via Amazon Bedrock) from the numbers in this report only; it never supplies figures of its own."),
]
LIMITS = [
    "Historical methods assume the future resembles the recent past; they understate risk in unprecedented conditions.",
    "Prices are daily closes: intraday moves, liquidity and trading costs are not modelled.",
    "No split or bonus-share adjustment: a one-day move beyond +/-11% is flagged as suspect and excluded from return statistics.",
    "Stress P&L uses linear beta mappings and ignores second-order effects and correlation breakdown.",
    "Forecast accuracy is close to a no-change baseline; bands show uncertainty, not direction.",
    "Unrealised P&L uses the average cost you entered; taxes, dividends and fees are excluded.",
]


def _methodology(coverage):
    out = _section("Methodology and disclaimer")
    cov = (f"PSX daily closing prices ({coverage['start']} to {coverage['end']}, {coverage['n_days']:,} trading days in this portfolio's history); "
           if coverage else "PSX daily closing prices, 2017-2026; ")
    out.append(Paragraph("<b>Data source.</b> " + escape(cov) + "KSE-100 index, USD/PKR and gold series come from the same pipeline. "
                         "Data is refreshed each trading day and validated on ingest.", ST["b"]))
    out += [Paragraph("Methods", ST["h2"]),
            _table([["Method", "How it is calculated"]] + [[a, b] for a, b in METHODS], [5 * cm, W - 5 * cm], right_from=9),
            Paragraph("Limitations", ST["h2"])]
    out += [Paragraph(escape(x), ST["bullet"], bulletText="•") for x in LIMITS]
    box = Table([[Paragraph("<b>Analytical output, not investment advice.</b> RiskLens is a university project that estimates risk from "
                            "historical data. Nothing in this report is a recommendation to buy, sell or hold any security. "
                            "Past performance does not predict future results. Verify figures before relying on them.", ST["b"])]],
                colWidths=[W])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), H("#fdf3e1")), ("LINEBEFORE", (0, 0), (0, -1), 3, H(AMBER)),
                             ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("LEFTPADDING", (0, 0), (-1, -1), 10)]))
    return out + [Spacer(1, 10), box]


def _narrative_flowables(narrative):
    heads = ("Summary", "Where the risk comes from", "Scenarios and forecasts", "What to watch")
    out = []
    for line in (narrative or "").split("\n"):
        s = line.strip().strip("*#").strip().rstrip(":")
        if not s:
            continue
        out.append(Paragraph(escape(s), ST["h2"]) if s in heads else Paragraph(escape(line.strip()), ST["b"]))
    return out


def build_pdf(portfolio_name: str, risk: dict, stress_rows: list[dict], narrative: str | None, mc: dict | None,
              extra: dict | None = None) -> bytes:
    x = extra or {}
    stress = x.get("stress") or stress_rows or []
    holdings, regime = x.get("holdings") or [], risk.get("regime")
    v = risk["var"]
    now = datetime.now(PKT)
    cov = x.get("coverage")
    cover_line = " | ".join(p for p in (
        f"Owner: {x['owner_email']}" if x.get("owner_email") else "", f"Prices as of {risk['as_of']}",
        f"Generated {now:%d %b %Y %H:%M} PKT") if p)

    buf = io.BytesIO()
    doc = BaseDocTemplate(buf, pagesize=A4, title=f"RiskLens report - {portfolio_name}", author="RiskLens", subject="Portfolio risk report")
    doc.portfolio_name, doc.cover_line = portfolio_name, cover_line
    fw, fh = W, A4[1]
    doc.addPageTemplates([
        PageTemplate("cover", [Frame(1.8 * cm, 1.6 * cm, fw, fh - 7.2 * cm - 2.2 * cm, id="c", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)],
                     onPage=_cover_page),
        PageTemplate("body", [Frame(1.8 * cm, 1.7 * cm, fw, fh - 1.1 * cm - 1.7 * cm - 0.6 * cm, id="b", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)]),
    ])

    s: list = [Spacer(1, 4)]
    # ---- cover
    s += [_kpi_strip(risk, regime), Spacer(1, 12), _regime_badge(regime), Spacer(1, 12)]
    meta = [["Portfolio", portfolio_name], ["Owner", x.get("owner_email") or "-"], ["Prices as of", risk["as_of"]],
            ["Generated", f"{now:%d %b %Y, %H:%M} PKT"], ["Holdings", str(len(risk["allocation"]["ticker"]))],
            ["Data coverage", f"{cov['start']} to {cov['end']} ({cov['n_days']:,} trading days)" if cov else "PSX daily closes"]]
    mt = Table([[Paragraph(f'<font color="{MUTED}">{escape(a)}</font>', ST["b"]), Paragraph(f"<b>{escape(b)}</b>", ST["b"])] for a, b in meta],
               colWidths=[3.5 * cm, W - 3.5 * cm])
    mt.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, H(GRID)), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    s += [mt, Spacer(1, 14), Paragraph("Contents", ST["h2"]),
          Paragraph("1. Executive summary &nbsp; 2. Holdings &nbsp; 3. Allocation and performance &nbsp; 4. Risk metrics &nbsp; "
                    "5. Stress tests &nbsp; 6. VaR backtest &nbsp; 7. Forecasts &nbsp; 8. Alerts &nbsp; 9. Methodology and disclaimer", ST["b"]),
          NextPageTemplate("body"), PageBreak()]

    # ---- executive summary
    s += _section("Executive summary")
    s.append(Paragraph("Key takeaways", ST["h2"]))
    s += [Paragraph(escape(t), ST["bullet"], bulletText="•") for t in _takeaways(risk, holdings, stress, x.get("alerts"), x.get("backtest"))]
    s.append(Paragraph("AI risk narrative", ST["h2"]))
    if narrative and narrative.strip():
        box = Table([[_narrative_flowables(narrative)]], colWidths=[W])
        box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), H(ZEBRA)), ("LINEBEFORE", (0, 0), (0, -1), 3, H(TEAL)),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        s += [box, Paragraph("AI-generated by Amazon Nova, not investment advice. Every figure comes from the RiskLens risk engine.", ST["note"])]
    else:
        s += _missing("The AI narrative")

    # ---- holdings
    s += [Spacer(1, 12)] + _section("Holdings", "Values at the latest close. Risk % is each holding's share of portfolio variance.")
    s.append(_holdings_table(holdings))

    # ---- allocation & performance
    s += [PageBreak()] + _section("Allocation and performance")
    alloc = risk["allocation"]
    s.append(_side_by_side(_donut(alloc["ticker"], "Allocation by asset"), _donut(alloc["sector"], "Allocation by sector")))
    s.append(Spacer(1, 6))
    hist = x.get("history")
    dd = [d["dd"] for d in risk.get("drawdown_series") or []]
    if hist and len(hist) > 2:
        s.append(_line_chart(hist, dd))
    else:
        s += _missing("The value and drawdown chart")

    # ---- risk metrics
    s += [PageBreak()] + _section("Risk metrics")
    mrows = [("Annual volatility", _pct(risk["ann_vol"] * 100)), ("Sharpe ratio", f"{risk['sharpe']:.2f}"),
             ("Beta vs KSE-100", f"{risk['beta_kse100']:.2f}"), ("Max drawdown (1y)", _pct(risk["max_drawdown"] * 100)),
             ("1-day VaR 95%", pkr(v["var95_1d"])), ("1-day VaR 99%", pkr(v["var99_1d"])), ("Expected shortfall 95%", pkr(v["es95_1d"])),
             ("Concentration (HHI)", f"{risk['concentration']['hhi']:.3f}"), ("Effective holdings", f"{risk['concentration']['effective_n']:.1f}")]
    if mc:
        mrows += [("Monte Carlo 21-day VaR 95%", pkr(mc["var95"])), ("Monte Carlo 21-day VaR 99%", pkr(mc["var99"]))]
    s.append(_table([["Metric", "Value", "What it means"]] + [[k, val, METRIC_HELP[k]] for k, val in mrows], [4.6 * cm, 3 * cm, W - 7.6 * cm],
                    right_from=1, left_cols=(2,)))
    if not mc:
        s.append(Paragraph("Monte Carlo VaR: not available yet (run the Monte Carlo job from the Report page).", ST["note"]))
    bars = [("Historical", v["var95_1d"], v["var99_1d"])]
    if mc:
        bars.append(("Monte Carlo 21d", mc["var95"], mc["var99"]))
    if v.get("es95_1d") is not None:
        bars.append(("ES (95%)", v["es95_1d"], None))
    rc = risk.get("risk_contribution") or {}
    rc_items = sorted(rc.items(), key=lambda kv: -kv[1]["risk_share"])[:8]
    s += [Spacer(1, 8), _side_by_side(_bar_pairs(bars), _hbars([(t, r["risk_share"] * 100) for t, r in rc_items], "Share of portfolio risk (%)",
                                                              lambda v_: f"{v_:.0f}%", width=W / 2 - 4, label_w=48))]
    s.append(Paragraph("VaR methods use different horizons (1 day historical, 21 days Monte Carlo) so they are not directly comparable in size. "
                       "Expected shortfall is one-day.", ST["note"]))

    # ---- stress / backtest
    s += [PageBreak()] + _section("Stress tests", "Latest result per scenario, worst first.") + _stress_section(stress)
    s += [Spacer(1, 14)] + _section("VaR backtest") + _backtest_section(x.get("backtest"))

    # ---- forecasts
    s += [PageBreak()] + _section("Forecasts", "Model price ranges for each holding. Not predictions to act on.")
    s += _forecast_section(x.get("forecasts"), x.get("eval"))

    # ---- alerts
    s += [Spacer(1, 14)] + _section("Alerts") + _alerts_section(x.get("alerts"))

    # ---- methodology
    s += [PageBreak()] + _methodology(cov)

    doc.build(s, canvasmaker=lambda *a, **kw: _NumberedCanvas(*a, portfolio_name=portfolio_name, **kw))
    return buf.getvalue()
