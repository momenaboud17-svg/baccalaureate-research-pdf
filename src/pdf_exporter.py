import os
import re
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import arabic_reshaper
from bidi.algorithm import get_display

FONT_NAME = "ArabicFont"
FONT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "fonts",
    "Amiri-Regular.ttf",
)


def _ar(text):
    if text is None:
        return ""
    s = str(text)
    if re.search(r"[\u0600-\u06FF]", s):
        reshaped = arabic_reshaper.reshape(s)
        return get_display(reshaped)
    return s


def _ensure_font():
    if FONT_NAME not in pdfmetrics.getRegisteredFontNames() and os.path.exists(FONT_PATH):
        pdfmetrics.registerFont(TTFont(FONT_NAME, FONT_PATH))
    return FONT_NAME if FONT_NAME in pdfmetrics.getRegisteredFontNames() else "Helvetica"


def generate_project_pdf(data=None, output_dir="/tmp/outputs", **kwargs):
    merged = {}
    if isinstance(data, dict):
        merged.update(data)
    merged.update(kwargs)

    resolved_output_dir = merged.get("output_dir") or output_dir or "/tmp/outputs"
    os.makedirs(resolved_output_dir, exist_ok=True)

    font = _ensure_font()
    title = (
        merged.get("title")
        or merged.get("project_title")
        or merged.get("topic")
        or "research_project"
    )
    safe_name = re.sub(r"[^\w\-]+", "_", str(title)).strip("_") or "research_project"
    pdf_path = os.path.join(resolved_output_dir, f"Research_{safe_name}.pdf")

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "ArabicBody",
        parent=styles["Normal"],
        fontName=font,
        fontSize=12,
        leading=20,
        alignment=2,
        textColor=colors.black,
    )
    heading_style = ParagraphStyle(
        "ArabicHeading",
        parent=styles["Heading2"],
        fontName=font,
        fontSize=15,
        leading=24,
        alignment=2,
        textColor=colors.HexColor("#0F294A"),
    )

    story = []
    story.append(Paragraph(_ar(title), heading_style))
    story.append(Spacer(1, 12))

    meta_rows = [
        [_ar(merged.get("subject", "")), _ar("المادة الدراسية")],
        [_ar(merged.get("grade", "")), _ar("الفصل")],
        [_ar(merged.get("team_name", "")), _ar("اسم الفريق")],
        [_ar(merged.get("students", "")).replace("\n", "<br/>"), _ar("أسماء الطلاب")],
        [_ar(merged.get("date", "")), _ar("التاريخ")],
    ]
    table = Table(meta_rows, colWidths=[340, 180])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("LEADING", (0, 0), (-1, -1), 16),
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#EEF3FA")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 16))

    content = (
        merged.get("report_markdown")
        or merged.get("content")
        or merged.get("research_text")
        or merged.get("text")
        or merged.get("markdown")
        or ""
    )
    for block in str(content).split("\n"):
        cleaned = block.strip()
        if cleaned:
            cleaned = re.sub(r"^#{1,6}\s*", "", cleaned).replace("**", "")
            story.append(Paragraph(_ar(cleaned), body_style))
            story.append(Spacer(1, 6))

    doc.build(story)
    return pdf_path