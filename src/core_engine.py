import os
import time
from typing import Iterable, List, Optional
import requests
from dotenv import load_dotenv

BACCALAUREATE_SYSTEM_INSTRUCTION = """
أنت طالب في البكالوريا تكتب ورقتك البحثية الأكاديمية بنفسك وبأسلوبك البحثي المباشر، وكأن العمل البحثي صيغ بالكامل من خلال جهدك وجهد فريقك دون أي إشارة إلى وجود ذكاء اصطناعي أو أداة مساعدة أو تعليمات إرشادية.
التزم بدقة بالضوابط التالية:
1. اكتب البحث مباشرة بصوت الطالب وبنبرة أكاديمية رصينة ومتماسكة، ولا تضع أي مقدمات أو تنبيهات أو عبارات مثل "Guide for the Student" أو أي تلميحات تدل على أن النص مولّد آلياً.
2. افصل بوضوح بين موضوع البحث والوحدة الدراسية والفصول/المحاور من جهة، وبين السؤال الرئيسي للمشروع والأسئلة الفرعية من جهة أخرى، واجعل كل فصل أو محور يبدأ بعنوان مستقل وواضح.
3. اشرح وحلّل وقارن واربط بالأمثلة والشواهد العملية عبر محاور مترابطة ومفصلة مع الحفاظ على التسلسل المنطقي، واكتب فقرات كاملة موسّعة في كل محور دون إيجاز مخل.
4. وظّف ما يرد في ملفات المشروع والمواد المرجعية المتاحة بسلاسة طبيعية داخل التحليل دون الإشارة إلى أنك تنقل من سياق أو ملفات إرشادية.
5. اجعل البحث طويلاً وشاملاً وممتداً (بحجم بحث مدرسي أكاديمي كامل)، مع مقدمة معمّقة، ومحاور تحليلية متعددة، وخاتمة، ثم قسم واضح بعنوان «المراجع» أو «References» في النهاية يتضمن مصادر واقعية مناسبة لموضوع البحث.
"""

# نماذج متاحة حالياً (ديسمبر 2026) — تم إزالة gemini-2.5-* لأنها غير متاحة للمستخدمين الجدد
DEFAULT_MODEL_CHAIN: List[str] = [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
]


def _get_api_key() -> str:
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    env_candidates = [
        os.path.join(project_root, ".env"),
        os.path.join(os.getcwd(), ".env"),
    ]

    for env_file in env_candidates:
        if os.path.isfile(env_file):
            load_dotenv(dotenv_path=env_file, override=True)
            env_val = os.environ.get("GEMINI_API_KEY", "").strip()
            if env_val:
                return env_val

            with open(env_file, "r", encoding="utf-8-sig", errors="ignore") as f:
                for raw_line in f:
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    if key.strip().lstrip("\ufeff") == "GEMINI_API_KEY":
                        return value.strip().strip('"').strip("'").strip()

    return os.environ.get("GEMINI_API_KEY", "").strip()


def _is_transient_error(error_text: str) -> bool:
    lowered = error_text.lower()
    transient_markers = (
        "503",
        "429",
        "500",
        "502",
        "504",
        "unavailable",
        "overloaded",
        "high demand",
        "resource_exhausted",
        "timed out",
        "timeout",
        "connection",
        "temporarily",
    )
    return any(marker in lowered for marker in transient_markers)


def _is_not_found_error(error_text: str) -> bool:
    lowered = error_text.lower()
    return "404" in lowered or "not_found" in lowered or "no longer available" in lowered


def generate_with_resilience(
    call_model_fn,
    models: Iterable[str],
    max_retries_per_model: int = 3,
    base_delay: float = 2.0,
) -> str:
    last_error: Optional[Exception] = None

    for model_name in models:
        for attempt in range(max_retries_per_model):
            try:
                return call_model_fn(model_name=model_name)
            except Exception as exc:
                last_error = exc
                err_text = str(exc)

                # نموذج غير موجود — انتقل فوراً للتالي بدون إعادة محاولة
                if _is_not_found_error(err_text):
                    break

                # خطأ مؤقت — أعد المحاولة مع تأخير
                if _is_transient_error(err_text) and attempt < max_retries_per_model - 1:
                    sleep_for = base_delay * (2 ** attempt)
                    time.sleep(sleep_for)
                    continue

                # غير قابل للاستعادة على هذا النموذج — انتقل للتالي
                break

    raise RuntimeError(
        f"تعذر إتمام التوليد بعد عدة محاولات عبر النماذج المتاحة. آخر خطأ: {last_error}"
    )


class ResearchEngine:
    def __init__(
        self,
        model_name: str = "gemini-3.5-flash-lite",
        fallback_models: Optional[List[str]] = None,
    ):
        self.api_key = _get_api_key()
        if not self.api_key:
            raise ValueError("لم يتم العثور على GEMINI_API_KEY داخل ملف .env")

        self.model_name = model_name
        ordered_models: List[str] = []
        for m in [model_name] + (fallback_models or DEFAULT_MODEL_CHAIN):
            if m and m not in ordered_models:
                ordered_models.append(m)
        self.models = ordered_models

    def _build_endpoint(self, model_name: str) -> str:
        return (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_name}:generateContent"
        )

    def _call_single_model(
        self,
        model_name: str,
        full_prompt: str,
        temperature: float,
        timeout: int = 120,
    ) -> str:
        payload = {
            "systemInstruction": {
                "parts": [{"text": BACCALAUREATE_SYSTEM_INSTRUCTION.strip()}]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": full_prompt}],
                }
            ],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": 24576,
            },
        }

        response = requests.post(
            self._build_endpoint(model_name),
            params={"key": self.api_key},
            json=payload,
            timeout=timeout,
        )

        if response.status_code != 200:
            raise RuntimeError(
                f"[{model_name}] خطأ من API ({response.status_code}): {response.text}"
            )

        data = response.json()
        candidates = data.get("candidates", [])
        if not candidates:
            # أحياناً يرجع API بدون candidates عند الضغط العالي
            raise RuntimeError(
                f"[{model_name}] لم يُرجع النموذج محتوى (candidates فارغة). قد يكون الضغط عالياً."
            )

        parts = candidates[0].get("content", {}).get("parts", [])
        texts = [p.get("text", "") for p in parts if "text" in p]
        result = "".join(texts).strip()
        if not result:
            raise RuntimeError(f"[{model_name}] المحتوى المُرجع فارغ.")
        return result

    def ask_research_assistant(
        self,
        prompt: str,
        context: str = None,
        temperature: float = 0.25,
    ) -> str:
        full_prompt = prompt
        if context:
            full_prompt = (
                "المواد المرجعية المتاحة:\n"
                f'"""\n{context}\n"""\n\n'
                f"المطلوب:\n{prompt}"
            )

        return generate_with_resilience(
            call_model_fn=lambda model_name: self._call_single_model(
                model_name=model_name,
                full_prompt=full_prompt,
                temperature=temperature,
            ),
            models=self.models,
            max_retries_per_model=3,
            base_delay=2.0,
        )
