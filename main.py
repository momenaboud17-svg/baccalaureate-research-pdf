from src.core_engine import ResearchEngine
from src.pdf_reader import build_context_from_folder


def main():
    context = build_context_from_folder(folder_path="papers", max_chars=18000)

    if not context:
        print(
            "لم يتم العثور على ملفات PDF نصية داخل مجلد 'papers'. "
            "ضع ملف بحث بصيغة PDF داخل مجلد papers ثم أعد التشغيل."
        )
        return

    engine = ResearchEngine(model_name="gemini-3.5-flash-lite")
    prompt = (
        "بناءً على الملفات المرجعية المرفقة فقط، استخرج:\n"
        "1. الفكرة أو السؤال الرئيسي للمشروع إن وُجد، مع ذكر اسم الملف ورقم الصفحة.\n"
        "2. توزيع الأسئلة أو المحاور الفرعية ومخرجات التعلّم المرتبطة بها مع ذكر المصدر ورقم الصفحة.\n"
        "3. نقاط التحقق أو الملاحظات التي يجب أن يراعيها الفريق في أدلته ومصادره.\n"
        "إذا كانت معلومة غير موجودة في الملفات المرفقة، اكتب صراحةً أنها غير متوفرة في الملفات المرفقة."
    )

    result = engine.ask_research_assistant(prompt=prompt, context=context)
    print(result)


if __name__ == "__main__":
    main()