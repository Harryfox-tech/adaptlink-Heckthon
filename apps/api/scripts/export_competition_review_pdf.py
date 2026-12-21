"""Render the source-bound enterprise review report; no new claims or data."""
from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def render(source: Path, target: Path, regular: Path, bold: Path):
    pdfmetrics.registerFont(TTFont("ReviewCN", str(regular), subfontIndex=0))
    pdfmetrics.registerFont(TTFont("ReviewCNBold", str(bold), subfontIndex=0))
    pdfmetrics.registerFontFamily("ReviewCN", normal="ReviewCN", bold="ReviewCNBold", italic="ReviewCN", boldItalic="ReviewCNBold")
    navy, blue, gray = colors.HexColor("#153653"), colors.HexColor("#315ee8"), colors.HexColor("#516376")
    base = {"fontName": "ReviewCN", "wordWrap": "CJK", "textColor": navy, "alignment": TA_LEFT, "splitLongWords": True}
    styles = {
        "body": ParagraphStyle("ReviewBody", **base, fontSize=10, leading=16, spaceAfter=8),
        "h2": ParagraphStyle("ReviewSection", **{**base, "fontName": "ReviewCNBold"}, fontSize=15, leading=22, spaceBefore=20, spaceAfter=10, keepWithNext=True),
        "h3": ParagraphStyle("ReviewSubsection", **{**base, "fontName": "ReviewCNBold"}, fontSize=11.5, leading=18, spaceBefore=12, spaceAfter=7, keepWithNext=True),
        "cell": ParagraphStyle("ReviewCell", **base, fontSize=8.5, leading=13, spaceAfter=0),
    }
    styles["title"] = ParagraphStyle("ReviewTitle", **{**base, "fontName": "ReviewCNBold"}, fontSize=22, leading=31, spaceBefore=16, spaceAfter=20, keepWithNext=True)
    def text(value):
        value = html.escape(value)
        value = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", value)
        return re.sub(r"`([^`]+)`", r"\1", value)
    width = A4[0] - 36 * mm
    story = []
    lines = source.read_text(encoding="utf-8").splitlines()
    report_date = next((m[1] for line in lines if (m:=re.search(r"版本：(\d{4}-\d{2}-\d{2})",line))),"2026-11-13")
    i = 0
    while i < len(lines):
        value = lines[i].strip()
        if not value:
            i += 1
            continue
        if value.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            n = max(len(r) for r in rows)
            data = [[Paragraph(text(c), styles["cell"]) for c in r + [""] * (n - len(r))] for r in rows]
            weights = [max(4, min(20, max(len(r[col]) for r in rows if col < len(r)))) for col in range(n)]
            widths = [width * w / sum(weights) for w in weights]
            table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2fd")),
                ("LINEABOVE", (0, 0), (-1, 0), .8, blue), ("LINEBELOW", (0, 0), (-1, 0), .6, colors.HexColor("#ccd7eb")),
                ("LINEBELOW", (0, 1), (-1, -1), .35, colors.HexColor("#e2e7ee")),
                ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]))
            story += [table, Spacer(1, 8)]
            continue
        if value.startswith("# "):
            story.append(Paragraph(text(value[2:]), styles["title"]))
        elif value.startswith("## "):
            story.append(Paragraph(text(value[3:]), styles["h2"]))
        elif value.startswith("### "):
            story.append(Paragraph(text(value[4:]), styles["h3"]))
        else:
            story.append(Paragraph(("• " if value.startswith("- ") else "") + text(value[2:] if value.startswith("- ") else value), styles["body"]))
        i += 1
    target.parent.mkdir(parents=True, exist_ok=True)
    def page(canvas, doc):
        canvas.saveState()
        canvas.setFont("ReviewCNBold", 9)
        canvas.setFillColor(navy)
        canvas.drawString(18 * mm, A4[1] - 13 * mm, "AdaptLink  ·  产教智对")
        canvas.setFont("ReviewCN", 8)
        canvas.setFillColor(gray)
        canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 13 * mm, "企业赛方案评审稿  |  "+report_date)
        canvas.setStrokeColor(colors.HexColor("#dbe3ed"))
        canvas.line(18 * mm, A4[1] - 17 * mm, A4[0] - 18 * mm, A4[1] - 17 * mm)
        canvas.drawString(18 * mm, 12 * mm, "真实资料、分析假设与拟议措施分别列示；非学校已批准方案")
        canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, str(doc.page))
        canvas.restoreState()
    document = SimpleDocTemplate(str(target), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=23 * mm, bottomMargin=22 * mm,
                                 title="北航双专业培养调整方案评审稿", author="AdaptLink参赛分析工作稿")
    document.build(story, onFirstPage=page, onLaterPages=page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--font", type=Path, default=Path("C:/Windows/Fonts/msyh.ttc"))
    parser.add_argument("--bold-font", type=Path, default=Path("C:/Windows/Fonts/msyhbd.ttc"))
    args = parser.parse_args()
    render(args.source, args.target, args.font, args.bold_font)
    print("Review PDF rendered:", args.target)
