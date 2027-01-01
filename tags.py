"""Tag system: «تگ» opens a panel, «تگ کاربران» and friends tag right away."""
import asyncio
from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, Message

from ui import BLUE, GREEN, RED, actor_rows, btn, kb, notice, who

INACTIVE_DAYS = 7   # no activity for this many days = inactive
MAX_TAGS = 300      # Telegram bots can't list every member; cap one run
BATCH = 10          # mentions per message

LABELS = {"users": "کاربران", "admins": "مدیران", "vip": "ویژه‌ها",
          "active": "فعال‌ها", "idle": "غیرفعال‌ها"}
COMMANDS = {"تگ کاربران": "users", "تگ همه": "users", "تگ مدیران": "admins",
            "تگ ویژه": "vip", "تگ فعال": "active", "تگ غیرفعال": "idle"}


def setup(core):
    router = Router()
    group = F.chat.type.in_({"group", "supergroup"})

    def today():
        return datetime.now(core.TEHRAN).date()

    async def activity(chat_id):
        """{user_id: (name, last active date)} from the day stats of this group."""
        rows = await core.db.run(
            "SELECT user_id, MAX(name), MAX(day) FROM daystats WHERE chat_id=? AND user_id>0 GROUP BY user_id",
            chat_id)
        return {uid: (name or "", datetime.strptime(day, "%Y-%m-%d").date()) for uid, name, day in rows}

    async def people(bot, chat_id, kind):
        """[(user_id, name)] for a tag kind."""
        seen = await activity(chat_id)
        cutoff = today() - timedelta(days=INACTIVE_DAYS)
        if kind == "users":
            picked = {u: n for u, (n, _) in seen.items()}
        elif kind == "active":
            picked = {u: n for u, (n, d) in seen.items() if d >= cutoff}
        elif kind == "idle":
            picked = {u: n for u, (n, d) in seen.items() if d < cutoff}
        elif kind == "admins":
            picked = {a.user.id: a.user.full_name for a in await bot.get_chat_administrators(chat_id)
                      if not a.user.is_bot}
        else:  # vip: senior admins, deputies and owners
            cfg = await core.xget(chat_id)
            ids = set(cfg.get("seniors", [])) | set(cfg.get("deputies", [])) | set(cfg.get("owners", []))
            picked = {u: seen.get(u, ("",))[0] for u in ids}
        picked.pop(bot.id, None)
        return list(picked.items())

    async def panel_text(bot, chat_id):
        counts = {k: len(await people(bot, chat_id, k)) for k in LABELS}
        return notice("🏷", "سیستم تگ", [
            ("👥 کاربران", counts["users"]),
            ("🛡 مدیران", counts["admins"]),
            ("⭐ ویژه‌ها", counts["vip"]),
            (f"🔥 فعال ({INACTIVE_DAYS} روز اخیر)", counts["active"]),
            (f"💤 غیرفعال (بیش از {INACTIVE_DAYS} روز)", counts["idle"]),
        ]) + "\nگروه مورد نظر را انتخاب کن."

    def panel_markup():
        return kb([
            [btn("👥 کاربران", "tg:users", BLUE), btn("🛡 مدیران", "tg:admins", BLUE)],
            [btn("⭐ ویژه‌ها", "tg:vip", BLUE), btn("🔥 فعال‌ها", "tg:active", GREEN)],
            [btn("💤 غیرفعال‌ها", "tg:idle", RED)],
            [btn("✖ بستن", "tg:close", RED)],
        ])

    async def tag(bot, chat_id, kind, user):
        items = await people(bot, chat_id, kind)
        if not items:
            return await bot.send_message(chat_id, notice("🏷", f"تگ {LABELS[kind]}", [("👥 تعداد", "۰ نفر")]))
        capped = items[:MAX_TAGS]
        rows = [("👥 تعداد", f"{len(capped)} نفر")]
        if len(items) > MAX_TAGS:
            rows.append(("⚠️ محدودیت", f"فقط {MAX_TAGS} نفر اول"))
        await bot.send_message(chat_id, notice("🏷", f"تگ {LABELS[kind]}", rows))
        for i in range(0, len(capped), BATCH):
            line = " ".join(who(u, n or "کاربر") for u, n in capped[i:i + BATCH])
            await bot.send_message(chat_id, line)
            await asyncio.sleep(1)
        await bot.send_message(chat_id, notice("✅", "تگ انجام شد",
                                               actor_rows(user, core.TEHRAN, core.jalali)))

    @router.message(group, F.text == "تگ")
    async def open_panel(m: Message, bot):
        if not await core.sender_is_admin(m, bot):
            return
        await m.reply(await panel_text(bot, m.chat.id), reply_markup=panel_markup())

    @router.message(group, F.text.in_(set(COMMANDS)))
    async def direct(m: Message, bot):
        if not await core.sender_is_admin(m, bot):
            return
        await tag(bot, m.chat.id, COMMANDS[m.text], m.from_user)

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
        await c.answer("در حال تگ…")
        await tag(bot, chat_id, kind, c.from_user)

    return router
