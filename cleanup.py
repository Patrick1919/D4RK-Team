"""D4RK Team - every kind of cleanup, and auto-removal of the bot's own messages.
Telegram only lets a bot delete messages newer than 48 hours that it has seen itself."""
import asyncio, re, time

from aiogram import Bot, F, Router
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramAPIError
from aiogram.methods import (SendAnimation, SendDice, SendDocument, SendMessage, SendPhoto, SendRichMessage, SendSticker,
                             SendVideo, SendVoice)
from aiogram.types import CallbackQuery, ChatPermissions, Message

import rich
from rich import details, p, table
from ui import GREEN, RED, back, btn, fa, kb, notice, switch, title

KEEP = 48 * 3600
# key -> label; the keys are what gets stored per message
KINDS = {"text": "متن", "photo": "عکس", "video": "فیلم", "gif": "گیف", "sticker": "استیکر", "voice": "ویس",
         "music": "موزیک", "file": "فایل", "videonote": "فیلم سلفی", "poll": "نظرسنجی", "location": "لوکیشن",
         "contact": "مخاطب", "link": "لینک", "forward": "فوروارد", "service": "پیام سرویس",
         "bot": "پیام ربات‌ها", "self": "پیام‌های خودم"}
MEDIA_KINDS = ["photo", "video", "gif", "sticker", "voice", "music", "file", "videonote"]
COUNTS = [10, 50, 100, 500]
SELF_TIMES = {0: "غیرفعال ✗", 10: "۱۰ ثانیه", 30: "۳۰ ثانیه", 60: "۱ دقیقه", 300: "۵ دقیقه",
              1800: "۳۰ دقیقه", 3600: "۱ ساعت"}
AUTO_TIMES = {0: "غیرفعال ✗", 3: "هر ۳ ساعت", 6: "هر ۶ ساعت", 12: "هر ۱۲ ساعت", 24: "هر ۲۴ ساعت"}
# list key -> (label, where it lives)
LISTS = {"muted": "لیست سکوت", "banned": "لیست مسدود", "warns": "اخطارها", "vip": "اعضای ویژه",
         "mods": "مدیران ربات", "deputies": "معاونین", "owners": "مالکین", "words": "کلمات فیلتر",
         "banwords": "کلمات ممنوعه", "free_join": "معاف جوین", "free_add": "معاف اد",
         "nrip_list": "لیست نریپ", "white": "تگ سفید"}
MEMBERS = {"deleted": "دیلیت اکانت‌ها", "fake": "فیک‌ها (بدون عکس و یوزرنیم)", "week": "بازدید یک هفته پیش",
           "month": "بازدید یک ماه پیش", "bots": "ربات‌ها"}


def kinds_of(m):
    found = [k for k, v in (("photo", m.photo), ("video", m.video), ("gif", m.animation), ("sticker", m.sticker),
                            ("voice", m.voice), ("music", m.audio), ("videonote", m.video_note), ("poll", m.poll),
                            ("location", m.location), ("contact", m.contact),
                            ("file", m.document and not m.animation), ("forward", m.forward_origin)) if v]
    if m.text:
        found.append("text")
    entity = {e.type for e in (m.entities or m.caption_entities or [])}
    if entity & {"url", "text_link"} or re.search(r"(https?://|t\.me/)", m.text or m.caption or "", re.I):
        found.append("link")
    if (m.new_chat_members or m.left_chat_member or m.pinned_message or m.new_chat_title or m.new_chat_photo
            or m.video_chat_started or m.video_chat_ended):
        found.append("service")
    if m.from_user and m.from_user.is_bot and not m.sender_chat:
        found.append("bot")
    return found


