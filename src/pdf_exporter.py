import os
import re
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

try:
    import arabic_reshaper
except ImportError:
    arabic_reshaper = None

try:
    from bidi.algorithm import get_display as bidi_get_display
except Exception:
    bidi_get_display = None


NAVY = colors.HexColor("#0f294a")
ROYAL_BLUE = colors.HexColor("#1d4ed8")
ACCENT_BLUE = colors.HexColor("#2563eb")
SOFT_BLUE_BG = colors.HexColor("#eff6ff")
ICE_BORDER = colors.HexColor("#bfdbfe")
CARD_BG = colors.HexColor("#f8fafc")
ROW_ALT = colors.HexColor("#f1f5f9")
BORDER_GRAY = colors.HexColor("#cbd5e1")
MUTED_GRAY = colors.HexColor("#64748b")
TEXT_DARK = colors.HexColor("#0f172a")
TEXT_BODY = colors.HexColor("#1e293b")


def _register_arabic_font() -> str:
    font_candidates = [
        ("ArabicArial", r"C:\Windows\Fonts\arial.ttf"),
        ("ArabicTahoma", r"C:\Windows\Fonts\tahoma.ttf"),
    ]
    for font_name, font_path in font_candidates:
        if os.path.isfile(font_path):
            if font_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(font_name, font_path))
            return font_name
    return "Helvetica"


def _has_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", text or ""))


def _shape_text(text: str, use_arabic_font: bool) -> str:
    if not text:
        return ""
    if not use_arabic_font or not _has_arabic(text):
        return text
    shaped = arabic_reshaper.reshape(text) if arabic_reshaper else text
    if bidi_get_display:
        try:
            return bidi_get_display(shaped)
        except Exception:
            return shaped
    return shaped


