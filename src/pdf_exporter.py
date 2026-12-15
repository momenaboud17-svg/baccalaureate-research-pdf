import os
import re
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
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


def _extract_metadata_from_markdown(md: str) -> dict:
    """يستخرج العنوان، المادة، الفصل، الوحدة، الفريق، وأسماء الطلاب تلقائياً من متن البحث إذا لم تُمرَّر كحقول."""
    extracted = {}
    if not md:
        return extracted

    # استخراج الموضوع الأساسي
    m_topic = re.search(r'الموضوع الأساسي\s*:\s*["«“]?([^"»”\n]+)["»”]?', md)
    if not m_topic:
        m_topic = re.search(r'موضوع البحث\s*:\s*["«“]?([^"»”\n]+)["»”]?', md)
    if m_topic:
        extracted["title"] = m_topic.group(1).strip()

    # استخراج المادة
    m_subj = re.search(r'مادة\s+([^\s،\.\n]+(?:\s+[^\s،\.\n]+)?)', md)
    if m_subj:
        extracted["subject"] = m_subj.group(1).strip()

    # استخراج الفصل
    m_cls = re.search(r'\(الفصل\s*([^)]+)\)', md)
    if not m_cls:
        m_cls = re.search(r'الفصل\s*[:\-]?\s*([0-9A-Za-z/\\]+)', md)
    if m_cls:
        extracted["grade"] = m_cls.group(1).strip().replace("\\", "/")

    # استخراج الوحدة الدراسية
    m_unit = re.search(r'الوحدة(?:\s+الدراسية)?\s*[:\-]?\s*["«“]?([^"»”\n،\.]+)["»”]?', md)
    if m_unit:
        extracted["unit"] = m_unit.group(1).strip()

    # استخراج اسم الفريق
    m_team = re.search(r'فريق(?:\s+العمل)?\s*\(([^)]+)\)', md)
    if m_team:
        extracted["team_name"] = m_team.group(1).strip()

    # استخراج أسماء الطلاب
    m_students = re.search(r'المكون من الطلاب\s*:\s*([^\n\.]+)', md)
    if not m_students:
        m_students = re.search(r'الطلاب\s*:\s*([^\n\.]+)', md)
    if m_students:
        raw_names = m_students.group(1)
        names = [n.strip() for n in re.split(r'[،,]', raw_names) if n.strip()]
        if names:
            extracted["students"] = "\n".join(names)

    return extracted


def _parse_sections(md: str):
    """يقسّم البحث إلى: مقدمة، سؤال رئيسي، أسئلة فرعية، ومحاور/فصول."""
    lines = [l.strip() for l in str(md).splitlines()]
    toc_items = []
    main_question = ""
    guiding_questions = []
    body_blocks = []

    in_guiding = False
    for line in lines:
        if not line or line in ("---", "***", "___"):
            continue

        clean = re.sub(r"^#{1,6}\s*", "", line).replace("**", "").strip()

        # اكتشاف العناوين الرئيسية للفهرس
        if line.startswith("#") or re.match(
            r"^(المقدمة|الخاتمة|المراجع|References|أولاً|ثانياً|ثالثاً|رابعاً|خامساً|سادساً|\d+[\-\.])\s+",
            clean,
            re.IGNORECASE,
        ):
            if len(clean) <= 95 and "؟" not in clean:
                toc_items.append(clean)
            body_blocks.append(("heading", clean))
            in_guiding = "الأسئلة الفرعية" in clean or "التساؤلات الفرعية" in clean
            continue

        # اكتشاف السؤال الرئيسي
        if ("السؤال الرئيسي" in clean or "المحور الناظم" in clean) and "؟" in clean:
            q_match = re.search(r'["«“]?([^"»”:]+؟)["»”]?', clean)
            if q_match:
                main_question = q_match.group(1).strip()

        # اكتشاف الأسئلة الفرعية المرقمة
        if re.match(r"^\d+[\.\-\)]\s+.+؟$", clean):
            guiding_questions.append(clean)
            body_blocks.append(("question", clean))
            continue

        if in_guiding and clean.endswith("؟"):
            guiding_questions.append(clean)

        body_blocks.append(("body", clean))

    return toc_items, main_question, guiding_questions, body_blocks


