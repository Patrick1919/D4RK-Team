"""D4RK Team - video-style panel, owner panel, extra locks"""
import asyncio, html, json, os, re, time
from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandStart
from aiogram.types import (CallbackQuery, ChatMemberUpdated, InlineKeyboardButton as B,
                           InlineKeyboardMarkup as K, Message)

OWNER_ID = int(os.getenv("OWNER_ID", "0"))
NAME = "D4RK Team"
SWEAR = [w for w in os.getenv("BAD_WORDS", "کیر,کص,جنده,کونی,مادرجنده").split(",") if w]


def extra_locks():
    origin = lambda m: getattr(m.forward_origin, "type", None)
    ents = lambda m: {e.type for e in (m.entities or m.caption_entities or [])}
    txt = lambda m: m.text or m.caption or ""
    return {
        "font": ("فونت", lambda m: ents(m) & {"bold", "italic", "underline", "strikethrough", "code", "pre"}
                 or re.search(r"[\U0001D400-\U0001D7FF]", txt(m))),
        "foreign": ("زبان خارجی", lambda m: re.search(r"[\u0400-\u04FF\u4E00-\u9FFF\u0900-\u097F\uAC00-\uD7AF]", txt(m))),
        "swear": ("فحش", lambda m: any(re.search(rf"\b{re.escape(w)}\b", txt(m)) for w in SWEAR)),
        "spoiler": ("اسپویلر", lambda m: "spoiler" in ents(m) or m.has_media_spoiler),
        "caption": ("کپشن", lambda m: m.caption),
        "premium": ("پرمیوم", lambda m: "custom_emoji" in ents(m)),
        "animsticker": ("استیکر متحرک", lambda m: m.sticker and (m.sticker.is_animated or m.sticker.is_video)),
        "fwdchannel": ("فوروارد کانال", lambda m: origin(m) == "channel"),
        "fwdhidden": ("فوروارد مخفی", lambda m: origin(m) == "hidden_user"),
        "fwduser": ("فوروارد کاربر", lambda m: origin(m) == "user"),
        "channelpost": ("پست کانال", lambda m: m.is_automatic_forward),
        "command": ("کامند", lambda m: "bot_command" in ents(m)),
        "buttons": ("دکمه در پیام", lambda m: m.reply_markup),
        "game": ("بازی تلگرام", lambda m: m.game),
        "paid": ("رسانه پولی", lambda m: m.paid_media),
        "livephoto": ("لایو فوتو", lambda m: getattr(m, "live_photo", None)),
        "rich": ("پیام غنی", lambda m: getattr(m, "rich_message", None)),
        "checklist": ("چک لیست", lambda m: getattr(m, "checklist", None)),
        "edittext": ("ویرایش متن", lambda m: m.edit_date and m.text),
        "editmedia": ("ویرایش رسانه", lambda m: m.edit_date and not m.text),
    }


def b(text, data, style=None):
    return B(text=text, callback_data=data, style=style)


def kb(*rows):
    return K(inline_keyboard=list(rows))


def main_menu():
    return kb([b("⚙️ تنظیمات", "q:set", "success"), b("👮 مدیریت", "q:manage", "success")],
              [b("📖 راهنما", "help", "danger"), b("🧑‍💻 پشتیبانی", "q:support", "danger")],
              [b("🔎 تنظیمات هوشمند", "v:g:1:0", "success")],
              [b("بستن پنل", "close", "danger")])


def settings_menu():
    return kb([b("🛡 قفل‌های اصلی", "p:main:0", "danger")], [b("🖼 قفل‌های رسانه", "p:media:0", "danger")],
              [b("🔧 حالت‌های قفل", "p:mode:0", "success")], [b("👥 حالت‌های گروه", "v:g:1:0", "success")],
              [b("بازگشت", "home")])


