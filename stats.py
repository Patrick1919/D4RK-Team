"""D4RK Team - the statistics hub: rich tables, cleanup and whisper entries."""
import re
from datetime import date, datetime, timedelta

from aiogram import Bot, F, Router
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramAPIError
from aiogram.methods import BanChatMember, RestrictChatMember, UnbanChatMember
from aiogram.types import CallbackQuery, Message

import rich
from rich import details, p, table
from ui import GREEN, RED, btn, fa, kb, who

RESET = {7: "۷ روز", 30: "۳۰ روز", 0: "هرگز"}
MEDALS = ["🥇", "🥈", "🥉"]
# the two columns of the content table, right to left
CONTENT = [(("forward", "فوروارد"), ("msg", "پیام")), (("text", "متن"), ("reply", "پاسخ")),
           (("sticker", "استیکر"), ("file", "فایل")), (("music", "آهنگ"), ("asticker", "استیکر م")),
           (("video", "فیلم"), ("voice", "صدا")), (("photo", "عکس"), ("gif", "گیف")),
           (("emoji", "ایموجی"), ("videonote", "سلفی")), (("cemoji", "ایموجی م"), ("premium", "پرمیوم"))]
PEOPLE = [(("join", "جوین"), ("members", "اعضا")), (("kick", "اخراج"), ("add", "افزودن")),
          (("mute", "سکوت"), ("left", "لفت")), (("tabchi", "تبچی"), ("ban", "مسدود"))]
EMOJI_ONLY = re.compile(r"^(?:[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]\uFE0F?\u200D?|\s)+$")


def content_keys(m):
    keys = ["msg"]
    for key, hit in (("forward", m.forward_origin), ("reply", m.reply_to_message), ("text", m.text),
                     ("video", m.video), ("voice", m.voice), ("photo", m.photo), ("gif", m.animation),
                     ("videonote", m.video_note), ("music", m.audio), ("file", m.document and not m.animation),
                     ("premium", m.from_user and m.from_user.is_premium),
                     ("cemoji", any(e.type == "custom_emoji" for e in m.entities or m.caption_entities or [])),
                     ("emoji", m.text and EMOJI_ONLY.match(m.text))):
        if hit:
            keys.append(key)
    if m.sticker:
        keys.append("asticker" if m.sticker.is_animated or m.sticker.is_video else "sticker")
    return keys


