"""Talaba Yordamchi — Telegram bot + Mini App serveri.

Ishga tushirish:  python app.py
Sozlamalar .env faylida yoki server muhit o'zgaruvchilarida (QOLLANMA.md ga qarang).
"""
import asyncio
import hashlib
import hmac
import json
import logging
import os
import time
from datetime import date
from pathlib import Path
from urllib.parse import parse_qsl

# .env faylini o'qish (agar bo'lsa) — qo'shimcha kutubxonasiz
_env = Path(__file__).with_name(".env")
if _env.exists():
    for _line in _env.read_text(encoding="utf-8").splitlines():
        if "=" in _line and not _line.strip().startswith("#"):
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

from aiohttp import web  # noqa: E402
from aiogram import Bot, Dispatcher, F, Router  # noqa: E402
from aiogram.filters import Command, CommandStart  # noqa: E402
from aiogram.types import (  # noqa: E402
    BotCommand, BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup,
    MenuButtonWebApp, Message, WebAppInfo,
)
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application  # noqa: E402

import ai  # noqa: E402
import files  # noqa: E402

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
BASE_URL = os.getenv("BASE_URL", "").rstrip("/")          # masalan: https://talaba-bot.onrender.com
MODE = os.getenv("MODE", "webhook")                        # webhook yoki polling
PORT = int(os.getenv("PORT", "8080"))
DAILY_LIMIT = int(os.getenv("DAILY_LIMIT", "20"))          # bir talabaga kuniga nechta so'rov
WEBHOOK_SECRET = hashlib.sha256(("wh" + BOT_TOKEN).encode()).hexdigest()[:32]

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("talaba")

if not BOT_TOKEN:
    raise SystemExit("BOT_TOKEN kiritilmagan. .env fayliga yoki server sozlamalariga qo'shing.")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()
router = Router()
dp.include_router(router)
WEBAPP_DIR = Path(__file__).with_name("webapp")


# ----------------------------------------------------------------- bot

def open_button() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="📚 Ilovani ochish", web_app=WebAppInfo(url=BASE_URL + "/"))
    ]])


@router.message(CommandStart())
async def cmd_start(m: Message):
    name = m.from_user.first_name if m.from_user else "do'stim"
    await m.answer(
        f"Assalomu alaykum, {name}! 👋\n\n"
        "Men <b>Talaba Yordamchi</b>man. Men bilan siz:\n"
        "📝 mustaqil ish yozasiz (Word fayl)\n"
        "📊 slayd tayyorlaysiz (PowerPoint fayl)\n"
        "🔎 istalgan mavzuda ma'lumot topasiz\n"
        "📒 uzun matnni konspekt qilasiz\n"
        "✅ o'zingizni test bilan tekshirasiz\n"
        "🌐 matnni tarjima qilasiz\n\n"
        "Boshlash uchun pastdagi tugmani bosing 👇",
        reply_markup=open_button(), parse_mode="HTML",
    )


@router.message(Command("yordam"))
async def cmd_help(m: Message):
    await m.answer(
        "ℹ️ <b>Qanday foydalaniladi?</b>\n\n"
        "1. «Ilovani ochish» tugmasini bosing.\n"
        "2. Kerakli bo'limni tanlang va mavzuni yozing.\n"
        "3. Tayyor Word yoki PowerPoint fayl shu chatga keladi.\n\n"
        f"Kuniga {DAILY_LIMIT} ta so'rov bepul.\n"
        "⚠️ AI ba'zan xato qilishi mumkin — muhim ma'lumotlarni darslik orqali tekshiring.",
        reply_markup=open_button(), parse_mode="HTML",
    )


@router.message(F.text)
async def any_text(m: Message):
    await m.answer("Barcha imkoniyatlar ilova ichida 👇", reply_markup=open_button())


async def on_startup(bot: Bot):
    await bot.set_my_commands([
        BotCommand(command="start", description="Botni ishga tushirish"),
        BotCommand(command="yordam", description="Yordam"),
    ])
    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(text="Ochish", web_app=WebAppInfo(url=BASE_URL + "/")))
    if MODE == "webhook":
        await bot.set_webhook(BASE_URL + "/webhook", secret_token=WEBHOOK_SECRET)
        log.info("Webhook o'rnatildi: %s/webhook", BASE_URL)


dp.startup.register(on_startup)


# ------------------------------------------------------- xavfsizlik va limit

