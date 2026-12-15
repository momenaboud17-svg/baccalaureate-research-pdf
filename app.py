import os
from flask import Flask, render_template, request, send_file
from src.core_engine import ResearchEngine
from src.pdf_reader import build_context_from_folder
from src.pdf_exporter import generate_project_pdf

app = Flask(__name__)


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/generate", methods=["POST"])
def generate():
    subject = request.form.get("subject", "General Subject").strip()
    research_topic = request.form.get("research_topic", "").strip()
    class_label = request.form.get("class_label", "").strip()
    group_name = request.form.get("group_name", "Research Team").strip()
    output_lang = request.form.get("output_lang", "Arabic").strip()
    students = request.form.get("students", "").strip()
    main_question = request.form.get("main_question", "").strip()
    sub_questions = request.form.get("sub_questions", "").strip()
    unit = request.form.get("unit", "").strip()

    effective_topic = (
        research_topic
        or (main_question[:70].strip() if main_question else subject)
    )

    reference_context = build_context_from_folder(folder_path="papers", max_chars=16000)

    research_input = (
        f"Research Topic: {effective_topic}\n"
        f"Subject: {subject}\n"
        f"Class: {class_label}\n"
        f"Unit: {unit}\n"
        f"Group Name: {group_name}\n"
        f"Output Language: {output_lang}\n"
        f"Students:\n{students}\n"
        f"Main Research Question: {main_question}\n"
        f"Sub-Questions / Sections:\n{sub_questions}"
    )

    combined_context = (
        "=== Research Inputs ===\n"
        f"{research_input}\n\n"
        "=== Reference Materials ===\n"
        f"{reference_context}"
    )

    is_arabic = "ar" in output_lang.lower() or "عرب" in output_lang.lower()

    if is_arabic:
        prompt = (
            "اكتب ورقة بحثية أكاديمية شاملة، طويلة، ومفصلة باستفاضة كبيرة باللغة العربية الفصحى بأسلوب الطالب وفريقه، وكأنها كُتبت بالكامل من خلال جهدهم دون أي ذكر للذكاء الاصطناعي أو أي مقدمات إرشادية.\n"
            "اجعل البحث غنياً بالتفاصيل والشرح والتحليل والربط التاريخي أو العلمي أو العملي والأمثلة والشواهد والمقارنات، واكتب فقرات كاملة متماسكة وموسعة في كل قسم حتى يخرج بحثاً متكاملاً وممتداً (قريباً من 10–14 صفحة عند التنسيق) دون إيجاز أو تلخيص مخل.\n"
            "افصل بوضوح بين موضوع البحث والفصول/المحاور وبين السؤال الرئيسي للبحث والأسئلة الفرعية، وناقش كل سؤال فرعي وكل محور في فقرات متعددة ومعمقة، وأدرج جدولاً منظماً بصيغة Markdown يلخص المحاور أو المقارنات أو النتائج الأساسية.\n"
            "استخدم هذه العناوين الرئيسية بالترتيب (مع عناوين فرعية واضحة داخل المحاور عند الحاجة):\n"
            "# المقدمة والسؤال الرئيسي للبحث\n"
            "# المحاور التحليلية والأسئلة الفرعية\n"
            "# المقارنة والتحليل التكاملي\n"
            "# الخاتمة والتوصيات\n"
            "# المراجع\n"
            "في قسم المراجع ضع قائمة مصادر واقعية ومناسبة لموضوع البحث (كتب، مقالات، مصادر تاريخية أو علمية موثوقة) بصيغة منظمة."
        )
    else:
        prompt = (
            f"Write a comprehensive, long, and deeply detailed academic research paper in ({output_lang}) in the student team's voice, with no AI mentions or instructional prefaces. "
            "Expand every section across rich, well-developed analytical paragraphs with thorough explanations, historical or conceptual context, concrete examples, cause-and-effect analysis, comparisons, and clear reasoning so the paper has substantial length and depth (roughly 10–14 pages when formatted) without brief summaries or thin outlines. "
            "Clearly separate the research topic and chapters/sections from the main research question and sub-questions, address every sub-question and core dimension in detail, and include a structured Markdown table summarizing key comparisons or findings. "
            "Use only these exact top-level sections in order (with clear sub-headings inside analytical sections as needed):\n"
            "# Introduction & Main Research Question\n"
            "# Analytical Sections (Sub-Questions & Core Dimensions)\n"
            "# Comparative & Integrative Synthesis\n"
            "# Conclusion & Practical Recommendations\n"
            "# References\n"
            "In the References section, provide a structured list of realistic, topic-appropriate sources (books, articles, historical or scientific references)."
        )

    engine = ResearchEngine(model_name="gemini-3.5-flash-lite")
    report_markdown = engine.ask_research_assistant(
        prompt=prompt,
        context=combined_context,
        temperature=0.4,
    )

    # تمرير صريح وموثوق لبيانات الغلاف (مفاتيح متوافقة مع pdf_exporter)
    pdf_path = generate_project_pdf(
        report_markdown=report_markdown,
        title=effective_topic,
        subject=subject,
        group_name=group_name,
        students=students,
        research_topic=effective_topic,
        grade=class_label,
        class_label=class_label,
        unit=unit or "الوحدة الدراسية المقررة",
    )

    return send_file(
        pdf_path,
        as_attachment=True,
        download_name=os.path.basename(pdf_path),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
