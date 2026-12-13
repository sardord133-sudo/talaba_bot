"""Gemini (Google AI) bilan ishlash va har bir vosita uchun so'rovlar (promptlar)."""
import json
import os
import re

import aiohttp

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

SYSTEM = (
    "Sen o'zbek talabalariga yordam beradigan aqlli yordamchisan. "
    "Doimo sof, savodli o'zbek tilida (lotin yozuvida) javob ber, agar boshqa til so'ralmagan bo'lsa. "
    "Javoblaring aniq, tushunarli va ilmiy uslubda bo'lsin. "
    "Agar biror faktga ishonching komil bo'lmasa, buni ochiq ayt va to'qib chiqarma."
)

LANGS = {"uz": "o'zbek tilida (lotin yozuvida)", "ru": "rus tilida", "en": "ingliz tilida"}


class ToolError(Exception):
    """Foydalanuvchiga ko'rsatiladigan xato."""


def _clip(value, limit: int) -> str:
    return str(value or "").strip()[:limit]


def _int(value, lo: int, hi: int, default: int) -> int:
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return default


async def ask_gemini(prompt: str, json_mode: bool = False, max_tokens: int = 16000) -> str:
    if not GEMINI_API_KEY:
        raise ToolError("Server sozlanmagan: GEMINI_API_KEY kiritilmagan.")
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": max_tokens},
    }
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    headers = {"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"}
    timeout = aiohttp.ClientTimeout(total=180)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(GEMINI_URL.format(model=GEMINI_MODEL), json=body, headers=headers) as resp:
            data = await resp.json(content_type=None)
            if resp.status == 429:
                raise ToolError("AI hozir band (limit tugadi). Birozdan keyin qayta urinib ko'ring.")
            if resp.status != 200:
                raise RuntimeError(f"Gemini xatosi {resp.status}: {data}")
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError):
        raise ToolError("AI javob bermadi. Mavzuni boshqacharoq yozib ko'ring.")
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    if not text.strip():
        raise ToolError("AI bo'sh javob qaytardi. Qayta urinib ko'ring.")
    return text.strip()


def _parse_json(text: str):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise ToolError("AI javobini o'qib bo'lmadi. Qayta urinib ko'ring.")


# ---------------------------------------------------------------- vositalar

async def tool_mustaqil(p: dict) -> dict:
    mavzu = _clip(p.get("mavzu"), 300)
    if not mavzu:
        raise ToolError("Mavzuni kiriting.")
    fan = _clip(p.get("fan"), 120)
    sahifa = _int(p.get("sahifa"), 3, 12, 6)
    til = LANGS.get(p.get("til"), LANGS["uz"])
    soz = sahifa * 280
    prompt = f"""Quyidagi mavzuda talaba uchun mustaqil ish yoz.
Mavzu: {mavzu}
{"Fan: " + fan if fan else ""}
Hajmi: taxminan {soz} so'z ({sahifa} sahifa).
Til: {til}.

Tuzilishi (Markdown formatida):
# Reja
(raqamlangan reja bandlari)
# Kirish
# 1. ... (asosiy bo'limlar, 2-4 ta, sarlavhalari mavzuga mos)
# Xulosa
# Foydalanilgan adabiyotlar
(5-7 ta umumiy tanilgan darslik yoki manba; aniq bo'lmagan sahifa raqamlari yoki havolalarni to'qima)

Faqat matnning o'zini yoz, qo'shimcha izoh yoki muqova sahifasini yozma. Matn mazmunli, ilmiy uslubda va takrorlanishsiz bo'lsin."""
    text = await ask_gemini(prompt)
    return {"type": "text", "text": text, "mavzu": mavzu}


async def tool_slayd(p: dict) -> dict:
    mavzu = _clip(p.get("mavzu"), 300)
    if not mavzu:
        raise ToolError("Mavzuni kiriting.")
    soni = _int(p.get("soni"), 5, 20, 10)
    til = LANGS.get(p.get("til"), LANGS["uz"])
    prompt = f"""Talaba uchun "{mavzu}" mavzusida taqdimot (slayd) rejasini tuz. {til} yoz.
Jami {soni} ta mazmunli slayd bo'lsin (muqova va "rahmat" slaydini hisoblamaganda).
Har bir slaydda 3-5 ta qisqa, aniq band bo'lsin (har biri 15 so'zdan oshmasin).
Oxirgi mazmunli slayd "Xulosa" bo'lsin.
Faqat quyidagi JSON ko'rinishida javob ber:
{{"title": "taqdimot sarlavhasi", "subtitle": "qisqa izoh", "slides": [{{"title": "...", "bullets": ["...", "..."]}}]}}"""
    data = _parse_json(await ask_gemini(prompt, json_mode=True))
    slides = []
    for s in (data.get("slides") or [])[:25]:
        bullets = [_clip(b, 200) for b in (s.get("bullets") or []) if str(b).strip()][:6]
        if s.get("title"):
            slides.append({"title": _clip(s["title"], 120), "bullets": bullets})
    if not slides:
        raise ToolError("Slaydlarni tuzib bo'lmadi. Qayta urinib ko'ring.")
    return {
        "type": "slides",
        "title": _clip(data.get("title") or mavzu, 150),
        "subtitle": _clip(data.get("subtitle"), 200),
        "slides": slides,
    }


