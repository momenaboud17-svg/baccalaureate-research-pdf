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


def _pick_first(source: dict, keys: list, default: str = "") -> str:
    for key in keys:
        if key in source and source[key] is not None:
            val = source[key]
            if isinstance(val, (list, tuple)):
                joined = "، ".join(str(x).strip() for x in val if str(x).strip())
                if joined:
                    return joined
            else:
                s = str(val).strip()
                if s:
                    return s
    return default


def _ar(text) -> str:
    if text is None:
        return ""
    s = str(text).strip()
    if not s:
        return ""
    if re.search(r"[\u0600-\u06FF]", s):
        reshaped = arabic_reshaper.reshape(s)
        return get_display(reshaped, base_dir="R")
    return s


def _ensure_font() -> str:
    if FONT_NAME not in pdfmetrics.getRegisteredFontNames() and os.path.exists(FONT_PATH):
        pdfmetrics.registerFont(TTFont(FONT_NAME, FONT_PATH))
    return FONT_NAME if FONT_NAME in pdfmetrics.getRegisteredFontNames() else "Helvetica"


def generate_project_pdf(data=None, output_dir="/tmp/outputs", **kwargs) -> str:
    merged = {}
    if isinstance(data, dict):
        merged.update(data)
    merged.update(kwargs)

    resolved_output_dir = merged.get("output_dir") or output_dir or "/tmp/outputs"
    os.makedirs(resolved_output_dir, exist_ok=True)

    font = _ensure_font()

    title = _pick_first(
        merged,
        ["title", "project_title", "research_title", "topic", "subject_title", "name"],
        default="بحث أكاديمي",
    )
    subject = _pick_first(
        merged,
        ["subject", "course", "course_name", "material", "discipline", "track"],
        default="-",
    )
    grade = _pick_first(
        merged,
        ["grade", "class_name", "classroom", "level", "year", "unit"],
        default="-",
    )
    team_name = _pick_first(
        merged,
        ["team_name", "team", "group_name", "group"],
        default="-",
    )
    students = _pick_first(
        merged,
        ["students", "student_names", "members", "team_members", "authors", "student_name"],
        default="-",
    )
    date_val = _pick_first(
        merged,
        ["date", "created_at", "submission_date", "today"],
        default="-",
    )

    safe_name = re.sub(r"[^\w\-]+", "_", str(title)).strip("_") or "research_project"
    pdf_path = os.path.join(resolved_output_dir, f"Research_{safe_name}.pdf")

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        rightMargin=34,
        leftMargin=34,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ArabicTitle",
        parent=styles["Heading1"],
        fontName=font,
        fontSize=19,
        leading=28,
        alignment=1,  # توسيط العنوان الرئيسي
        textColor=colors.HexColor("#0B2545"),
        spaceAfter=8,
    )
    section_heading_style = ParagraphStyle(
        "ArabicSectionHeading",
        parent=styles["Heading2"],
        fontName=font,
        fontSize=15.5,
        leading=24,
        alignment=2,  # يمين
        textColor=colors.HexColor("#13315C"),
        spaceBefore=12,
        spaceAfter=6,
    )
    sub_heading_style = ParagraphStyle(
        "ArabicSubHeading",
        parent=styles["Heading3"],
        fontName=font,
        fontSize=14,
        leading=22,
        alignment=2,  # يمين
        textColor=colors.HexColor("#1E4D7B"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "ArabicBody",
        parent=styles["Normal"],
        fontName=font,
        fontSize=13,
        leading=22,
        alignment=2,  # يمين
        textColor=colors.HexColor("#111827"),
        spaceAfter=4,
    )
    table_label_style = ParagraphStyle(
        "TableLabel",
        parent=styles["Normal"],
        fontName=font,
        fontSize=12.5,
        leading=18,
        alignment=2,
        textColor=colors.HexColor("#0B2545"),
    )
    table_value_style = ParagraphStyle(
        "TableValue",
        parent=styles["Normal"],
        fontName=font,
        fontSize=12.5,
        leading=18,
        alignment=2,
        textColor=colors.HexColor("#111827"),
    )

    story = []
    story.append(Paragraph(_ar(title), title_style))
    story.append(Spacer(1, 10))

    students_formatted = "<br/>".join(
        _ar(line.strip()) for line in str(students).splitlines() if line.strip()
    ) or _ar("-")

    meta_rows = [
        [Paragraph(_ar(subject), table_value_style), Paragraph(_ar("المادة الدراسية"), table_label_style)],
        [Paragraph(_ar(grade), table_value_style), Paragraph(_ar("الفصل / الوحدة"), table_label_style)],
        [Paragraph(_ar(team_name), table_value_style), Paragraph(_ar("اسم الفريق"), table_label_style)],
        [Paragraph(students_formatted, table_value_style), Paragraph(_ar("أسماء الطلاب"), table_label_style)],
        [Paragraph(_ar(date_val), table_value_style), Paragraph(_ar("التاريخ"), table_label_style)],
    ]

    table = Table(meta_rows, colWidths=[355, 170])
    table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#E8EEF5")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#FFFFFF")),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 18))

    content = _pick_first(
        merged,
        ["report_markdown", "content", "research_text", "text", "markdown", "report"],
        default="",
    )

    for raw_line in str(content).splitlines():
        line = raw_line.strip()
        if not line:
            story.append(Spacer(1, 5))
            continue
        if line in ("---", "***", "___"):
            story.append(Spacer(1, 8))
            continue

        if line.startswith("## ") or line.startswith("# "):
            clean_h = re.sub(r"^#{1,6}\s*", "", line).replace("**", "").strip()
            story.append(Paragraph(_ar(clean_h), section_heading_style))
        elif line.startswith("### ") or re.match(r"^\d+[\-\)]\s+", line):
            clean_sh = re.sub(r"^#{1,6}\s*", "", line).replace("**", "").strip()
            story.append(Paragraph(_ar(clean_sh), sub_heading_style))
        else:
            clean_b = re.sub(r"^#{1,6}\s*", "", line).replace("**", "").strip()
            story.append(Paragraph(_ar(clean_b), body_style))

    doc.build(story)
    return pdf_path