def setup(core):
    router, db = Router(), core.db
    tasks, stop, running = set(), set(), set()

    def spawn(coro):
        task = asyncio.create_task(coro)
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    async def remember(chat_id, msg_id, user_id, kinds):
        await db.run("INSERT OR REPLACE INTO msglog VALUES(?,?,?,?,?)", chat_id, msg_id, user_id,
                     f" {' '.join(kinds)} ", int(time.time()))

    async def log_message(handler, m: Message, data):
        if m.chat.type in ("group", "supergroup") and await core.get_locks(m.chat.id) is not None:
            await remember(m.chat.id, m.message_id, m.from_user.id if m.from_user else 0, kinds_of(m))
        return await handler(m, data)

    async def later_delete(bot, chat_id, msg_id, seconds):
        await asyncio.sleep(seconds)
        try:
            await bot.delete_message(chat_id, msg_id)
        except TelegramAPIError:
            pass
        await db.run("DELETE FROM msglog WHERE chat_id=? AND msg_id=?", chat_id, msg_id)

    class OwnMessages(BaseRequestMiddleware):
        """Logs what the bot posts in groups and removes it after the chosen delay."""
        async def __call__(self, make, bot, method):
            result = await make(bot, method)
            if isinstance(method, (SendMessage, SendPhoto, SendDice, SendVideo, SendVoice, SendDocument,
                                   SendSticker, SendAnimation, SendRichMessage)) and isinstance(method.chat_id, int) \
                    and method.chat_id < 0 and await core.get_locks(method.chat_id) is not None:
                await remember(method.chat_id, result.message_id, bot.id, ["self", "bot"])
                seconds = (await core.mget(method.chat_id)).get("selfdel", 0)
                # open panels and games keep their buttons; they close themselves
                if seconds and not method.reply_markup:
                    spawn(later_delete(bot, method.chat_id, result.message_id, seconds))
            return result

    async def select(chat_id, kind=None, limit=None, user_id=None):
        sql, args = "SELECT msg_id FROM msglog WHERE chat_id=? AND ts>?", [chat_id, int(time.time()) - KEEP]
        if kind == "media":
            sql += " AND (" + " OR ".join(["kinds LIKE ?"] * len(MEDIA_KINDS)) + ")"
            args += [f"% {k} %" for k in MEDIA_KINDS]
        elif kind:
            sql += " AND kinds LIKE ?"
            args.append(f"% {kind} %")
        if user_id:
            sql += " AND user_id=?"
            args.append(user_id)
        sql += " ORDER BY msg_id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        return [r[0] for r in await db.run(sql, *args)]

    async def purge(bot, chat_id, kind=None, limit=None, user_id=None):
        ids, done = await select(chat_id, kind, limit, user_id), 0
        running.add(chat_id)
        stop.discard(chat_id)
        try:
            for i in range(0, len(ids), 100):
                if chat_id in stop:
                    break
                part = ids[i:i + 100]
                try:
                    await bot.delete_messages(chat_id, part)
                    done += len(part)
                except TelegramAPIError as e:
                    core.log.warning("purge %s: %s", chat_id, e)
                await db.run(f"DELETE FROM msglog WHERE chat_id=? AND msg_id IN ({','.join('?' * len(part))})",
                             chat_id, *part)
        finally:
            running.discard(chat_id)
        return done

    def cancel(chat_id):
        was = chat_id in running
        stop.add(chat_id)
        return was

    core.purge, core.cancel_purge = purge, cancel

    async def clear_list(bot, chat_id, key):
        """Returns how many entries were cleared."""
        if key == "warns":
            n = (await db.run("SELECT COUNT(*) FROM warns WHERE chat_id=?", chat_id))[0][0]
            await db.run("DELETE FROM warns WHERE chat_id=?", chat_id)
            return n
        if key in ("banwords", "nrip_list"):
            old = (await core.mget(chat_id)).get(key) or []
            await core.mput(chat_id, key, {} if key == "nrip_list" else [])
            return len(old)
        ids = list((await core.xget(chat_id)).get(key, []))
        if key in ("muted", "banned"):
            done = 0
            permissions = (await bot.get_chat(chat_id)).permissions if key == "muted" else None
            for user_id in ids:
                try:
                    if key == "muted":
                        await bot.restrict_chat_member(chat_id, user_id, permissions or ChatPermissions(
                            can_send_messages=True))
                    else:
                        await bot.unban_chat_member(chat_id, user_id, only_if_banned=True)
                    done += 1
                except TelegramAPIError:
                    pass
                await asyncio.sleep(0.05)
        else:
            done = len(ids)
        await core.xput(chat_id, key, [])
        return done

    core.clear_list = clear_list

    async def clean_members(bot, chat_id, kind):
        """Listing members needs the MTProto helper account; returns (removed, error)."""
        if not core.helper_ready():
            return 0, ("این پاکسازی به «اکانت هلپر» نیاز داره چون تلگرام لیست اعضا را به ربات نمی‌دهد.\n"
                       "API_ID و API_HASH و HELPER_SESSION را در Render بگذار و هلپر را ادمین کن.")
        from telethon.tl.types import UserStatusLastMonth, UserStatusLastWeek, UserStatusOffline
        helper = await core.get_helper()
        removed, now = 0, time.time()
        stop.discard(chat_id)
        running.add(chat_id)
        try:
            async for u in helper.iter_participants(chat_id):
                if chat_id in stop or removed >= 200:  # stay clear of Telegram's flood limits
                    break
                status = u.status
                away = now - status.was_online.timestamp() if isinstance(status, UserStatusOffline) else 0
                hit = {"deleted": u.deleted, "bots": u.bot and u.id != bot.id,
                       "fake": not u.bot and not u.username and not u.photo and not u.deleted,
                       "week": isinstance(status, (UserStatusLastWeek, UserStatusLastMonth)) or away > 7 * 86400,
                       "month": isinstance(status, UserStatusLastMonth) or away > 30 * 86400}[kind]
                if not hit or await core.is_admin(bot, chat_id, u.id):
                    continue
                try:
                    await bot.ban_chat_member(chat_id, u.id)
                    await bot.unban_chat_member(chat_id, u.id)
                    removed += 1
                except TelegramAPIError:
                    pass
                await asyncio.sleep(0.2)
        finally:
            running.discard(chat_id)
        return removed, None

    core.clean_members = clean_members

    # ---------- screens ----------
    async def report(chat_id):
        counts = []
        for key, label in KINDS.items():
            n = len(await select(chat_id, key))
            if n:
                counts.append([label, fa(n)])
        total = len(await select(chat_id))
        return (p("━━━━━━━━━━━━\n<b>پاکسازی</b>\n━━━━━━━━━━━━", "• نوع پاکسازی را انتخاب کنید .", f"پیام‌های قابل پاکسازی : {fa(total)} 🧹")
                + details("به تفکیک نوع 🗂", table(["نوع", "تعداد"], counts) if counts else p("چیزی نیست ."))
                + details("راهنمای دستورها 📖", table(["فارسی", "English"], [
                    ["پاکسازی 100", "clean 100"], ["پاکسازی همه", "clean all"], ["پاکسازی عکس", "clean photo"],
                    ["پاکسازی کاربر", "clean user"], ["لغو پاکسازی", "stopclean"]]))
                + details("محدودیت تلگرام ⚠️", p("فقط پیام‌های ۴۸ ساعت اخیر قابل حذف هستند .")))

    async def screen(chat_id, name):
        c = await core.mget(chat_id)
        if name == "main":
            return await report(chat_id), kb([
                [btn("• پاکسازی تعدادی پیام 🔢", "c:s:count", GREEN)],
                [btn("• پاکسازی بر اساس نوع 🗂", "c:s:kind", GREEN)],
                [btn("• پاکسازی کل پیام‌ها 🧹", "c:ask:all")],
                [btn("• پاکسازی لیست‌ها 📋", "c:s:list", GREEN)],
                [btn("• پاکسازی اعضا 👥", "c:s:member", GREEN)],
                [btn("• پیام‌های ربات 🤖", "c:s:self", GREEN)],
                [btn("• پاکسازی خودکار ⏱", "c:s:auto", GREEN)],
                [btn("• لغو پاکسازی ✗", "c:stop")], back("a:menu")])
        if name == "count":
            rows = [[btn(f"• {fa(n)} پیام", f"c:do:n:{n}", GREEN) for n in COUNTS[i:i + 2]] for i in (0, 2)]
            return title("تعدادی", "• عدد دلخواه : «پاکسازی 250»\n• پیام‌های یک نفر : روی پیامش ریپلای کن «پاکسازی کاربر»"), \
                kb(rows + [back("c:s:main")])
        if name == "kind":
            keys = list(KINDS)
            rows = [[btn(f"• {KINDS[k]}", f"c:do:k:{k}") for k in keys[i:i + 2]] for i in range(0, len(keys), 2)]
            rows.insert(0, [btn("• همه رسانه‌ها 🖼", "c:do:k:media", GREEN)])
            return title("بر اساس نوع"), kb(rows + [back("c:s:main")])
        if name == "list":
            keys = list(LISTS)
            rows = [[btn(f"• {LISTS[k]}", f"c:ask:l.{k}") for k in keys[i:i + 2]] for i in range(0, len(keys), 2)]
            return title("پاکسازی لیست‌ها", "• مخصوص مالک گروه ."), kb(rows + [back("c:s:main")])
        if name == "member":
            rows = [[btn(f"• {t}", f"c:ask:m.{k}")] for k, t in MEMBERS.items()]
            rows.append([btn("• آزادسازی محدود شده‌ها", "c:ask:l.muted", GREEN)])
            return title("پاکسازی اعضا", "• حذف اعضا به اکانت هلپر نیاز دارد ."), kb(rows + [back("c:s:main")])
        if name == "self":
            seconds = c.get("selfdel", 0)
            return title("پیام‌های ربات", "• پیام‌هایی که خودِ ربات در گروه می‌فرستد بعد از این زمان پاک می‌شوند "
                         "( پنل‌های باز و بازی‌ها مستثنا هستند ) ."), kb([
                [btn(f"• پاک شدن خودکار : {SELF_TIMES.get(seconds, f'{seconds} ثانیه')}", "c:cyc:selfdel",
                     GREEN if seconds else RED)],
                [btn("• پاک کردن پیام‌های ربات همین حالا", "c:do:k:self")],
                switch("گزارش پنل به پیوی مالک", c.get("panelreport", True), "c:t:panelreport"),
                back("c:s:main")])
        hours = c.get("autoclean", 0)
        return title("پاکسازی خودکار", "• پیام‌ها در بازه‌ی انتخابی خودکار پاک می‌شوند ."), kb([
            [btn(f"• پاکسازی کل : {AUTO_TIMES[hours]}", "c:cyc:autoclean", GREEN if hours else RED)],
            switch("فقط رسانه‌ها", c.get("automedia"), "c:t:automedia"),
            switch("حذف پیام‌های سرویس", c.get("service"), "c:t:service"),
            [btn("• رسانه موقت", "v:o:temp:0", GREEN), btn("• متن موقت", "v:o:temptext:0", GREEN)],
            back("c:s:main")])

    core.cleanup_screen = screen

    async def edit(c, name):
        text, markup = await screen(c.message.chat.id, name)
        await rich.edit(c, text if name == "main" else text.replace("\n", "<br>"), markup)

    @router.callback_query(F.data.startswith("c:"))
    async def click(c: CallbackQuery, bot: Bot):
        chat_id, uid, chat = c.message.chat.id, c.from_user.id, c.message.chat
        if not await core.is_admin(bot, chat_id, uid) or await core.get_locks(chat_id) is None:
            return await c.answer("فقط مدیرها", show_alert=True)
        _, act, *rest = c.data.split(":")
        if act == "s":
            await edit(c, rest[0])
            return await c.answer()
        if act == "stop":
            was = cancel(chat_id)
            return await c.answer("پاکسازی متوقف شد ." if was else "پاکسازی در حال اجرایی وجود ندارد .", show_alert=True)
        if not await core.allowed(bot, chat_id, uid, "purge"):
            return await c.answer("دسترسی پاکسازی گروه نداری.", show_alert=True)
        owner_only = (act in ("ask", "yes") and rest[0].startswith(("l.", "m."))) or act in ("t", "cyc")
        if owner_only and not await core.is_owner(bot, chat_id, uid):
            return await c.answer("◆ صرفا مالک گروه به این بخش دسترسی دارد !", show_alert=True)
        if act == "t":
            key = rest[0]
            current = (await core.mget(chat_id)).get(key, key == "panelreport")
            await core.mput(chat_id, key, not current)
            await edit(c, "self" if key == "panelreport" else "auto")
            return await c.answer()
        if act == "cyc":
            key = rest[0]
            order = list(SELF_TIMES if key == "selfdel" else AUTO_TIMES)
            current = (await core.mget(chat_id)).get(key, 0)
            value = order[(order.index(current) + 1) % len(order)] if current in order else 0
            await core.mput(chat_id, key, value)
            if key == "autoclean":
                await core.mput(chat_id, "autoclean_at", int(time.time()))
            await edit(c, "self" if key == "selfdel" else "auto")
            return await c.answer()
        if act == "ask":
            what = rest[0]
            label = "کل پیام‌ها" if what == "all" else LISTS.get(what[2:]) or MEMBERS[what[2:]]
            back_to = {"a": "main", "l": "list", "m": "member"}[what[0]]
            await rich.edit(c, title("تأیید پاکسازی", f"• «{label}» پاک شود ؟ این کار برگشت ندارد .").replace("\n", "<br>"),
                                      kb([[btn("✗ خیر", f"c:s:{back_to}"),
                                                        btn("✓ بله", f"c:yes:{what}", GREEN)]]))
            return await c.answer()
        await c.answer("در حال پاکسازی ...")
        if act == "do":
            how, value = rest
            done = await (purge(bot, chat_id, limit=int(value)) if how == "n" else purge(bot, chat_id, kind=value))
            label = f"{fa(value)} پیام آخر" if how == "n" else KINDS.get(value, "همه رسانه‌ها")
            back_to, result = ("count" if how == "n" else "kind"), f"{fa(done)} پیام پاک شد ."
        else:
            what = rest[0]
            if what == "all":
                done = await purge(bot, chat_id)
                label, back_to, result = "کل پیام‌ها", "main", f"{fa(done)} پیام پاک شد ."
            elif what[0] == "l":
                done = await clear_list(bot, chat_id, what[2:])
                label, back_to, result = LISTS[what[2:]], "list", f"{fa(done)} مورد پاک شد ."
            else:
                done, error = await clean_members(bot, chat_id, what[2:])
                label, back_to, result = MEMBERS[what[2:]], "member", error or f"{fa(done)} عضو حذف شد ."
        core.report(bot, chat, c.from_user, f"پاکسازی « {label} » انجام شد : {result}")
        await rich.edit(c, title("نتیجه پاکسازی", f"✓ {label}\n{result}").replace("\n", "<br>"),
                        kb([back(f"c:s:{back_to}")]))

    group = F.chat.type.in_({"group", "supergroup"})
    words = {v: k for k, v in KINDS.items()} | {"رسانه": "media", "رسانه‌ها": "media", "ربات": "bot"}
    pattern = rf"^پاکسازی(?: (\d{{1,4}}|همه|کاربر|{'|'.join(map(re.escape, sorted(words, key=len, reverse=True)))}))?$"

    @router.message(group, F.text.regexp(pattern).as_("match"))
    async def command(m: Message, bot: Bot, match: re.Match):
        if await core.get_locks(m.chat.id) is None or not await core.sender_is_admin(m, bot):
            return
        arg = match[1]
        if not arg:
            text, markup = await screen(m.chat.id, "main")
            return core.keep_open(await rich.send(bot, m.chat.id, text, markup, m.message_id))
        if arg == "کاربر":
            if not m.reply_to_message or not m.reply_to_message.from_user:
                return await m.reply("روی پیام کاربر ریپلای کن.")
            done = await purge(bot, m.chat.id, user_id=m.reply_to_message.from_user.id)
        elif arg == "همه":
            done = await purge(bot, m.chat.id)
        elif arg.isdigit():
            done = await purge(bot, m.chat.id, limit=int(arg) + 1) - 1  # the command itself
        else:
            done = await purge(bot, m.chat.id, kind=words[arg])
        await m.answer(notice("🧹", "پاکسازی انجام شد", [("تعداد پیام", fa(max(done, 0)))]))

    async def clock(bot):
        while True:
            await asyncio.sleep(60)
            try:
                await db.run("DELETE FROM msglog WHERE ts<?", int(time.time()) - KEEP)
                for (chat_id,) in await db.run("SELECT chat_id FROM groups"):
                    c = await core.mget(chat_id)
                    hours = c.get("autoclean", 0)
                    if hours and time.time() - c.get("autoclean_at", 0) >= hours * 3600:
                        await core.mput(chat_id, "autoclean_at", int(time.time()))
                        await purge(bot, chat_id, kind="media" if c.get("automedia") else None)
            except Exception:  # keep running through database or API hiccups
                core.log.exception("cleanup loop")

    async def init(bot):
        await db.run("CREATE TABLE IF NOT EXISTS msglog(chat_id INTEGER, msg_id INTEGER, user_id INTEGER, "
                     "kinds TEXT, ts INTEGER, PRIMARY KEY(chat_id, msg_id))")
        bot.session.middleware(OwnMessages())
        spawn(clock(bot))

    return router, log_message, init
