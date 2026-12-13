"""Gemini (Google AI) bilan ishlash va har bir vosita uchun so'rovlar (promptlar)."""
import asyncio
import json
import os
import re

import aiohttp

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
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


async def ask_gemini(prompt: str, json_mode: bool = False, max_tokens: int = 16000, image: dict | None = None) -> str:
    if not GEMINI_API_KEY:
        raise ToolError("Server sozlanmagan: GEMINI_API_KEY kiritilmagan.")
    parts = [{"text": prompt}]
    if image:
        parts.insert(0, {"inline_data": {"mime_type": image["mime"], "data": image["data"]}})
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": parts}],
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
    return {"type": "text", "text": text, "mavzu": mavzu, "doc_title": "MUSTAQIL ISH"}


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


async def tool_referat(p: dict) -> dict:
    """Referat yoki kurs ishi: avval reja, keyin har bir qism alohida (uzun va sifatli bo'lishi uchun)."""
    mavzu = _clip(p.get("mavzu"), 300)
    if not mavzu:
        raise ToolError("Mavzuni kiriting.")
    kurs = p.get("turi") == "kurs"
    fan = _clip(p.get("fan"), 120)
    sahifa = _int(p.get("sahifa"), 15, 30, 20) if kurs else _int(p.get("sahifa"), 5, 15, 8)
    til = LANGS.get(p.get("til"), LANGS["uz"])
    turi = "kurs ishi" if kurs else "referat"
    fan_txt = f"Fan: {fan}." if fan else ""

    # 1) Reja
    if kurs:
        reja_talab = ("3 ta bob bo'lsin, har bir bobda 2-3 ta paragraf. "
                      'JSON: {"qismlar": [{"nomi": "I BOB. ...", "bandlar": ["1.1. ...", "1.2. ..."]}]}')
    else:
        reja_talab = ('3-4 ta asosiy bo\'lim bo\'lsin. JSON: {"qismlar": [{"nomi": "1. ...", "bandlar": []}]}')
    reja = _parse_json(await ask_gemini(
        f'"{mavzu}" mavzusidagi {turi} uchun reja tuz. {fan_txt} {til} yoz. {reja_talab} Faqat JSON qaytar.',
        json_mode=True, max_tokens=2000))
    qismlar = [q for q in (reja.get("qismlar") or []) if q.get("nomi")][:5]
    if not qismlar:
        raise ToolError("Reja tuzib bo'lmadi. Qayta urinib ko'ring.")

    # 2) Qismlarni parallel yozish
    jami_soz = sahifa * 280
    har_biri = max(350, jami_soz // (len(qismlar) + 1))
    reja_matni = "\n".join(
        q["nomi"] + "".join("\n   " + b for b in (q.get("bandlar") or [])) for q in qismlar)
    sem = asyncio.Semaphore(3)

    async def yoz(vazifa: str, sozlar: int) -> str:
        async with sem:
            return await ask_gemini(
                f'Mavzu: "{mavzu}" ({turi}). {fan_txt} Til: {til}.\nUmumiy reja:\n{reja_matni}\n\n'
                f"{vazifa}\nHajmi taxminan {sozlar} so'z. Ilmiy uslubda, mazmunli, takrorlanishsiz yoz. "
                "Markdown ishlat. Faqat shu qismning matnini yoz, boshqa izoh qo'shma.")

    vazifalar = [yoz("Faqat KIRISH qismini yoz (mavzuning dolzarbligi, maqsad va vazifalar). "
                     "Sarlavha qo'yma.", har_biri // 2 + 150)]
    for q in qismlar:
        bandlar = q.get("bandlar") or []
        if bandlar:
            v = (f'Faqat "{q["nomi"]}" qismini yoz. Ichida quyidagi paragraflar bo\'lsin, har birini '
                 f"## sarlavha bilan boshla: {'; '.join(bandlar)}. Bob nomini sarlavha qilib yozma.")
        else:
            v = f'Faqat "{q["nomi"]}" bo\'limining matnini yoz. Bo\'lim nomini sarlavha qilib yozma.'
        vazifalar.append(yoz(v, har_biri))
    vazifalar.append(yoz(
        "Faqat XULOSA qismini yoz, sarlavha qo'yma. Keyin '# Foydalanilgan adabiyotlar' sarlavhasi ostida "
        "6-10 ta umumiy tanilgan darslik va manbalarni raqamlab yoz (aniq bo'lmagan sahifa yoki havolalarni to'qima).",
        har_biri // 2 + 150))
    natija = await asyncio.gather(*vazifalar)

    md = ["# Reja", "Kirish"]
    for q in qismlar:
        md.append(q["nomi"])
        md += ["   " + b for b in (q.get("bandlar") or [])]
    md += ["Xulosa", "Foydalanilgan adabiyotlar", "", "# Kirish", natija[0]]
    for q, matn in zip(qismlar, natija[1:-1]):
        md += [f"# {q['nomi']}", matn]
    md += ["# Xulosa", natija[-1]]
    return {"type": "text", "text": "\n".join(md), "mavzu": mavzu,
            "doc_title": "KURS ISHI" if kurs else "REFERAT"}


async def tool_masala(p: dict) -> dict:
    matn = _clip(p.get("matn"), 4000)
    rasm = p.get("rasm") or ""
    image = None
    if rasm:
        m = re.match(r"^data:(image/[\w+.-]+);base64,(.+)$", rasm, re.S)
        if not m or len(m.group(2)) > 8_000_000:
            raise ToolError("Rasmni o'qib bo'lmadi yoki u juda katta.")
        image = {"mime": m.group(1), "data": m.group(2)}
    if not matn and not image:
        raise ToolError("Masala matnini yozing yoki rasmini yuklang.")
    fan = _clip(p.get("fan"), 60)
    prompt = f"""Talaba masalasini yech{(" (" + fan + ")") if fan else ""}.
{"Masala rasmda berilgan." if image else ""}
{("Masala: " + matn) if matn else ""}

Javobni Markdown'da quyidagicha yoz:
## Berilgan
## Yechish
(bosqichma-bosqich, har bir qadamni tushuntir)
## Javob
(yakuniy javob **qalin** qilib)

Formulalarni LaTeX'siz, oddiy yozuvda yoz: x², √x, a/b, ×, ÷, ≤, ≥, π. $ belgisini ishlatma.
Agar rasmda bir nechta masala bo'lsa, hammasini tartib bilan yech."""
    return {"type": "text", "text": await ask_gemini(prompt, image=image)}


TOOLS = {
    "referat": tool_referat,
    "masala": tool_masala,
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
