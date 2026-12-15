import os
from pypdf import PdfReader


def extract_pdf_text(pdf_path: str, max_chars: int = 12000) -> str:
    reader = PdfReader(pdf_path)
    chunks = []
    current_len = 0
    file_name = os.path.basename(pdf_path)

    for page_index, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        cleaned = " ".join(raw_text.split()).strip()
        if not cleaned:
            continue

        page_block = f"[{file_name} | Page {page_index}]\n{cleaned}\n"
        if current_len + len(page_block) > max_chars:
            remaining = max_chars - current_len
            if remaining > 60:
                chunks.append(page_block[:remaining] + "...")
            break

        chunks.append(page_block)
        current_len += len(page_block)

    return "\n".join(chunks).strip()


def build_context_from_folder(folder_path: str = "papers", max_chars: int = 18000) -> str:
    if not os.path.isdir(folder_path):
        return ""

    pdf_files = sorted(
        f for f in os.listdir(folder_path) if f.lower().endswith(".pdf")
    )
    if not pdf_files:
        return ""

    per_file_budget = max(1500, max_chars // len(pdf_files))
    sections = []
    total_chars = 0

    for filename in pdf_files:
        full_path = os.path.join(folder_path, filename)
        try:
            text = extract_pdf_text(full_path, max_chars=per_file_budget)
        except Exception as exc:
            text = f"[{filename}] تعذر قراءة الملف: {exc}"

        if not text:
            continue

        if total_chars + len(text) > max_chars:
            remaining = max_chars - total_chars
            if remaining > 80:
                sections.append(text[:remaining] + "...")
            break

        sections.append(text)
        total_chars += len(text)

    return "\n\n---\n\n".join(sections).strip()