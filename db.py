"""Ma'lumotlar bazasi: foydalanuvchilar, so'rovlar va sozlamalar.

DATABASE_URL berilgan bo'lsa — PostgreSQL (masalan, Neon). Ma'lumotlar doimiy saqlanadi.
Berilmagan bo'lsa — SQLite fayl. Render'ning bepul serverida u qayta ishga tushganda o'chib ketadi.
"""
import asyncio
import logging
import os
import re
import sqlite3
import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

log = logging.getLogger("talaba.db")

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
TZ_OFFSET = int(os.getenv("TZ_OFFSET", "5"))  # Toshkent vaqti UTC+5
DEFAULT_LIMIT = int(os.getenv("DAILY_LIMIT", "20"))

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users(
        id BIGINT PRIMARY KEY, name TEXT, username TEXT,
        created BIGINT, last_seen BIGINT, daily_limit INTEGER, blocked INTEGER DEFAULT 0)""",
    "CREATE TABLE IF NOT EXISTS requests(user_id BIGINT, tool TEXT, created BIGINT)",
    "CREATE INDEX IF NOT EXISTS req_user_time ON requests(user_id, created)",
    "CREATE INDEX IF NOT EXISTS req_time ON requests(created)",
    "CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)",
]

_pool = None          # asyncpg pool
_sqlite = None        # sqlite3 ulanishi
_lock = asyncio.Lock()


def _clean_pg_url(url: str) -> str:
    """asyncpg tushunmaydigan parametrlarni olib tashlash (Neon 'channel_binding' qo'shadi)."""
    parts = urlsplit(url)
    q = [(k, v) for k, v in parse_qsl(parts.query) if k != "channel_binding"]
    return urlunsplit(parts._replace(query=urlencode(q)))


def _pg_sql(sql: str) -> str:
    n = 0

    def repl(_):
        nonlocal n
        n += 1
        return f"${n}"
    return re.sub(r"\?", repl, sql)


async def init():
    global _pool, _sqlite
    if DATABASE_URL:
        import asyncpg
        _pool = await asyncpg.create_pool(_clean_pg_url(DATABASE_URL), min_size=1, max_size=5)
        async with _pool.acquire() as con:
            for s in SCHEMA:
                await con.execute(s)
        log.info("PostgreSQL bazasi ulandi")
    else:
        path = os.getenv("SQLITE_PATH", "talaba.db")
        _sqlite = sqlite3.connect(path, check_same_thread=False)
        _sqlite.row_factory = sqlite3.Row
        for s in SCHEMA:
            _sqlite.execute(s)
        _sqlite.commit()
        log.warning("DATABASE_URL yo'q — SQLite ishlatilmoqda (server qayta ishga tushsa ma'lumotlar o'chadi)")


async def execute(sql: str, *args):
    if _pool:
        async with _pool.acquire() as con:
            await con.execute(_pg_sql(sql), *args)
        return
    async with _lock:
        def run():
            _sqlite.execute(sql, args)
            _sqlite.commit()
        await asyncio.to_thread(run)


async def fetch(sql: str, *args) -> list[dict]:
    if _pool:
        async with _pool.acquire() as con:
            return [dict(r) for r in await con.fetch(_pg_sql(sql), *args)]
    async with _lock:
        return await asyncio.to_thread(lambda: [dict(r) for r in _sqlite.execute(sql, args).fetchall()])


async def fetchval(sql: str, *args):
    rows = await fetch(sql, *args)
    if not rows:
        return None
    return next(iter(rows[0].values()))


# ------------------------------------------------------------------ vaqt

def day_start(now: float | None = None) -> int:
    now = int(now or time.time())
    off = TZ_OFFSET * 3600
    return (now + off) // 86400 * 86400 - off


# ------------------------------------------------------------- sozlamalar

async def get_setting(key: str, default: str = "") -> str:
    v = await fetchval("SELECT value FROM settings WHERE key = ?", key)
    return default if v is None else v


async def set_setting(key: str, value: str):
    await execute(
        "INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        key, value)


async def default_limit() -> int:
    try:
        return int(await get_setting("default_limit", str(DEFAULT_LIMIT)))
    except ValueError:
        return DEFAULT_LIMIT


# --------------------------------------------------------- foydalanuvchi

async def touch_user(user: dict):
    now = int(time.time())
    name = " ".join(x for x in [user.get("first_name"), user.get("last_name")] if x)[:120]
    await execute(
        """INSERT INTO users(id, name, username, created, last_seen, blocked) VALUES(?, ?, ?, ?, ?, 0)
           ON CONFLICT(id) DO UPDATE SET name = excluded.name, username = excluded.username,
           last_seen = excluded.last_seen, blocked = 0""",
        int(user["id"]), name, (user.get("username") or "")[:64], now, now)


async def user_limit(uid: int) -> int:
    personal = await fetchval("SELECT daily_limit FROM users WHERE id = ?", uid)
    return int(personal) if personal else await default_limit()


async def set_user_limit(uid: int, limit: int | None) -> bool:
    exists = await fetchval("SELECT COUNT(*) FROM users WHERE id = ?", uid)
    if not exists:
        return False
    await execute("UPDATE users SET daily_limit = ? WHERE id = ?", limit, uid)
    return True


async def used_today(uid: int) -> int:
    return int(await fetchval(
        "SELECT COUNT(*) FROM requests WHERE user_id = ? AND created >= ?", uid, day_start()) or 0)


async def log_request(uid: int, tool: str):
    await execute("INSERT INTO requests(user_id, tool, created) VALUES(?, ?, ?)", uid, tool, int(time.time()))


async def set_blocked(uid: int):
    await execute("UPDATE users SET blocked = 1 WHERE id = ?", uid)


async def active_user_ids() -> list[int]:
    return [int(r["id"]) for r in await fetch("SELECT id FROM users WHERE blocked = 0")]


async def user_info(uid: int) -> dict | None:
    rows = await fetch("SELECT * FROM users WHERE id = ?", uid)
    return rows[0] if rows else None


# ------------------------------------------------------------ statistika

async def stats() -> dict:
    today = day_start()
    week = today - 6 * 86400
    q = lambda sql, *a: fetchval(sql, *a)  # noqa: E731
    tools = await fetch(
        "SELECT tool, COUNT(*) AS n FROM requests WHERE created >= ? GROUP BY tool ORDER BY n DESC", week)
    return {
        "users": int(await q("SELECT COUNT(*) FROM users") or 0),
        "blocked": int(await q("SELECT COUNT(*) FROM users WHERE blocked = 1") or 0),
        "new_today": int(await q("SELECT COUNT(*) FROM users WHERE created >= ?", today) or 0),
        "active_today": int(await q("SELECT COUNT(*) FROM users WHERE last_seen >= ?", today) or 0),
        "active_week": int(await q("SELECT COUNT(*) FROM users WHERE last_seen >= ?", week) or 0),
        "req_today": int(await q("SELECT COUNT(*) FROM requests WHERE created >= ?", today) or 0),
        "req_total": int(await q("SELECT COUNT(*) FROM requests") or 0),
        "premium": int(await q("SELECT COUNT(*) FROM users WHERE daily_limit IS NOT NULL") or 0),
        "tools_week": [{"tool": r["tool"], "n": int(r["n"])} for r in tools],
        "persistent": bool(_pool),
    }
