"""D4RK Team - Telegram group manager """
import asyncio, hashlib, html, json, logging, os, re, sqlite3, time
import roles

import sys

import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart
from aiogram.types import (CallbackQuery, ChatPermissions, InlineKeyboardButton,
                           InlineKeyboardMarkup, Message)
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

TOKEN = os.getenv("BOT_TOKEN", "")
TURSO_URL = os.getenv("TURSO_URL", "").replace("libsql://", "https://").rstrip("/")
TURSO_TOKEN = os.getenv("TURSO_TOKEN", "")
BASE_URL = os.getenv("RENDER_EXTERNAL_URL", "")
NAME = "D4RK Team"
WARN_LIMIT = 3
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
log = logging.getLogger("d4rk")


# ---------- database ----------
class DB:
    """Turso over its HTTP API; local SQLite when TURSO_URL is empty."""
    def __init__(self):
        self.http = None
        self.local = None if TURSO_URL else sqlite3.connect("local.db", isolation_level=None)

    async def run(self, sql, *args):
        if self.local:
            return self.local.execute(sql, args).fetchall()
        self.http = self.http or aiohttp.ClientSession(
            headers={"Authorization": f"Bearer {TURSO_TOKEN}"},
            timeout=aiohttp.ClientTimeout(total=15))
        stmt = {"sql": sql, "args": [
            {"type": "integer" if isinstance(a, int) else "text", "value": str(a)} for a in args]}
        body = {"requests": [{"type": "execute", "stmt": stmt}, {"type": "close"}]}
        async with self.http.post(f"{TURSO_URL}/v2/pipeline", json=body) as r:
            r.raise_for_status()
            res = (await r.json())["results"][0]
        if res["type"] != "ok":
            raise RuntimeError(res["error"]["message"])
        return [tuple(int(c["value"]) if c["type"] == "integer" else c.get("value") for c in row)
                for row in res["response"]["result"]["rows"]]

    async def init(self):
        await self.run("CREATE TABLE IF NOT EXISTS groups(chat_id INTEGER PRIMARY KEY, locks TEXT)")
        await self.run("CREATE TABLE IF NOT EXISTS warns(chat_id INTEGER, user_id INTEGER, "
                       "n INTEGER, PRIMARY KEY(chat_id, user_id))")


db = DB()
cache: dict[int, dict | None] = {}


async def get_locks(chat_id):
    """None means the bot is not installed in this group."""
    if chat_id not in cache:
        rows = await db.run("SELECT locks FROM groups WHERE chat_id=?", chat_id)
        cache[chat_id] = json.loads(rows[0][0]) if rows else None
    return cache[chat_id]


async def save_locks(chat_id, locks):
    await db.run("INSERT INTO groups VALUES(?,?) ON CONFLICT(chat_id) DO UPDATE SET locks=excluded.locks",
                 chat_id, json.dumps(locks))
    cache[chat_id] = locks


# ---------- locks ----------
def entities(m):
    return {e.type for e in (m.entities or m.caption_entities or [])}


def text_of(m):
    return m.text or m.caption or ""


def has_link(m):
    return bool(entities(m) & {"url", "text_link"}
                or re.search(r"(https?://|www\.|t\.me/|telegram\.me/)", text_of(m), re.I))


MAIN = {
    "link": ("لینک", has_link),
    "username": ("یوزرنیم", lambda m: "mention" in entities(m)),
    "mention": ("منشن", lambda m: "text_mention" in entities(m)),
    "hashtag": ("هشتگ", lambda m: "hashtag" in entities(m)),
    "phone": ("شماره", lambda m: "phone_number" in entities(m)
              or re.search(r"(\+98|0098|0)9\d{9}", text_of(m))),
    "forward": ("فوروارد", lambda m: m.forward_origin),
    "inline": ("ربات اینلاین", lambda m: m.via_bot),
    "english": ("انگلیسی", lambda m: re.search(r"[A-Za-z]", text_of(m))),
    "persian": ("فارسی", lambda m: re.search(r"[\u0600-\u06FF]", text_of(m))),
    "reply": ("ریپلای", lambda m: m.reply_to_message and not m.is_topic_message),
    "text": ("متن", lambda m: m.text),
}
MEDIA = {
    "photo": ("عکس", lambda m: m.photo),
    "video": ("فیلم", lambda m: m.video),
    "gif": ("گیف", lambda m: m.animation),
    "sticker": ("استیکر", lambda m: m.sticker),
    "voice": ("ویس", lambda m: m.voice),
    "music": ("موزیک", lambda m: m.audio),
    "file": ("فایل", lambda m: m.document and not m.animation),
    "videonote": ("فیلم سلفی", lambda m: m.video_note),
    "story": ("استوری", lambda m: m.story),
    "location": ("لوکیشن", lambda m: m.location),
    "contact": ("مخاطب", lambda m: m.contact),
    "poll": ("نظرسنجی", lambda m: m.poll),
    "dice": ("تاس", lambda m: m.dice),
}
ALL = MAIN | MEDIA
MODES = {"delete": "حذف", "warn": "اخطار", "mute": "سکوت", "ban": "مسدود"}
SEVERITY = list(MODES)


