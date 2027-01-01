"""Tag system: «تگ» opens a panel; «تگ همه» and friends tag right away, in the background.
Listing every member needs the helper account (telethon); without it the bot only knows people who wrote."""
import asyncio
from datetime import datetime

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import CallbackQuery, Message

from ui import BLUE, GREEN, RED, actor_rows, btn, fa, kb, notice, who

INACTIVE_DAYS = 7   # no activity for this many days = inactive
MAX_TAGS = 3000     # one run tags at most this many people
BATCH = 15          # mentions per message
PAUSE = 3           # seconds between messages: Telegram allows a bot about 20 messages a minute per group

LABELS = {"users": "همه", "admins": "مدیران", "vip": "ویژه‌ها", "active": "فعال‌ها", "idle": "غیرفعال‌ها"}
COMMANDS = {"تگ همه": "users", "تگ کاربران": "users", "تگ مدیران": "admins", "تگ ویژه": "vip",
            "تگ ویژه‌ها": "vip", "تگ فعال": "active", "تگ فعال‌ها": "active", "تگ غیرفعال": "idle",
            "تگ غیرفعال‌ها": "idle"}
RUNNING = {}  # chat id -> the running tag task


def setup(core):
    router = Router()
    group = F.chat.type.in_({"group", "supergroup"})

    def today():
        return datetime.now(core.TEHRAN).date()

    async def from_db(chat_id):
        """{user_id: (name, days since last activity)} from the day stats of this group."""
        rows = await core.db.run(
            "SELECT user_id, MAX(name), MAX(day) FROM daystats WHERE chat_id=? AND user_id>0 GROUP BY user_id",
            chat_id)
        now = today()
        return {uid: (name or "", (now - datetime.strptime(day, "%Y-%m-%d").date()).days)
                for uid, name, day in rows}

    async def from_helper(chat_id):
        """{user_id: (name, days since last seen or None)} for every member, via the helper account."""
        helper = await core.get_helper()
        from telethon.tl.types import UserStatusLastMonth, UserStatusLastWeek, UserStatusOffline, UserStatusOnline, UserStatusRecently
        out, now = {}, datetime.now(core.TEHRAN)
        async for u in helper.iter_participants(chat_id):
            if u.bot or u.deleted:
                continue
            st = u.status
            if isinstance(st, (UserStatusOnline, UserStatusRecently)):
                days = 0
            elif isinstance(st, UserStatusLastWeek):
                days = 7
            elif isinstance(st, UserStatusLastMonth):
                days = 30
            elif isinstance(st, UserStatusOffline):
                days = (now - st.was_online.astimezone(core.TEHRAN)).days
            else:
                days = None  # hidden by the person's privacy settings
            out[u.id] = (" ".join(x for x in (u.first_name, u.last_name) if x), days)
        return out

    async def people(bot, chat_id, kind):
        """([(user_id, name)], source) for a tag kind. source is 'helper' when the whole member list was read."""
        helper_ok = core.helper_ready()
        if kind in ("users", "active", "idle") and helper_ok:
            seen, source = await from_helper(chat_id), "helper"
        elif kind in ("users", "active", "idle"):
            seen, source = await from_db(chat_id), "db"
        if kind == "users":
            picked = {u: n for u, (n, _) in seen.items()}
        elif kind == "active":
            picked = {u: n for u, (n, d) in seen.items() if d is not None and d < INACTIVE_DAYS}
        elif kind == "idle":
            picked = {u: n for u, (n, d) in seen.items() if d is not None and d >= INACTIVE_DAYS}
        elif kind == "admins":
            source = "bot"
            picked = {a.user.id: a.user.full_name for a in await bot.get_chat_administrators(chat_id)
                      if not a.user.is_bot}
        else:  # vip: senior admins, deputies and owners
            source = "bot"
            cfg = await core.xget(chat_id)
            ids = set(cfg.get("seniors", [])) | set(cfg.get("deputies", [])) | set(cfg.get("owners", []))
            known = await from_db(chat_id)
            picked = {u: known.get(u, ("",))[0] for u in ids}
        picked.pop(bot.id, None)
        return list(picked.items()), source

    async def panel_text(bot, chat_id):
        counts = {k: len((await people(bot, chat_id, k))[0]) for k in LABELS}
        note = "" if core.helper_ready() else ("\n⚠️ اکانت هلپر تنظیم نشده ، «همه» و فعال/غیرفعال فقط "
                                               "کسانی را می‌گیرد که در گروه نوشته‌اند .")
        return notice("🏷", "سیستم تگ", [
            ("👥 همه‌ی اعضا", fa(counts["users"])),
            ("🛡 مدیران", fa(counts["admins"])),
            ("⭐ ویژه‌ها", fa(counts["vip"])),
            (f"🔥 فعال ( {fa(INACTIVE_DAYS)} روز اخیر )", fa(counts["active"])),
            (f"💤 غیرفعال ( بیش از {fa(INACTIVE_DAYS)} روز )", fa(counts["idle"])),
        ]) + note

    def panel_markup():
        return kb([
            [btn("👥 همه", "tg:users", BLUE), btn("🛡 مدیران", "tg:admins", BLUE)],
            [btn("⭐ ویژه‌ها", "tg:vip", BLUE)],
            [btn("🔥 فعال‌ها", "tg:active", GREEN), btn("💤 غیرفعال‌ها", "tg:idle", RED)],
            [btn("✖ بستن", "tg:close", RED)],
        ])

    async def run(bot, chat_id, kind, user, items):
        """The actual tagging: batches of mentions, paused so Telegram does not flood-limit the bot."""
        try:
            total = (len(items) + BATCH - 1) // BATCH
            for i in range(0, len(items), BATCH):
                # one mention per line, under a header that says which part of the list this is
                head = (f"🏷 <b>تگ {LABELS[kind]}</b> · بخش {fa(i // BATCH + 1)} از {fa(total)}\n"
                        "━━━━━━━━━━━━\n")
                line = head + "\n".join(who(u, n or "کاربر") for u, n in items[i:i + BATCH])
                while True:
                    try:
                        await bot.send_message(chat_id, line)
                        break
                    except TelegramRetryAfter as e:
                        await asyncio.sleep(e.retry_after)
                await asyncio.sleep(PAUSE)
            await bot.send_message(chat_id, notice("✅", f"تگ {LABELS[kind]} تمام شد",
                                                   [("👥 تعداد", fa(len(items)))]
                                                   + actor_rows(user, core.TEHRAN, core.jalali)))
        except asyncio.CancelledError:
            await bot.send_message(chat_id, notice("⏹", "تگ متوقف شد", [("👥 تا اینجا", fa(i))]))
            raise
        except TelegramAPIError as e:
            core.log.warning("tag run failed: %s", e)
        finally:
            RUNNING.pop(chat_id, None)

    async def start(bot, chat_id, kind, user):
        if chat_id in RUNNING:
            return await bot.send_message(chat_id, notice("⚠️", "یک تگ در حال اجراست",
                                                          [("✋ برای توقف", "«توقف تگ» بنویس")]))
        items, source = await people(bot, chat_id, kind)
        if not items:
            return await bot.send_message(chat_id, notice("🏷", f"تگ {LABELS[kind]}", [("👥 تعداد", "۰")]))
        capped = items[:MAX_TAGS]
        rows = [("👥 تعداد", fa(len(capped)))]
        if len(items) > MAX_TAGS:
            rows.append(("⚠️ محدودیت", f"فقط {fa(MAX_TAGS)} نفر اول"))
        if source == "db":
            rows.append(("ℹ️ منبع", "فقط کسانی که نوشته‌اند ( هلپر تنظیم نشده )"))
        await bot.send_message(chat_id, notice("🏷", f"تگ {LABELS[kind]} شروع شد", rows
                                               + [("🕒 ساعت", datetime.now(core.TEHRAN).strftime("%H:%M"))]))
        RUNNING[chat_id] = asyncio.create_task(run(bot, chat_id, kind, user, capped))

    @router.message(group, F.text == "تگ")
    async def open_panel(m: Message, bot):
        if not await core.sender_is_admin(m, bot):
            return
        await m.reply(await panel_text(bot, m.chat.id), reply_markup=panel_markup())

    @router.message(group, F.text.in_(set(COMMANDS)))
    async def direct(m: Message, bot):
        if not await core.sender_is_admin(m, bot):
            return
        await start(bot, m.chat.id, COMMANDS[m.text], m.from_user)

    @router.message(group, F.text == "توقف تگ")
    async def stop(m: Message, bot):
        if not await core.sender_is_admin(m, bot):
            return
        task = RUNNING.get(m.chat.id)
        if not task:
            return await m.reply(notice("ℹ️", "تگی در حال اجرا نیست"))
        task.cancel()

    @router.callback_query(F.data.startswith("tg:"))
    async def click(c: CallbackQuery, bot):
        chat_id = c.message.chat.id
        if not await core.is_admin(bot, chat_id, c.from_user.id):
            return await c.answer("فقط مدیران گروه از این پنل استفاده می‌کنند.", show_alert=True)
        kind = c.data.split(":", 1)[1]
        if kind == "close":
            try:
                await c.message.delete()
            except TelegramAPIError:
                pass
            return await c.answer()
        if kind not in LABELS:
            return await c.answer()
        await c.answer()
        await start(bot, chat_id, kind, c.from_user)

    return router