def setup(core):
    router, db = Router(), core.db

    def today():
        return datetime.now(core.TEHRAN).strftime("%Y-%m-%d")

    async def count(chat_id, key, user_id=0, name="", by=1):
        await db.run("INSERT INTO daystats VALUES(?,?,?,?,?,?) ON CONFLICT(chat_id,day,user_id,key) "
                     "DO UPDATE SET n=n+excluded.n, name=excluded.name", chat_id, today(), user_id, name, key, by)

    core.count = count

    async def track(handler, m: Message, data):
        if m.chat.type in ("group", "supergroup") and await core.get_locks(m.chat.id) is not None and m.from_user:
            user = m.from_user
            if m.new_chat_members:
                for u in m.new_chat_members:
                    if u.id == user.id:
                        await count(m.chat.id, "join", u.id, u.full_name)
                    else:
                        await count(m.chat.id, "add", user.id, user.full_name)
            elif m.left_chat_member:
                await count(m.chat.id, "left", m.left_chat_member.id, m.left_chat_member.full_name)
            elif not m.sender_chat:
                for key in content_keys(m):
                    await count(m.chat.id, key, user.id, user.full_name)
        return await handler(m, data)

    class Moderation(BaseRequestMiddleware):
        async def __call__(self, make, bot, method):
            result = await make(bot, method)
            key = None
            if isinstance(method, BanChatMember):
                key = "ban"
            elif isinstance(method, RestrictChatMember) and method.permissions.can_send_messages is False:
                key = "mute"
            if key and isinstance(method.chat_id, int):
                await count(method.chat_id, key, method.user_id)
            # ban + unban without "only if banned" is how a member is removed but allowed back
            if isinstance(method, UnbanChatMember) and not method.only_if_banned and isinstance(method.chat_id, int):
                await count(method.chat_id, "kick", method.user_id)
                await count(method.chat_id, "ban", method.user_id, by=-1)
            return result

    # ---------- numbers ----------
    async def since(chat_id):
        """First day of the current counting period; "total" tables start there."""
        c = await core.mget(chat_id)
        period, start = c.get("statreset", 7), c.get("statfrom")
        if not period:
            return "0000-00-00"
        if not start:
            start = today()
            await core.mput(chat_id, "statfrom", start)
        passed = (date.fromisoformat(today()) - date.fromisoformat(start)).days
        return (date.fromisoformat(start) + timedelta(days=passed // period * period)).isoformat()

    async def top(chat_id, key, first, limit=10):
        return await db.run("SELECT MAX(name), SUM(n), user_id FROM daystats WHERE chat_id=? AND key=? "
                            "AND day>=? AND user_id!=0 GROUP BY user_id ORDER BY SUM(n) DESC LIMIT ?",
                            chat_id, key, first, limit)

    async def totals(chat_id, first):
        rows = await db.run("SELECT key, SUM(n) FROM daystats WHERE chat_id=? AND day>=? GROUP BY key",
                            chat_id, first)
        return {k: int(n) for k, n in rows}

    def ranking(rows, what="تعداد پیام"):
        if not rows:
            return p("✵ هنوز آماری ثبت نشده است .")
        return table(["کاربر", what, "رتبه"],
                     [[who(uid, name), fa(n), MEDALS[i] if i < 3 else fa(i + 1)]
                      for i, (name, n, uid) in enumerate(rows)])

    def pairs(spec, numbers, label):
        return table([label, "تعداد", label, "تعداد"],
                     [[a[1], fa(numbers.get(a[0], 0)), b[1], fa(numbers.get(b[0], 0))] for a, b in spec])

    async def staff(bot, chat_id):
        x = await core.xget(chat_id)
        try:
            admins = await bot.get_chat_administrators(chat_id)
        except TelegramAPIError:
            admins = []
        creators = {a.user.id for a in admins if a.status == "creator"}
        owners = creators | set(x.get("owners", []))
        deputies = set(x.get("deputies", [])) | set(x.get("seniors", []))
        mods = ({a.user.id for a in admins if not a.user.is_bot} | set(x.get("mods", []))) - owners - deputies
        return owners, deputies, mods, set(x.get("vip", []))

    def header():
        now = datetime.now(core.TEHRAN)
        y, m, d = core.jalali(now)
        return p(f"ساعت : {fa(now.strftime('%H:%M:%S'))} ⏰", f"تاریخ : {fa(f'{y}/{m:02}/{d:02}')} 📅")

    async def ranks_table(bot, chat_id):
        owners, deputies, mods, vip = await staff(bot, chat_id)
        return table(["مقام کاربر", "تعداد"], [["مالک اصلی 🥷", fa(len(owners))], ["معاون 👨‍💻", fa(len(deputies))],
                                               ["مدیر 🧑‍💻", fa(len(mods))], ["ویژه 👮", fa(len(vip))]])

    async def people_table(bot, chat_id, numbers):
        try:
            members = await bot.get_chat_member_count(chat_id)
        except TelegramAPIError:
            members = 0
        return pairs(PEOPLE, numbers | {"members": members}, "آیتم")

    async def overview(bot, chat_id):
        day, first = today(), await since(chat_id)
        numbers = await totals(chat_id, day)
        return (p("آمار امروز گروه به شرح زیر می باشد : 📊") + header() + p("افراد برتر پیام امروز 🏆")
                + ranking(await top(chat_id, "msg", day, 5))
                + details("افراد برتر پیام کل 💎", ranking(await top(chat_id, "msg", first)))
                + details("افراد برتر افزودن امروز ➕", ranking(await top(chat_id, "add", day), "تعداد اد"))
                + details("اطلاعات مقامات گروه 🗄", await ranks_table(bot, chat_id))
                + details("آمار امروز نفرات 📈", await people_table(bot, chat_id, numbers))
                + details("آمار امروز محتوا 🥧", pairs(CONTENT, numbers, "نوع محتوا"))
                + "<footer>━━━━━ • D4RK Bot • ━━━━━</footer>")

    more_button = lambda: kb([[btn("▤ آمار بیشتر", "a:menu")]])

    async def menu(chat_id):
        period = (await core.mget(chat_id)).get("statreset", 7)
        rows = [[btn(f"• {t} •", f"a:{k}", None if i % 2 == 0 else RED)] for i, (k, t) in enumerate(
            [("total", "آمار کل"), ("today", "آمار امروز"), ("toptoday", "برترین امروز"), ("topall", "برترین کل"),
             ("mgrall", "آمار کل مدیران"), ("mgrtoday", "آمار امروز مدیران"), ("addall", "آمار کل اد"),
             ("addtoday", "آمار امروز اد")])]
        rows += [[btn("• نجوا 🤫 •", "a:whisper", GREEN), btn("• پاکسازی 🧹 •", "c:s:main", GREEN)],
                 [btn(f"• ریست آمار : {RESET.get(period, period)} •", "a:reset", None)],
                 [btn("→ بازگشت", "z:s:main", None)]]
        return p("• بخش مورد نظر را انتخاب نمائید :", "━━━━ آمار بیشتر ━━━━"), kb(rows)

    async def whisper_screen(bot, chat_id):
        on = (await core.mget(chat_id)).get("whisper", True)
        username = (await bot.me()).username
        body = (p("━━•── نجوا ──•━━", "✵ پیامی که فقط گیرنده و خودت می‌توانید بخوانید .")
                + table(["وضعیت", "حالت"], [["نجوا در گروه", "فعال ✓" if on else "غیرفعال ✗"]])
                + details("روش ارسال ✉️", p("در کادر پیام بنویس :",
                                            f"<code>@{username} متن پیام @گیرنده</code>",
                                            "یا روی پیام کاربر ریپلای کن و بنویس «نجوا» ."), open=True)
                + details("نکته‌ها 💡", p("متن حداکثر ۱۹۰ کاراکتر است .",
                                         "بعد از خوانده شدن، زیر پیام «خوانده شد» می‌آید .")))
        return body, kb([
            [btn("• نوشتن نجوا ✉️", style=GREEN, switch_inline_query_current_chat="")],
            [btn(f"• نجوا گروه : {'فعال ✓' if on else 'غیرفعال ✗'}", "a:wtoggle", GREEN if on else RED)],
            [btn("→ بازگشت", "a:menu", None)]])

    async def page(bot, chat_id, name):
        day, first = today(), await since(chat_id)
        back = kb([[btn("→ بازگشت", "a:menu", None)]])
        head = lambda title: p(f"━━•── {title} ──•━━") + header()
        if name in ("total", "today"):
            start = first if name == "total" else day
            numbers = await totals(chat_id, start)
            title = "آمار کل" if name == "total" else "آمار امروز"
            return (head(title) + details("آمار نفرات 📈", await people_table(bot, chat_id, numbers), True)
                    + details("آمار محتوا 🥧", pairs(CONTENT, numbers, "نوع محتوا"), True)
                    + details("مقامات گروه 🗄", await ranks_table(bot, chat_id))), back
        if name in ("toptoday", "topall"):
            start = day if name == "toptoday" else first
            return (head("برترین امروز" if name == "toptoday" else "برترین کل")
                    + details("پیام 💬", ranking(await top(chat_id, "msg", start)), True)
                    + details("استیکر 🎭", ranking(await top(chat_id, "sticker", start), "تعداد"))
                    + details("عکس 🖼", ranking(await top(chat_id, "photo", start), "تعداد"))
                    + details("ویس 🎙", ranking(await top(chat_id, "voice", start), "تعداد"))
                    + details("افزودن ➕", ranking(await top(chat_id, "add", start), "تعداد اد"))), back
        if name in ("mgrall", "mgrtoday"):
            start = day if name == "mgrtoday" else first
            owners, deputies, mods, _ = await staff(bot, chat_id)
            rows = [r for r in await top(chat_id, "msg", start, 200) if r[2] in owners | deputies | mods]
            return head("آمار امروز مدیران" if name == "mgrtoday" else "آمار کل مدیران") + ranking(rows[:20]), back
        start = day if name == "addtoday" else first
        return (head("آمار امروز اد" if name == "addtoday" else "آمار کل اد")
                + ranking(await top(chat_id, "add", start, 20), "تعداد اد")), back

    group = F.chat.type.in_({"group", "supergroup"})

    @router.message(group, F.text.regexp(r"^(آمار|امار|آمار کل|امار کل)$"))
    async def command(m: Message, bot: Bot):
        if await core.get_locks(m.chat.id) is None or not m.from_user:
            return
        total = m.text.endswith("کل")
        if total:
            if not await core.sender_is_admin(m, bot):
                return
            body, markup = await menu(m.chat.id)
        else:
            body = await overview(bot, m.chat.id)
            markup = more_button() if await core.sender_is_admin(m, bot) else None
        sent = await rich.send(bot, m.chat.id, body, markup, m.message_id)
        if total:
            core.keep_open(sent)

    @router.message(group, F.text == "نجوا")
    async def whisper(m: Message, bot: Bot):
        if await core.get_locks(m.chat.id) is None or not (await core.mget(m.chat.id)).get("whisper", True):
            return
        reply = m.reply_to_message
        if reply and reply.from_user and reply.from_user.username:
            return await m.reply(f"• نجوا برای {who(reply.from_user.id, reply.from_user.first_name)} :", reply_markup=kb([
                [btn("• نوشتن نجوا ✉️", style=GREEN,
                     switch_inline_query_current_chat=f"پیام @{reply.from_user.username}")]]))
        body, markup = await whisper_screen(bot, m.chat.id)
        if not await core.sender_is_admin(m, bot):  # members get the guide, not the switches
            markup = kb(markup.inline_keyboard[:1])
        await rich.send(bot, m.chat.id, body, markup, m.message_id)

    @router.callback_query(F.data.startswith("a:"))
    async def click(c: CallbackQuery, bot: Bot):
        chat_id = c.message.chat.id
        if not await core.is_admin(bot, chat_id, c.from_user.id) or await core.get_locks(chat_id) is None:
            return await c.answer("فقط مدیرها", show_alert=True)
        name = c.data[2:]
        if name in ("reset", "wtoggle") and not await core.allowed(bot, chat_id, c.from_user.id, "panel"):
            return await c.answer("تغییر تنظیمات فقط برای مالک گروه فعاله.", show_alert=True)
        if name == "reset":
            order, now = list(RESET), (await core.mget(chat_id)).get("statreset", 7)
            await core.mput(chat_id, "statreset", order[(order.index(now) + 1) % len(order)] if now in order else 7)
            await core.mput(chat_id, "statfrom", today())
            name = "menu"
        if name == "wtoggle":
            await core.mput(chat_id, "whisper", not (await core.mget(chat_id)).get("whisper", True))
            name = "whisper"
        if name == "menu":
            body, markup = await menu(chat_id)
        elif name == "whisper":
            body, markup = await whisper_screen(bot, chat_id)
        else:
            body, markup = await page(bot, chat_id, name)
        await rich.edit(c, body, markup)
        await c.answer()

    async def init(bot):
        await db.run("CREATE TABLE IF NOT EXISTS daystats(chat_id INTEGER, day TEXT, user_id INTEGER, "
                     "name TEXT, key TEXT, n INTEGER, PRIMARY KEY(chat_id, day, user_id, key))")
        bot.session.middleware(Moderation())

    return router, track, init