# ---------- panel ----------
def btn(text, data, style=None):
    return InlineKeyboardButton(text=text, callback_data=data, style=style)


def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("🛡 قفل‌های اصلی", "p:main:0", "danger")],
        [btn("🖼 قفل‌های رسانه", "p:media:0", "primary")],
        [btn("📖 راهنمای دستورها", "help", "success")],
        [btn("✖️ بستن پنل", "close", "danger")]])


def lock_page(locks, group, page):
    keys = list(MAIN if group == "main" else MEDIA)
    pages = (len(keys) + 5) // 6
    rows = []
    for k in keys[page * 6:page * 6 + 6]:
        on, mode = k in locks, locks.get(k, "delete")
        rows.append([btn(f"{ALL[k][0]} {'✓' if on else '✗'}", f"t:{group}:{page}:{k}",
                         "success" if on else "danger"),
                     btn(f"حالت: {MODES[mode] if on else '—'}", f"m:{group}:{page}:{k}", "primary")])
    rows.append([btn("• قبلی", f"p:{group}:{(page - 1) % pages}"),
                 btn(f"{page + 1}/{pages}", "noop"),
                 btn("بعدی ►", f"p:{group}:{(page + 1) % pages}")])
    rows.append([btn("بازگشت", "home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ---------- handlers ----------
router = Router()
GROUP = F.chat.type.in_({"group", "supergroup"})
admin_cache: dict[int, tuple[float, set]] = {}


async def is_admin(bot, chat_id, user_id):
    if roles.is_sudo(user_id):  # sudo: full access in every group
        return True
    stamp, ids = admin_cache.get(chat_id, (0, set()))
    if time.time() - stamp > 60:
        ids = {a.user.id for a in await bot.get_chat_administrators(chat_id)}
        admin_cache[chat_id] = (time.time(), ids)
    cfg = await xget(chat_id)
    if user_id in ids and user_id not in cfg.get("honorary", []):
        return True
    return user_id in [i for k in ("owners", "seniors", "deputies", "mods") for i in cfg.get(k, [])]


async def sender_is_admin(m, bot):
    if m.sender_chat and m.sender_chat.id == m.chat.id:  # anonymous admin
        return True
    return bool(m.from_user) and await is_admin(bot, m.chat.id, m.from_user.id)


async def can_setup(m, bot):
    """Admins and sellers can change a group's settings and install the bot."""
    return await sender_is_admin(m, bot) or (bool(m.from_user) and roles.is_seller(m.from_user.id))


@router.message(CommandStart(), F.chat.type == "private")
async def start(m: Message):
    await m.answer(f"<b>{NAME}</b>\nمنو به گروه اضافه کن، ادمینم کن (حذف پیام و محدود کردن کاربر) "
                   "و بنویس «نصب».")


@router.message(GROUP, F.text == "پنل")
async def panel(m: Message, bot: Bot):
    if await sender_is_admin(m, bot) and await get_locks(m.chat.id) is not None:
        await m.reply(f"⚙️ پنل <b>{NAME}</b>", reply_markup=main_menu())


@router.callback_query()
async def on_button(c: CallbackQuery, bot: Bot):
    if not c.message or not await is_admin(bot, c.message.chat.id, c.from_user.id):
        return await c.answer("فقط مدیرها", show_alert=True)
    chat_id = c.message.chat.id
    locks = await get_locks(chat_id)
    if locks is None or c.data == "noop":
        return await c.answer()
    if c.data == "close":
        await c.message.delete()
        return await c.answer()
    if c.data == "home":
        await c.message.edit_reply_markup(reply_markup=main_menu())
        return await c.answer()
    action, group, page, *key = c.data.split(":")
    if key:
        key, locks = key[0], dict(locks)
        if action == "t":
            if locks.pop(key, None) is None:
                locks[key] = "delete"
        elif key in locks:
            locks[key] = SEVERITY[(SEVERITY.index(locks[key]) + 1) % len(SEVERITY)]
        else:
            return await c.answer("اول قفل رو روشن کن")
        await save_locks(chat_id, locks)
    await c.message.edit_reply_markup(reply_markup=lock_page(locks, group, int(page)))
    await c.answer()


async def punish(m, bot, mode, reason="قوانین گروه"):
    chat_id, user = m.chat.id, m.from_user
    await m.delete()
    await sys.modules[__name__].removed(m, bot, reason)
    if mode == "delete" or m.sender_chat:  # channel senders: delete only
        return
    name = f'<a href="tg://user?id={user.id}">{html.escape(user.full_name)}</a>'
    if mode == "warn":
        n = (await db.run("INSERT INTO warns VALUES(?,?,1) ON CONFLICT(chat_id,user_id) "
                          "DO UPDATE SET n=n+1 RETURNING n", chat_id, user.id))[0][0]
        conf = await mget(chat_id)
        limit = conf.get("warn_limit", WARN_LIMIT)
        if n < limit:
            text = f"⚠️ {name} اخطار {n}/{limit}"
            if conf.get("pvwarn", True):
                try:
                    return await bot.send_message(user.id, f"{text}\nگروه: {html.escape(m.chat.title or '')}")
                except TelegramAPIError:
                    pass  # user never started the bot: warn in the group
            return await bot.send_message(chat_id, text)
        await db.run("DELETE FROM warns WHERE chat_id=? AND user_id=?", chat_id, user.id)
        mode = conf.get("warn_mode", "mute")
    if mode == "kick":
        await bot.ban_chat_member(chat_id, user.id)
        await bot.unban_chat_member(chat_id, user.id)
        return await bot.send_message(chat_id, f"👢 {name} اخراج شد.")
    if mode == "mute":
        await bot.restrict_chat_member(chat_id, user.id, ChatPermissions(can_send_messages=False))
        await bot.send_message(chat_id, f"🔇 {name} سکوت شد.")
    else:
        await bot.ban_chat_member(chat_id, user.id)
        await bot.send_message(chat_id, f"⛔️ {name} مسدود شد.")


@router.message(GROUP)
@router.edited_message(GROUP)
async def guard(m: Message, bot: Bot):
    locks = await get_locks(m.chat.id)
    if locks is None:
        return
    deny = (await xget(m.chat.id)).get("userdeny", {}).get(str(m.from_user.id), []) if m.from_user else []
    if not (locks or deny) or (m.is_automatic_forward and "channelpost" not in locks):
        return
    hits = [mode for key, mode in locks.items() if key in ALL and ALL[key][1](m)]
    personal = any(ALL[key][1](m) for key in deny if key in ALL)
    if not (hits or personal) or await sender_is_admin(m, bot):
        return
    if (m.from_user and m.from_user.id in (await xget(m.chat.id))["vip"]
            and not (await mget(m.chat.id)).get("limit_vip")):
        vipdeny = (await xget(m.chat.id)).get("vipdeny", [])
        hits = [mode for key, mode in locks.items() if key in vipdeny and key in ALL and ALL[key][1](m)]
        if not (hits or personal):
            return
    if (await mget(m.chat.id)).get("dellog"):
        await creator_dm(bot, m.chat.id, "🗑 حذف شد از " + html.escape(
            f"{m.from_user.full_name if m.from_user else '?'}: {text_of(m)[:200]}"))
    try:
        await punish(m, bot, max(hits or ["delete"], key=SEVERITY.index))
    except TelegramAPIError as e:
        log.warning("punish failed in %s: %s", m.chat.id, e)


# ---------- run ----------
async def main_polling(bot, dp, init):
    await init()
    await bot.delete_webhook()
    await dp.start_polling(bot)


def build(bot):
    core = sys.modules[__name__]
    dp = Dispatcher()
    import extra, more, mgmt, panel, commands, replica, submenus, members, cleanup, links, helpmenu, miniapp, premium
    import lang, owner, stats, whisper, fun, play, games2, funzone, tags, sightpool
    extra_router, extra_mw, extra_init = extra.setup(core)
    more_router, more_mw, more_init = more.setup(core)
    mgmt_router, mgmt_mw, mgmt_touch, mgmt_init = mgmt.setup(core)
    panel_router, panel_mw = panel.setup(core)
    command_router = commands.setup(core)
    replica_router = replica.setup(core)
    submenu_router = submenus.setup(core)
    members_router, members_mw, members_init = members.setup(core)
    cleanup_router, message_log, cleanup_init = cleanup.setup(core)
    stats_router, track, stats_init = stats.setup(core)
    owner_router, owner_init = owner.setup(core)
    whisper_router, whisper_init = whisper.setup(core)
    fun_router = fun.setup(core)
    play_router = play.setup(core)
    games2_router = games2.setup(core)
    funzone_router = funzone.setup(core)
    roles_router, roles_init = roles.setup(core)
    sight_router, sight_init = sightpool.setup(core)
    tags_router = tags.setup(core)
    for middleware in (track, message_log, mgmt_mw, panel_mw, more_mw, extra_mw, core.load_white, members_mw, lang.middleware):
        dp.message.outer_middleware(middleware)
    dp.edited_message.outer_middleware(core.load_white)
    dp.edited_message.outer_middleware(more_mw)
    dp.callback_query.outer_middleware(mgmt_touch)
    premium_router, premium_init = premium.setup(core)
    dp.include_routers(sight_router, roles_router, tags_router, whisper_router, fun_router, games2_router, funzone_router, play_router, premium_router, owner_router, stats_router, mgmt_router, replica_router, links.setup(core),
                       helpmenu.setup(core), miniapp.setup(core), cleanup_router, members_router, command_router,
                       submenu_router, panel_router, more_router, extra_router, router)

    async def init():
        await db.init()
        await roles_init()
        await sight_init()
        await extra_init()
        await more_init()
        await members_init()
        await cleanup_init(bot)
        await mgmt_init(bot)
        await stats_init(bot)
        await owner_init(bot)
        await whisper_init()
        await premium_init(bot)  # last: decorates what the others send
    return dp, init


def main():
    logging.basicConfig(level=logging.INFO)
    if not TOKEN:  # deployed before the secrets were added: stay healthy and say so
        log.warning("BOT_TOKEN is not set. Add it in Render > Environment.")
        app = web.Application()

        async def waiting(_):
            return web.Response(text="waiting for BOT_TOKEN")

        app.router.add_get("/health", waiting)
        app.router.add_get("/", waiting)
        return web.run_app(app, host="0.0.0.0", port=int(os.getenv("PORT", "10000")))
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    dp, init = build(bot)
    if not BASE_URL:  # local run
        return asyncio.run(main_polling(bot, dp, init))

    secret = hashlib.sha256(TOKEN.encode()).hexdigest()

    async def keep_alive():
        """Render's free plan sleeps a web service with no traffic: ping our own /health every 10 minutes."""
        import aiohttp
        async with aiohttp.ClientSession() as s:
            while True:
                await asyncio.sleep(600)
                try:
                    async with s.get(f"{BASE_URL}/health", timeout=aiohttp.ClientTimeout(total=30)) as r:
                        await r.read()
                except Exception as e:
                    log.warning("keep-alive failed: %s", e)

    async def on_start(_):
        await init()
        asyncio.create_task(keep_alive())
        await bot.set_webhook(f"{BASE_URL}/webhook", secret_token=secret,
                              allowed_updates=dp.resolve_used_update_types())

    async def health(_):
        return web.Response(text="ok")

    app = web.Application()
    app.router.add_get("/health", health)
    app.router.add_get("/", health)
    sys.modules[__name__].miniapp_routes(app, bot)
    SimpleRequestHandler(dp, bot, secret_token=secret).register(app, path="/webhook")
    setup_application(app, dp, bot=bot)
    app.on_startup.append(on_start)
    web.run_app(app, host="0.0.0.0", port=int(os.getenv("PORT", "10000")))


if __name__ == "__main__":
    main()