def verify_init_data(init_data: str) -> dict | None:
    """Telegram Mini App dan kelgan ma'lumot haqiqiyligini tekshirish."""
    try:
        pairs = dict(parse_qsl(init_data, strict_parsing=True))
    except ValueError:
        return None
    received = pairs.pop("hash", None)
    if not received:
        return None
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received):
        return None
    if time.time() - int(pairs.get("auth_date", "0")) > 86400:
        return None
    try:
        return json.loads(pairs.get("user", "{}")) or None
    except json.JSONDecodeError:
        return None


_usage: dict[int, tuple[str, int]] = {}


def used_today(uid: int) -> int:
    day, n = _usage.get(uid, ("", 0))
    return n if day == date.today().isoformat() else 0


def add_use(uid: int):
    _usage[uid] = (date.today().isoformat(), used_today(uid) + 1)


def err(msg: str, status: int = 400):
    return web.json_response({"error": msg}, status=status)


async def read_request(request: web.Request):
    try:
        data = await request.json()
    except Exception:
        return None, None
    return data, verify_init_data(data.get("initData", ""))


# ------------------------------------------------------------------- API

async def api_me(request: web.Request):
    data, user = await read_request(request)
    if not user:
        return err("Ilovani Telegram ichidan oching.", 401)
    return web.json_response({"left": DAILY_LIMIT - used_today(user["id"]), "limit": DAILY_LIMIT})


async def api_generate(request: web.Request):
    data, user = await read_request(request)
    if not user:
        return err("Ilovani Telegram ichidan oching.", 401)
    uid = user["id"]
    if used_today(uid) >= DAILY_LIMIT:
        return err(f"Bugungi limit ({DAILY_LIMIT} ta) tugadi. Ertaga yana keling! 🙂", 429)
    try:
        result = await ai.run_tool(data.get("tool", ""), data.get("params") or {})
    except ai.ToolError as e:
        return err(str(e))
    except Exception:
        log.exception("AI xatosi")
        return err("AI bilan bog'lanib bo'lmadi. Birozdan keyin qayta urinib ko'ring.", 502)
    add_use(uid)
    result["left"] = DAILY_LIMIT - used_today(uid)
    return web.json_response(result)


async def api_file(request: web.Request):
    data, user = await read_request(request)
    if not user:
        return err("Ilovani Telegram ichidan oching.", 401)
    kind = data.get("kind")
    try:
        if kind == "docx":
            text = str(data.get("text", ""))[:60000]
            mavzu = str(data.get("mavzu", "Mustaqil ish"))[:300]
            info = {k: str(v)[:150] for k, v in (data.get("info") or {}).items()}
            content = await asyncio.to_thread(files.build_docx, text, mavzu, info)
            name = files.safe_filename(mavzu, "docx")
            caption = "📝 Mustaqil ishingiz tayyor!\n\nWord'da ochib, kerak bo'lsa tahrirlang."
        elif kind == "pptx":
            deck = data.get("deck") or {}
            content = await asyncio.to_thread(files.build_pptx, deck, data.get("theme", "kok"))
            name = files.safe_filename(deck.get("title", "Taqdimot"), "pptx")
            caption = "📊 Taqdimotingiz tayyor!\n\nPowerPoint yoki Google Slides'da oching."
        else:
            return err("Noma'lum fayl turi.")
        await bot.send_document(user["id"], BufferedInputFile(content, filename=name), caption=caption)
    except Exception:
        log.exception("Fayl yuborishda xato")
        return err("Faylni yuborib bo'lmadi. Botga /start yozib, qayta urinib ko'ring.", 500)
    return web.json_response({"ok": True})


async def index(request: web.Request):
    return web.FileResponse(Path(__file__).with_name("index.html"))


async def health(request: web.Request):
    return web.Response(text="ok")


def make_app() -> web.Application:
    app = web.Application(client_max_size=2 * 1024 * 1024)
    app.router.add_get("/", index)
    app.router.add_get("/health", health)
    app.router.add_post("/api/me", api_me)
    app.router.add_post("/api/generate", api_generate)
    app.router.add_post("/api/file", api_file)
    return app


async def run_polling():
    """Kompyuterda sinash uchun: bot polling, Mini App esa PORT da."""
    app = make_app()
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    log.info("Mini App: http://localhost:%s", PORT)
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


def main():
    if not BASE_URL.startswith("https://"):
        log.warning("BASE_URL https:// bilan boshlanishi kerak, aks holda Mini App Telegram'da ochilmaydi.")
    if MODE == "polling":
        asyncio.run(run_polling())
        return
    app = make_app()
    SimpleRequestHandler(dispatcher=dp, bot=bot, secret_token=WEBHOOK_SECRET).register(app, path="/webhook")
    setup_application(app, dp, bot=bot)
    web.run_app(app, host="0.0.0.0", port=PORT)


if __name__ == "__main__":
    main()