async def tool_malumot(p: dict) -> dict:
    savol = _clip(p.get("savol"), 1500)
    if not savol:
        raise ToolError("Savolingizni yozing.")
    prompt = f"""Talabaning savoli: {savol}

Batafsil, tushunarli javob ber. Kerak bo'lsa sarlavhalar (##) va ro'yxatlardan foydalan (Markdown).
Asosiy tushunchalarni misollar bilan tushuntir. Oxirida "## Qo'shimcha o'qish uchun" bo'limida
mavzuni chuqurroq o'rganish uchun qaysi manbalar yoki kalit so'zlar bilan qidirish kerakligini yoz."""
    return {"type": "text", "text": await ask_gemini(prompt)}


async def tool_konspekt(p: dict) -> dict:
    matn = _clip(p.get("matn"), 20000)
    if len(matn) < 100:
        raise ToolError("Konspekt qilish uchun kamida bir necha gapdan iborat matn kiriting.")
    uslub = {"qisqa": "juda qisqa (asosiy 5-7 band)", "batafsil": "batafsil, bo'limlarga ajratilgan"}.get(
        p.get("uslub"), "o'rtacha hajmda")
    prompt = f"""Quyidagi matndan {uslub} konspekt tuz. Markdown formatida: sarlavhalar va qisqa bandlar.
Muhim atamalar va ta'riflarni **qalin** qilib belgilab qo'y. Oxirida "## Asosiy xulosa" bo'lsin.

MATN:
{matn}"""
    return {"type": "text", "text": await ask_gemini(prompt)}


async def tool_test(p: dict) -> dict:
    mavzu = _clip(p.get("mavzu"), 300)
    if not mavzu:
        raise ToolError("Mavzuni kiriting.")
    soni = _int(p.get("soni"), 5, 20, 10)
    daraja = {"oson": "oson", "qiyin": "qiyin"}.get(p.get("daraja"), "o'rta")
    prompt = f""""{mavzu}" mavzusida {soni} ta {daraja} darajadagi test savoli tuz (o'zbek tilida).
Har bir savolda 4 ta variant, faqat bittasi to'g'ri bo'lsin. To'g'ri javob o'rnini aralashtir.
Faqat quyidagi JSON ko'rinishida javob ber:
{{"questions": [{{"q": "savol", "options": ["A", "B", "C", "D"], "answer": 0, "izoh": "nega bu javob to'g'ri"}}]}}
"answer" — to'g'ri variant tartib raqami (0 dan 3 gacha)."""
    data = _parse_json(await ask_gemini(prompt, json_mode=True))
    qs = []
    for q in (data.get("questions") or [])[:20]:
        opts = [_clip(o, 200) for o in (q.get("options") or [])][:4]
        ans = q.get("answer")
        if q.get("q") and len(opts) == 4 and isinstance(ans, int) and 0 <= ans < 4:
            qs.append({"q": _clip(q["q"], 400), "options": opts, "answer": ans, "izoh": _clip(q.get("izoh"), 400)})
    if not qs:
        raise ToolError("Test tuzib bo'lmadi. Qayta urinib ko'ring.")
    return {"type": "quiz", "questions": qs}


async def tool_tarjima(p: dict) -> dict:
    matn = _clip(p.get("matn"), 8000)
    if not matn:
        raise ToolError("Tarjima qilinadigan matnni kiriting.")
    names = {"uz": "o'zbek (lotin)", "ru": "rus", "en": "ingliz"}
    target = names.get(p.get("til"), "o'zbek (lotin)")
    prompt = f"""Quyidagi matnni {target} tiliga tabiiy, savodli va ma'nosini saqlagan holda tarjima qil.
Faqat tarjimaning o'zini yoz, izohsiz.

MATN:
{matn}"""
    return {"type": "text", "text": await ask_gemini(prompt)}


TOOLS = {
    "mustaqil": tool_mustaqil,
    "slayd": tool_slayd,
    "malumot": tool_malumot,
    "konspekt": tool_konspekt,
    "test": tool_test,
    "tarjima": tool_tarjima,
}


async def run_tool(name: str, params: dict) -> dict:
    fn = TOOLS.get(name)
    if not fn:
        raise ToolError("Noma'lum vosita.")
    return await fn(params if isinstance(params, dict) else {})