def generate_project_pdf(data=None, output_dir="/tmp/outputs", **kwargs) -> str:
    merged = {}
    if isinstance(data, dict):
        merged.update(data)
    merged.update(kwargs)

    content = _pick_first(
        merged,
        ["report_markdown", "content", "research_text", "text", "markdown", "report"],
        default="",
    )
    auto_meta = _extract_metadata_from_markdown(content)
    for k, v in auto_meta.items():
        if not merged.get(k):
            merged[k] = v

    resolved_output_dir = merged.get("output_dir") or output_dir or "/tmp/outputs"
    os.makedirs(resolved_output_dir, exist_ok=True)
    font = _ensure_font()

    title = _pick_first(
        merged,
        ["title", "research_topic", "project_title", "research_title", "topic", "subject_title"],
        default="ورقة بحثية أكاديمية",
    )
    subject = _pick_first(
        merged,
        ["subject", "subject_name", "course", "course_name", "material", "discipline"],
        default="التاريخ",
    )
    grade = _pick_first(
        merged,
        ["grade", "class_label", "class_name", "classroom", "level"],
        default="الصف الثاني الثانوي",
    )
    unit = _pick_first(
        merged,
        ["unit", "curriculum_unit", "module"],
        default="الوحدة الدراسية المقررة",
    )
    team_name = _pick_first(
        merged,
        ["team_name", "team", "group_name", "group"],
        default="-",
    )
    students = _pick_first(
        merged,
        ["students", "students_list", "student_names", "members", "team_members", "authors"],
        default="-",
    )

    safe_name = re.sub(r"[^\w\-]+", "_", str(title)).strip("_") or "research_project"
    pdf_path = os.path.join(resolved_output_dir, f"Research_{safe_name}.pdf")

    # ألوان التصميم الأكاديمي المستوحاة من النموذج المرجعي
    PRIMARY_NAVY = colors.HexColor("#102A43")
    ACCENT_BLUE = colors.HexColor("#243B53")
    LIGHT_BG = colors.HexColor("#F0F4F8")
    CARD_BG = colors.HexColor("#F8FAFC")
    BORDER_COLOR = colors.HexColor("#BCCCDC")
    TEXT_DARK = colors.HexColor("#102A43")
    TEXT_MUTED = colors.HexColor("#486581")

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=52,
        bottomMargin=46,
    )

    styles = getSampleStyleSheet()

    # أنماط صفحة الغلاف
    banner_style = ParagraphStyle(
        "BannerStyle",
        parent=styles["Normal"],
        fontName=font,
        fontSize=13,
        leading=20,
        alignment=1,
        textColor=colors.white,
    )
    cover_title_style = ParagraphStyle(
        "CoverTitle",
        parent=styles["Heading1"],
        fontName=font,
        fontSize=24,
        leading=36,
        alignment=1,
        textColor=PRIMARY_NAVY,
        spaceBefore=14,
        spaceAfter=6,
    )
    cover_subtitle_style = ParagraphStyle(
        "CoverSubtitle",
        parent=styles["Normal"],
        fontName=font,
        fontSize=14,
        leading=22,
        alignment=1,
        textColor=TEXT_MUTED,
        spaceAfter=18,
    )
    cover_footer_style = ParagraphStyle(
        "CoverFooter",
        parent=styles["Normal"],
        fontName=font,
        fontSize=12,
        leading=18,
        alignment=1,
        textColor=TEXT_MUTED,
    )

    # أنماط الجداول والبطاقات
    tbl_label_style = ParagraphStyle(
        "TblLabel",
        parent=styles["Normal"],
        fontName=font,
        fontSize=13,
        leading=20,
        alignment=2,
        textColor=PRIMARY_NAVY,
    )
    tbl_val_style = ParagraphStyle(
        "TblVal",
        parent=styles["Normal"],
        fontName=font,
        fontSize=13,
        leading=20,
        alignment=2,
        textColor=TEXT_DARK,
    )

    # أنماط المحتوى الداخلي
    box_title_style = ParagraphStyle(
        "BoxTitle",
        parent=styles["Heading2"],
        fontName=font,
        fontSize=15,
        leading=24,
        alignment=2,
        textColor=PRIMARY_NAVY,
        spaceAfter=6,
    )
    toc_item_style = ParagraphStyle(
        "TocItem",
        parent=styles["Normal"],
        fontName=font,
        fontSize=13,
        leading=22,
        alignment=2,
        textColor=ACCENT_BLUE,
    )
    section_heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName=font,
        fontSize=16.5,
        leading=26,
        alignment=2,
        textColor=PRIMARY_NAVY,
        spaceBefore=14,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyArabic",
        parent=styles["Normal"],
        fontName=font,
        fontSize=13.5,
        leading=24,
        alignment=2,
        textColor=colors.HexColor("#1F2933"),
        spaceAfter=6,
    )
    question_bullet_style = ParagraphStyle(
        "QuestionBullet",
        parent=styles["Normal"],
        fontName=font,
        fontSize=13.5,
        leading=23,
        alignment=2,
        textColor=ACCENT_BLUE,
        spaceAfter=5,
    )

    story = []

    # ================== الصفحة 1: صفحة الغلاف ==================
    banner_tbl = Table(
        [[Paragraph(_ar(f"مشروع مادة {subject} — نظام البكالوريا"), banner_style)]],
        colWidths=[523],
    )
    banner_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PRIMARY_NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    story.append(banner_tbl)
    story.append(Spacer(1, 24))

    story.append(Paragraph(_ar(title), cover_title_style))
    story.append(
        Paragraph(
            _ar(f"دراسة بحثية تحليلية ضمن مقرر {subject} — {grade}"),
            cover_subtitle_style,
        )
    )
    story.append(Spacer(1, 14))

    # جدول بيانات الغلاف (مطابق لتنظيم النموذج المرجعي)
    # تقسيم أسماء الطلاب: يدعم السطور الجديدة والفواصل العربية/الإنجليزية
    student_list = []
    for part in re.split(r"[\n\r]+", str(students)):
        part = part.strip()
        if not part:
            continue
        if "،" in part or "," in part:
            student_list.extend([s.strip() for s in re.split(r"[،,]", part) if s.strip()])
        else:
            student_list.append(part)

    # تقسيم أسماء الطلاب إلى عمودين داخل صف أعضاء الفريق
    mid = (len(student_list) + 1) // 2
    col_right_names = "<br/>".join(_ar(n) for n in student_list[:mid]) if student_list else _ar("-")
    col_left_names = "<br/>".join(_ar(n) for n in student_list[mid:]) if len(student_list) > 1 else ""

    members_inner = Table(
        [[Paragraph(col_left_names, tbl_val_style), Paragraph(col_right_names, tbl_val_style)]],
        colWidths=[175, 175],
    )
    members_inner.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    cover_rows = [
        [Paragraph(_ar(team_name), tbl_val_style), Paragraph(_ar("اسم الفريق (Group)"), tbl_label_style)],
        [Paragraph(_ar(grade), tbl_val_style), Paragraph(_ar("الفصل (Class)"), tbl_label_style)],
        [Paragraph(_ar(unit), tbl_val_style), Paragraph(_ar("الوحدة الدراسية (Unit)"), tbl_label_style)],
        [Paragraph(_ar(subject), tbl_val_style), Paragraph(_ar("المادة الدراسية (Subject)"), tbl_label_style)],
        [members_inner, Paragraph(_ar("أعضاء الفريق (Members)"), tbl_label_style)],
    ]

    cover_table = Table(cover_rows, colWidths=[358, 165])
    cover_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.8, BORDER_COLOR),
                ("BACKGROUND", (1, 0), (1, -1), LIGHT_BG),
                ("BACKGROUND", (0, 0), (0, -1), colors.white),
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(cover_table)
    story.append(Spacer(1, 36))
    story.append(
        Paragraph(
            _ar("مُعدّ لمشروع الصف الثاني الثانوي — البكالوريا المصرية"),
            cover_footer_style,
        )
    )
    story.append(PageBreak())

    # ================== الصفحة 2: الفهرس + السؤال الرئيسي + الأسئلة الفرعية ==================
    toc_items, main_question, guiding_questions, body_blocks = _parse_sections(content)

    if toc_items:
        toc_content = [Paragraph(_ar("فهرس المحتويات (Table of Contents)"), box_title_style)]
        for idx, item in enumerate(toc_items, 1):
            toc_content.append(Paragraph(_ar(f"• {item}"), toc_item_style))
        toc_box = Table([[toc_content]], colWidths=[523])
        toc_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), CARD_BG),
                    ("BOX", (0, 0), (-1, -1), 0.8, BORDER_COLOR),
                    ("TOPPADDING", (0, 0), (-1, -1), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                    ("LEFTPADDING", (0, 0), (-1, -1), 14),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ]
            )
        )
        story.append(toc_box)
        story.append(Spacer(1, 14))

    if main_question:
        mq_content = [
            Paragraph(_ar("السؤال الرئيسي للبحث (Main Project Question)"), box_title_style),
            Paragraph(_ar(main_question), body_style),
        ]
        mq_box = Table([[mq_content]], colWidths=[523])
        mq_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                    ("BOX", (0, 0), (-1, -1), 1.0, ACCENT_BLUE),
                    ("TOPPADDING", (0, 0), (-1, -1), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                    ("LEFTPADDING", (0, 0), (-1, -1), 14),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ]
            )
        )
        story.append(mq_box)
        story.append(Spacer(1, 14))

    if guiding_questions:
        gq_content = [Paragraph(_ar("الأسئلة الفرعية الموجهة (Guiding Questions)"), box_title_style)]
        for q in guiding_questions:
            gq_content.append(Paragraph(_ar(q), question_bullet_style))
        gq_box = Table([[gq_content]], colWidths=[523])
        gq_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), CARD_BG),
                    ("BOX", (0, 0), (-1, -1), 0.8, BORDER_COLOR),
                    ("TOPPADDING", (0, 0), (-1, -1), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                    ("LEFTPADDING", (0, 0), (-1, -1), 14),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ]
            )
        )
        story.append(gq_box)
        story.append(PageBreak())

    # ================== الصفحات الداخلية: متن البحث ==================
    for kind, text_val in body_blocks:
        if kind == "heading":
            story.append(Paragraph(_ar(text_val), section_heading_style))
        elif kind == "question":
            story.append(Paragraph(_ar(text_val), question_bullet_style))
        else:
            story.append(Paragraph(_ar(text_val), body_style))

    def _draw_header_footer(canvas, doc_obj):
        page_num = canvas.getPageNumber()
        if page_num == 1:
            return
        canvas.saveState()
        canvas.setFont(font, 10)
        canvas.setFillColor(TEXT_MUTED)

        # ترويسة الصفحة (Header)
        header_text = _ar(f"{title}  |  {grade}")
        canvas.drawRightString(A4[0] - 36, A4[1] - 30, header_text)
        canvas.setStrokeColor(BORDER_COLOR)
        canvas.setLineWidth(0.5)
        canvas.line(36, A4[1] - 36, A4[0] - 36, A4[1] - 36)

        # تذييل الصفحة (Footer)
        footer_text = _ar(f"صفحة {page_num}")
        canvas.drawString(36, 26, footer_text)
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_header_footer, onLaterPages=_draw_header_footer)
    return pdf_path