def _format_text(text: str, font_name: str, use_arabic_font: bool) -> str:
    escaped = (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    parts = re.split(r"(\*\*.*?\*\*|\*[^\*]+?\*)", escaped)
    rendered = []
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            inner = _shape_text(part[2:-2], use_arabic_font)
            rendered.append(f"<b>{inner}</b>")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            inner = _shape_text(part[1:-1], use_arabic_font)
            rendered.append(inner)
        else:
            rendered.append(_shape_text(part, use_arabic_font))
    joined = "".join(rendered)
    return f'<font name="{font_name}">{joined}</font>'


def _arabic_heading_map(heading: str) -> str:
    cleaned = heading.strip().rstrip(":")
    mapping = {
        "abstract & research scope": "الملخص ونطاق البحث",
        "introduction & main research question": "المقدمة والسؤال الرئيسي للبحث",
        "main research question": "السؤال الرئيسي للبحث",
        "main project question": "السؤال الرئيسي للمشروع",
        "guiding questions": "الأسئلة الفرعية",
        "analytical sections (sub-questions & core dimensions)": "المحاور التحليلية والأسئلة الفرعية",
        "comparative & integrative synthesis": "المقارنة والتحليل التكاملي",
        "conclusion & practical recommendations": "الخاتمة والتوصيات العملية",
        "conclusion": "الخاتمة",
        "references": "المراجع",
    }
    return mapping.get(cleaned.lower(), cleaned)


def generate_project_pdf(
    report_markdown: str,
    subject_name: str,
    group_name: str,
    students_list: str = "",
    output_dir: str = "/tmp/outputs",
    research_topic: str = "",
    class_label: str = "",
) -> str:
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_group = re.sub(r"[^\w\-]+", "_", group_name.strip() or "Team")
    filename = f"Research_{safe_group}_{timestamp}.pdf"
    output_path = os.path.join(output_dir, filename)

    font_name = _register_arabic_font()
    use_arabic_font = font_name != "Helvetica"

    effective_topic = (research_topic or subject_name or "البحث الأكاديمي").strip()
    short_topic = (
        effective_topic
        if len(effective_topic) <= 55
        else effective_topic[:52].rstrip() + "..."
    )

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2.25 * cm,
    )

    styles = getSampleStyleSheet()
    kicker_style = ParagraphStyle(
        "KickerStyle",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=11,
        leading=15.5,
        textColor=colors.HexColor("#dbeafe"),
        spaceAfter=0,
    )
    title_style = ParagraphStyle(
        "CoverTitle",
        parent=styles["Heading1"],
        fontName=font_name,
        fontSize=23,
        leading=31,
        textColor=NAVY,
        spaceAfter=5,
    )
    meta_label_style = ParagraphStyle(
        "MetaLabelStyle",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=12,
        leading=18,
        textColor=ROYAL_BLUE,
        spaceAfter=0,
    )
    meta_val_style = ParagraphStyle(
        "MetaValStyle",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=12.5,
        leading=19,
        textColor=TEXT_BODY,
        spaceAfter=0,
    )
    h1_style = ParagraphStyle(
        "CustomH1",
        parent=styles["Heading1"],
        fontName=font_name,
        fontSize=18,
        leading=26,
        textColor=NAVY,
        spaceBefore=14,
        spaceAfter=7,
    )
    h2_style = ParagraphStyle(
        "CustomH2",
        parent=styles["Heading2"],
        fontName=font_name,
        fontSize=15,
        leading=22,
        textColor=ROYAL_BLUE,
        spaceBefore=12,
        spaceAfter=6,
    )
    question_box_style = ParagraphStyle(
        "QuestionBoxStyle",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=12.5,
        leading=20,
        textColor=TEXT_DARK,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=12.5,
        leading=20,
        textColor=TEXT_BODY,
        spaceAfter=10,
    )
    ref_style = ParagraphStyle(
        "RefStyle",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=12,
        leading=18.5,
        textColor=TEXT_BODY,
        leftIndent=10,
        spaceAfter=10,
    )

    story = []

    top_ribbon = Table(
        [[Paragraph(_format_text("ورقة بحثية أكاديمية — البكالوريا", font_name, use_arabic_font), kicker_style)]],
        colWidths=[17 * cm],
    )
    top_ribbon.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    story.append(top_ribbon)

    title_block = Table(
        [[Paragraph(_format_text(effective_topic, font_name, use_arabic_font), title_style)]],
        colWidths=[17 * cm],
    )
    title_block.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SOFT_BLUE_BG),
                ("BOX", (0, 0), (-1, -1), 1.0, ICE_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 14),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
            ]
        )
    )
    story.append(title_block)
    story.append(Spacer(1, 8))

    meta_rows = []

    def add_meta_row(label_text: str, value_paragraph: Paragraph):
        meta_rows.append(
            [
                Paragraph(_format_text(label_text, font_name, use_arabic_font), meta_label_style),
                value_paragraph,
            ]
        )

    if subject_name.strip():
        add_meta_row(
            "المادة الدراسية",
            Paragraph(_format_text(subject_name.strip(), font_name, use_arabic_font), meta_val_style),
        )
    if class_label.strip():
        add_meta_row(
            "الفصل / الشعبة",
            Paragraph(_format_text(class_label.strip(), font_name, use_arabic_font), meta_val_style),
        )
    add_meta_row(
        "اسم الفريق",
        Paragraph(_format_text(group_name.strip() or "فريق البحث", font_name, use_arabic_font), meta_val_style),
    )
    if students_list.strip():
        formatted_students = "<br/>".join(
            _format_text(line.strip(), font_name, use_arabic_font)
            for line in students_list.splitlines()
            if line.strip()
        )
        add_meta_row(
            "أعضاء الفريق",
            Paragraph(formatted_students, meta_val_style),
        )
    add_meta_row(
        "تاريخ الإعداد",
        Paragraph(
            _format_text(datetime.now().strftime("%Y-%m-%d"), font_name, use_arabic_font),
            meta_val_style,
        ),
    )

    meta_table = Table(meta_rows, colWidths=[4.2 * cm, 12.8 * cm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), CARD_BG),
                ("BOX", (0, 0), (-1, -1), 1.0, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, ROW_ALT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 16))

    in_references_section = False
    table_buffer = []

    def flush_table():
        nonlocal table_buffer
        if not table_buffer:
            return
        formatted_rows = [
            [Paragraph(_format_text(cell.strip(), font_name, use_arabic_font), body_style) for cell in row]
            for row in table_buffer
        ]
        col_count = max(len(r) for r in formatted_rows)
        col_width = (17 * cm) / max(1, col_count)
        tbl = Table(formatted_rows, colWidths=[col_width] * col_count)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CARD_BG]),
                    ("BOX", (0, 0), (-1, -1), 1.0, BORDER_GRAY),
                    ("INNERGRID", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("LEFTPADDING", (0, 0), (-1, -1), 9),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ]
            )
        )
        story.append(Spacer(1, 4))
        story.append(tbl)
        story.append(Spacer(1, 12))
        table_buffer = []

    for raw_line in (report_markdown or "").splitlines():
        line = raw_line.strip()
        if line.startswith("|") and line.endswith("|"):
            cells = [c for c in line.strip("|").split("|")]
            if all(re.fullmatch(r"[:\-\s]+", c.strip() or "-") for c in cells):
                continue
            table_buffer.append(cells)
            continue

        flush_table()
        if not line:
            continue

        if line == "---":
            story.append(Spacer(1, 4))
            story.append(
                HRFlowable(
                    width="100%",
                    thickness=0.9,
                    color=BORDER_GRAY,
                    spaceBefore=4,
                    spaceAfter=10,
                )
            )
            continue

        clean_heading = _arabic_heading_map(re.sub(r"^#+\s*", "", line).strip())
        if clean_heading == "المراجع":
            in_references_section = True
            story.append(
                HRFlowable(
                    width="100%",
                    thickness=1.2,
                    color=NAVY,
                    spaceBefore=14,
                    spaceAfter=6,
                )
            )
            story.append(Paragraph(_format_text(clean_heading, font_name, use_arabic_font), h1_style))
            continue

        if line.startswith("### "):
            in_references_section = False
            h_text = _arabic_heading_map(line[4:])
            story.append(Paragraph(_format_text(h_text, font_name, use_arabic_font), h2_style))
        elif line.startswith("## "):
            in_references_section = False
            h_text = _arabic_heading_map(line[3:])
            story.append(Paragraph(_format_text(h_text, font_name, use_arabic_font), h2_style))
        elif line.startswith("# "):
            in_references_section = False
            h_text = _arabic_heading_map(line[2:])
            story.append(
                HRFlowable(
                    width="100%",
                    thickness=1.0,
                    color=ACCENT_BLUE,
                    spaceBefore=12,
                    spaceAfter=4,
                )
            )
            story.append(Paragraph(_format_text(h_text, font_name, use_arabic_font), h1_style))
        elif re.match(
            r"^(main project question|main research question|السؤال الرئيسي للمشروع|السؤال الرئيسي للبحث)\s*:?",
            line,
            re.IGNORECASE,
        ):
            q_label = re.sub(
                r"^(main project question|main research question)",
                "السؤال الرئيسي للبحث",
                line,
                flags=re.IGNORECASE,
            )
            q_box = Table(
                [[Paragraph(_format_text(q_label, font_name, use_arabic_font), question_box_style)]],
                colWidths=[17 * cm],
            )
            q_box.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), SOFT_BLUE_BG),
                        ("BOX", (0, 0), (-1, -1), 0.7, ICE_BORDER),
                        ("LINEBEFORE", (0, 0), (0, -1), 4, ROYAL_BLUE),
                        ("TOPPADDING", (0, 0), (-1, -1), 10),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                        ("LEFTPADDING", (0, 0), (-1, -1), 14),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                    ]
                )
            )
            story.append(Spacer(1, 4))
            story.append(q_box)
            story.append(Spacer(1, 10))
        elif in_references_section or re.match(r"^\d+\.\s+", line):
            story.append(Paragraph(_format_text(line, font_name, use_arabic_font), ref_style))
        elif line.startswith(("* ", "- ")):
            bullet_prefix = _shape_text("▪", use_arabic_font)
            story.append(
                Paragraph(
                    f"{bullet_prefix} {_format_text(line[2:], font_name, use_arabic_font)}",
                    body_style,
                )
            )
        else:
            story.append(Paragraph(_format_text(line, font_name, use_arabic_font), body_style))

    flush_table()

    footer_parts = [short_topic]
    if class_label.strip():
        footer_parts.append(class_label.strip())
    footer_left_raw = " | ".join(footer_parts)

    def _draw_footer(canvas, doc_obj):
        canvas.saveState()
        page_num = canvas.getPageNumber()
        left_text = _shape_text(footer_left_raw, use_arabic_font)
        right_text = _shape_text(f"صفحة {page_num}", use_arabic_font)

        canvas.setStrokeColor(BORDER_GRAY)
        canvas.setLineWidth(0.75)
        canvas.line(2 * cm, 1.55 * cm, A4[0] - 2 * cm, 1.55 * cm)

        canvas.setFont(font_name, 9.5)
        canvas.setFillColor(MUTED_GRAY)
        canvas.drawString(2 * cm, 1.05 * cm, left_text)
        canvas.drawRightString(A4[0] - 2 * cm, 1.05 * cm, right_text)
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return output_path