# label, store (x = extra cfg, m = more cfg2), key, step (0 = switch)
PAGES = {
    "1": [("ضد پورن", "m", "porn", 0), ("ضد خیانت", "m", "betray", 0), ("ضد تبچی", "m", "captcha", 0),
          ("ضد ممبر دزد", "m", "thief", 0), ("ضد سندر", "m", "sender", 0), ("سامانه پیامکی", "m", "sms", 0),
          ("بازی", "m", "games", 0), ("هوش مصنوعی", "m", "ai", 0), ("پیام رگباری (فلود)", "x", "flood", 1),
          ("پیام طولانی", "x", "long", 50), ("افزودن اجباری", "x", "add", 1)],
    "2": [("رسانه موقت (دقیقه)", "m", "temp", 1), ("متن موقت (دقیقه)", "m", "temptext", 1),
          ("لیمیت پیام روزانه", "m", "limit", 10), ("قفل ورود", "m", "joinlock", 0),
          ("حذف سرویس تلگرام", "m", "service", 0), ("گزارش حذف", "m", "dellog", 0),
          ("گزارش فعالیت", "m", "actlog", 0), ("قفل‌ها روی ویژه‌ها هم", "m", "vipstrict", 0)],
}
HINTS = {"welcome": ("خوشامدگویی", "بنویس: خوشامد متن {name}\nخداحافظی متن {name}"),
         "channel": ("عضویت اجباری", "بنویس: عضویت @channel\nخاموش: عضویت off"),
         "night": ("قفل خودکار", "بنویس: قفل خودکار 23 7"),
         "purge": ("پاکسازی", "بنویس: پاکسازی 100\nیا: پاکسازی کامل 500"),
         "words": ("فیلتر کلمات", "بنویس: فیلتر کلمه\nحذف فیلتر کلمه"),
         "vip": ("حالت ویژه", "روی کاربر ریپلای کن: ویژه"),
         "promote": ("ترفیع", "روی کاربر ریپلای کن: ترفیع یا عزل (فقط مالک گروه)")}


def setup(core):
    db, router = core.db, Router()
    core.ALL.update(extra_locks())
    core.MAIN.update(extra_locks())
    core.main_menu = main_menu
    tasks = set()

    async def page(chat_id, n):
        cfg = {"x": await core.xget(chat_id), "m": await core.mget(chat_id)}
        rows = []
        for i, (label, store, key, step) in enumerate(PAGES[n]):
            value = cfg[store].get(key, 0)
            if step:
                rows.append([b("➖", f"q:n:{n}:{i}:-1", "danger"),
                             b(f"{label}: {value or 'خاموش'}", "noop", "success" if value else None),
                             b("➕", f"q:n:{n}:{i}:1", "success")])
            else:
                rows.append([b(f"{label} {'✓' if value else '✗'}", f"q:n:{n}:{i}:0",
                               "success" if value else "danger")])
        hints = list(HINTS)[:4] if n == "1" else list(HINTS)[4:]
        rows += [[b(HINTS[h][0], f"q:h:{h}", "primary") for h in hints[i:i + 2]] for i in range(0, len(hints), 2)]
        rows.append([b("▷ بخش بعدی" if n == "1" else "◁ بخش قبلی", f"q:g:{'2' if n == '1' else '1'}", "danger")])
        rows.append([b("بازگشت", "home")])
        return kb(*rows)

    @router.callback_query(F.data.startswith("q:"))
    async def on_panel(c: CallbackQuery, bot: Bot):
        chat_id = c.message.chat.id
        if not await core.is_admin(bot, chat_id, c.from_user.id) or await core.get_locks(chat_id) is None:
            return await c.answer("فقط مدیرها", show_alert=True)
        parts = c.data.split(":")
        kind = parts[1]
        if kind == "h":
            return await c.answer(HINTS[parts[2]][1], show_alert=True)
        if kind == "set":
            markup = settings_menu()
        elif kind == "support":
            url = os.getenv("SUPPORT_URL")
            markup = kb(*([[B(text="پشتیبانی", url=url, style="danger")]] if url else []), [b("بازگشت", "home")])
        elif kind == "manage":
            admins = await bot.get_chat_administrators(chat_id)
            text = "\n".join(f"{'👑' if a.status == 'creator' else '•'} {a.user.full_name}" for a in admins)
            return await c.answer(text[:200], show_alert=True)
        elif kind == "g":
            markup = await page(chat_id, parts[2])
        else:
            n, i, delta = parts[2], int(parts[3]), int(parts[4])
            label, store, key, step = PAGES[n][i]
            get, put = (core.xget, core.xput) if store == "x" else (core.mget, core.mput)
            old = (await get(chat_id)).get(key, 0)
            value = max(0, old + delta * step) if step else not old
            if value != old:
                await put(chat_id, key, value)
            markup = await page(chat_id, n)
        try:
            await c.message.edit_reply_markup(reply_markup=markup)
        except TelegramAPIError:
            pass
        await c.answer()

    async def creator_dm(bot, chat_id, text):
        try:
            ids = {a.user.id for a in await bot.get_chat_administrators(chat_id) if a.status == "creator"}
            x = await core.xget(chat_id)
            ids |= set(x.get("owners", []))
            if (await core.mget(chat_id)).get("report_to") == "seniors":
                ids |= set(x.get("seniors", []))
            for user_id in ids:
                try:
                    await bot.send_message(user_id, text)
                except TelegramAPIError:
                    pass
        except TelegramAPIError:
            pass  # creator has not started the bot

    core.creator_dm = creator_dm

    async def middleware(handler, m: Message, data):
        if m.chat.type not in ("group", "supergroup") or await core.get_locks(m.chat.id) is None:
            return await handler(m, data)
        bot, cfg = data["bot"], await core.mget(m.chat.id)
        if OWNER_ID and os.getenv("SUBSCRIPTION") and (await core.xget(m.chat.id))["expire"] < time.time():
            return await handler(m, data)
        try:
            if m.new_chat_members and cfg.get("joinlock"):
                for u in m.new_chat_members:
                    await bot.ban_chat_member(m.chat.id, u.id)
                return await m.delete()
            if m.from_user and not m.sender_chat and not await core.sender_is_admin(m, bot):
                if cfg.get("limit"):
                    day = datetime.now(core.TEHRAN).strftime("%Y-%m-%d")
                    rows = await db.run("SELECT n FROM stats WHERE chat_id=? AND day=? AND user_id=?",
                                        m.chat.id, day, m.from_user.id)
                    if rows and rows[0][0] >= cfg["limit"]:
                        return await m.delete()
                if cfg.get("temptext") and m.text:
                    async def expire(msg=m, delay=cfg["temptext"] * 60):
                        await asyncio.sleep(delay)
                        try:
                            await msg.delete()
                        except TelegramAPIError:
                            pass
                    task = asyncio.create_task(expire())
                    tasks.add(task)
                    task.add_done_callback(tasks.discard)
        except TelegramAPIError as e:
            core.log.warning("panel guard: %s", e)
        return await handler(m, data)

    group = F.chat.type.in_({"group", "supergroup"})

    # ---------- private chat: start menu and owner panel ----------
    ABOUT = {
        "feat": "قفل‌های هوشمند، ضد اسپم و تبلیغ، ضد خیانت، خوشامد، عضویت و اد اجباری، آمار، بازی و نجوا",
        "team": f"تیم {NAME}: طراحی ربات‌های تلگرام با تمرکز روی امنیت و سرعت.",
        "why": "ربات آماده است: نصب سرور و آپدیت لازم نیست، فقط به گروهت اضافه‌اش کن.",
    }

    def start_menu():
        rows = [[b("◈ خرید ربات", "s:buy", "success")],
                [b("✦ درباره تیم", "s:team", "danger"), b("✦ امکانات ربات", "s:feat", "danger")],
                [b("⁉️ چرا ربات اشتراکی؟", "s:why", "danger")]]
        links = [B(text=t, url=os.getenv(k), style="danger")
                 for t, k in (("گروه ربات", "SUPPORT_URL"), ("کانال ربات", "CHANNEL_URL")) if os.getenv(k)]
        return kb(*rows, links)

    LINE = "▁" * 20
    WELCOME = (
        "» سلام <b>{name}</b> رفیق!\n\n\nدنبال یک مدیریت قدرتمند، بی‌رقابت و هوشمند برای گروهت می‌گردی؟\n"
        "من طراحی شدم تا امنیت گروهت رو تضمین کنم و تمام کارهای رو با بالاترین سرعت انجام بدم.\n" + LINE + "\n"
        "• <b>هوش مصنوعی پیشرفته ، پردازش و پاسخگو سریع</b>\n"
        "• <b>اپشن سیستم ضد اتک، ضد فیلتر و ضد ممبر دزد (TIG)</b>\n"
        "• <b>سیستم شناساگر دقیق رسانه 18+، مستهجن و پورن و مخدر</b>\n"
        "• <b>ضد خیانت کنترل دقیق دسترسی‌ها و جلوگیری از تخریب</b>\n"
        "• <b>شناسایی و پاکسازی آنی ربات‌های تبلیغ‌گر و مخرب</b>\n" + LINE + "\n"
        "<b>تمایز ها و قابلیت های منحصربه فرد:</b>\n\n✓ سرعت بی نظیر\n✓ ضد اتک و ضد فیلتر پیشرفته\n"
        "✓ تنظیم دسترسی دلخواه مقام داران\n✓ آمار دقیق روزانه از کاربران\n✓ ارسال دقیق تمامی گزارشات\n"
        "✓ انواع قفل‌های هوشمند\n✓ پاکسازی خودکار و پرسرعت\n✓ قابلیت اد اجباری، عضویت اجباری\n"
        "✓ خوش‌آمدگویی هوشمند متن پرمیومی\n✓ بدون تبلیغ\n" + LINE + "\n"
        f"<b>درباره تیم {NAME}:</b>\n\n• پشتیبانی حرفه‌ای و سریع\n• کدنویسی به‌روز و بهینه\n"
        "• تضمین امنیت کامل گروه\n• امنیت شما، تخصص ماست\n" + LINE + "\n"
        "امنیت، سرعت و نظم؛ همین حالا ربات را فعال کنید و از قدرت آن لذت ببرید.\n\n"
        "✦ اصالت، الگوساز است و برتری، معماریِ ما.\n\n【 <b>Coded By D4RK Team</b> 】")

    @router.message(CommandStart(), F.chat.type == "private")
    async def start(m: Message):
        await m.answer(WELCOME.replace("{name}", html.escape(m.from_user.first_name)), reply_markup=start_menu())

    @router.callback_query(F.data.startswith("s:"))
    async def start_buttons(c: CallbackQuery):
        key = c.data[2:]
        if key == "home":
            await c.message.edit_text(f"<b>{NAME}</b>", reply_markup=start_menu())
        else:
            rows = [[b("بازگشت", "s:home")]]
            if key == "buy" and OWNER_ID:
                rows.insert(0, [B(text="ارتباط مستقیم", url=f"tg://user?id={OWNER_ID}", style="success")])
            await c.message.edit_text(ABOUT.get(key, "برای خرید با سازنده در ارتباط باش."), reply_markup=kb(*rows))
        await c.answer()

    async def groups_menu():
        rows = []
        for (chat_id,) in (await db.run("SELECT chat_id FROM groups ORDER BY chat_id"))[:40]:
            left = max(0, int(((await core.xget(chat_id))["expire"] - time.time()) / 86400))
            rows.append([b(f"{chat_id} ({left} روز)", f"o:info:{chat_id}", "primary"),
                         b("+30", f"o:add:{chat_id}", "success"), b("خروج", f"o:ask:{chat_id}", "danger")])
        rows.append([b("🔄 آمار", "o:stats", "success")])
        return kb(*rows)

    @router.message(Command("panel"), F.chat.type == "private", F.from_user.id == OWNER_ID)
    async def owner(m: Message):
        await m.answer("👑 پنل مالک\nپیام همگانی: <code>همگانی متن</code>", reply_markup=await groups_menu())

    @router.message(F.chat.type == "private", F.from_user.id == OWNER_ID, F.text.startswith("همگانی "))
    async def broadcast(m: Message, bot: Bot):
        sent = 0
        for (chat_id,) in await db.run("SELECT chat_id FROM groups"):
            try:
                await bot.send_message(chat_id, html.escape(m.text[7:]))
                sent += 1
            except TelegramAPIError:
                pass
            await asyncio.sleep(0.1)
        await m.answer(f"به {sent} گروه ارسال شد.")

    @router.callback_query(F.data.startswith("o:"))
    async def owner_buttons(c: CallbackQuery, bot: Bot):
        if c.from_user.id != OWNER_ID:
            return await c.answer("فقط مالک")
        _, action, *rest = c.data.split(":")
        if action == "stats":
            groups = (await db.run("SELECT COUNT(*) FROM groups"))[0][0]
            msgs = (await db.run("SELECT COALESCE(SUM(n),0) FROM stats"))[0][0]
            return await c.answer(f"گروه‌ها: {groups}\nپیام‌ها: {msgs}", show_alert=True)
        chat_id = int(rest[0])
        if action == "info":
            try:
                return await c.answer((await bot.get_chat(chat_id)).title, show_alert=True)
            except TelegramAPIError:
                return await c.answer("در دسترس نیست", show_alert=True)
        if action == "ask":
            await c.message.edit_reply_markup(reply_markup=kb(
                [b("بله، خارج شو", f"o:leave:{chat_id}", "danger")], [b("انصراف", "o:back:0")]))
            return await c.answer()
        if action == "add":
            expire = max(time.time(), (await core.xget(chat_id))["expire"])
            await core.xput(chat_id, "expire", int(expire) + 30 * 86400)
        if action == "leave":
            try:
                await bot.leave_chat(chat_id)
            except TelegramAPIError:
                pass
            await db.run("DELETE FROM groups WHERE chat_id=?", chat_id)
            core.cache.pop(chat_id, None)
        await c.message.edit_reply_markup(reply_markup=await groups_menu())
        await c.answer("انجام شد")

    @router.chat_member()
    async def activity(ev: ChatMemberUpdated, bot: Bot):
        if (await core.mget(ev.chat.id)).get("actlog", True) and ev.from_user.id != ev.new_chat_member.user.id:
            await creator_dm(bot, ev.chat.id, html.escape(
                f"{ev.from_user.full_name} → {ev.new_chat_member.user.full_name}: {ev.new_chat_member.status}"))
        from aiogram.dispatcher.event.bases import SkipHandler
        raise SkipHandler  # let anti-betrayal see the event too

    return router, middleware
