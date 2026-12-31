"""D4RK Team - the bot owner's panel, group subscriptions and premium emoji."""
import asyncio, json, os, re, secrets, time
from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, ChatMemberUpdated, InlineKeyboardMarkup, InputRichMessage, Message

import rich
from rich import details, esc, p, table
from ui import GREEN, RED, btn, fa, kb, who

OWNER_ID = int(os.getenv("OWNER_ID", "0"))
TRIALS = [0, 1, 3, 7, 30]
DAY = 86400


def setup(core):
    router, db = Router(), core.db
    conf, waiting, tasks = {}, {}, set()

    async def load():
        conf.clear()
        conf.update({k: json.loads(v) for k, v in await db.run("SELECT k, v FROM botcfg")})

    async def save(key, value):
        conf[key] = value
        await db.run("INSERT INTO botcfg VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                     key, json.dumps(value, ensure_ascii=False))

    def subscription():
        return bool(OWNER_ID) and conf.get("subscription", bool(os.getenv("SUBSCRIPTION")))

    async def expired(chat_id):
        return subscription() and (await core.xget(chat_id))["expire"] < time.time()

    core.subscription, core.expired = subscription, expired

    async def charge(chat_id, days):
        start = max(time.time(), (await core.xget(chat_id))["expire"])
        end = int(start) + days * DAY if days else 0
        await core.xput(chat_id, "expire", end)
        return end

    async def remaining(chat_id):
        left = int((await core.xget(chat_id))["expire"] - time.time())
        if left <= 0:
            return "تمام شده" if subscription() else "نامحدود"
        return f"{fa(left // DAY)} روز و {fa(left % DAY // 3600)} ساعت"

    def stamp(ts):
        if not ts:
            return "-"
        y, m, d = core.jalali(datetime.fromtimestamp(ts, core.TEHRAN))
        return fa(f"{y}/{m:02}/{d:02}")

    async def title_of(bot, chat_id):
        try:
            return (await bot.get_chat(chat_id)).title or str(chat_id)
        except TelegramAPIError:
            return str(chat_id)

    async def card(chat_id):
        end = (await core.xget(chat_id))["expire"]
        return (p("━━•── اعتبار گروه ──•━━")
                + table(["مورد", "مقدار"], [["اعتبار باقی‌مانده", await remaining(chat_id)],
                                            ["پایان اعتبار", stamp(end)], ["آیدی گروه", f"<code>{chat_id}</code>"]])
                + details("روش تمدید 💳", p("کد شارژ را از مالک ربات بگیرید و در گروه بنویسید :",
                                            "<code>فعالسازی CODE</code>   |   <code>activate CODE</code>"), True))

    def support_row():
        url = os.getenv("SUPPORT_URL") or (f"tg://user?id={OWNER_ID}" if OWNER_ID else None)
        return [[btn("• تمدید اعتبار 💳", style=GREEN, url=url)]] if url and url.startswith("http") else []

    group = F.chat.type.in_({"group", "supergroup"})

    # ---------- charging inside the group ----------
    @router.message(group, F.text.regexp(r"^شارژ (\d{1,4})$").as_("match"))
    async def group_charge(m: Message, bot: Bot, match: re.Match):
        if not m.from_user or m.from_user.id != OWNER_ID or await core.get_locks(m.chat.id) is None:
            return
        end = await charge(m.chat.id, int(match[1]))
        await m.reply(f"✓ گروه شارژ شد .\n• مدت : {fa(match[1])} روز\n• اعتبار : {await remaining(m.chat.id)}\n"
                      f"• پایان : {stamp(end)}")

    @router.message(group, F.text == "اعتبار")
    async def credit(m: Message, bot: Bot):
        if await core.get_locks(m.chat.id) is not None and await core.sender_is_admin(m, bot):
            await rich.send(bot, m.chat.id, await card(m.chat.id), kb(support_row()) if support_row() else None,
                            m.message_id)

    @router.message(group, F.text.regexp(r"(?i)^فعالسازی ([A-Z0-9-]{6,20})$").as_("match"))
    async def redeem(m: Message, bot: Bot, match: re.Match):
        if await core.get_locks(m.chat.id) is None or not await core.sender_is_admin(m, bot):
            return
        code = match[1].upper()
        rows = await db.run("SELECT days FROM codes WHERE code=? AND used_by=0", code)
        if not rows:
            return await m.reply("✗ کد نامعتبر است یا قبلا استفاده شده .")
        # claim it first: two groups sending the same code must not both be charged
        claimed = await db.run("UPDATE codes SET used_by=?, used_at=? WHERE code=? AND used_by=0 RETURNING days",
                               m.chat.id, int(time.time()), code)
        if not claimed:
            return await m.reply("✗ کد نامعتبر است یا قبلا استفاده شده .")
        end = await charge(m.chat.id, rows[0][0])
        await m.reply(f"✓ کد فعال شد .\n• مدت : {fa(rows[0][0])} روز\n• پایان اعتبار : {stamp(end)}")
        if OWNER_ID:
            try:
                await bot.send_message(OWNER_ID, f"💳 کد {code} در «{esc(m.chat.title or m.chat.id)}» فعال شد .")
            except TelegramAPIError:
                pass

    # ---------- being added to a group ----------
    @router.my_chat_member(F.chat.type.in_({"group", "supergroup"}))
    async def added(ev: ChatMemberUpdated, bot: Bot):
        before, after = ev.old_chat_member.status, ev.new_chat_member.status
        if after in ("left", "kicked") or before == "administrator":
            return
        core.admin_cache.pop(ev.chat.id, None)
        try:
            if after == "administrator":
                await bot.send_message(ev.chat.id, "• ربات ادمین شد ✓\n• برای نصب بنویسید : «نصب» یا install")
            elif before in ("left", "kicked"):
                await bot.send_message(ev.chat.id, "• سلام 👋\n• ابتدا ربات را با دسترسی «حذف پیام» و «محدود کردن کاربر» "
                                                   "ادمین کنید و بعد بنویسید : «نصب»")
                if OWNER_ID:
                    await bot.send_message(OWNER_ID, f"➕ ربات به گروه «{esc(ev.chat.title)}» اضافه شد "
                                                     f"توسط {who(ev.from_user.id, ev.from_user.first_name)}")
        except TelegramAPIError:
            pass

    async def on_install(m, bot):
        """Trial days on the very first install; returns the line to show."""
        x = await core.xget(m.chat.id)
        days = conf.get("trialdays", 3)
        if subscription() and not x.get("trialled") and x["expire"] < time.time() and days:
            await charge(m.chat.id, days)
            await core.xput(m.chat.id, "trialled", True)
            return f"• اعتبار هدیه : {fa(days)} روز"
        return f"• اعتبار : {await remaining(m.chat.id)}"

    core.on_install = on_install

    # ---------- private panel ----------
    private = F.chat.type == "private"
    mine = F.from_user.id == OWNER_ID

    async def home(bot):
        chats = [r[0] for r in await db.run("SELECT chat_id FROM groups")]
        ends = [(await core.xget(c))["expire"] for c in chats]
        active = sum(e > time.time() for e in ends)
        today = datetime.now(core.TEHRAN).strftime("%Y-%m-%d")
        msgs = (await db.run("SELECT COALESCE(SUM(n),0) FROM stats WHERE day=?", today))[0][0]
        total = (await db.run("SELECT COALESCE(SUM(n),0) FROM stats"))[0][0]
        unused = (await db.run("SELECT COUNT(*) FROM codes WHERE used_by=0"))[0][0]
        helper = "وصل ✓" if core.helper_ready() else "تنظیم نشده ✗"
        body = (p("👑 ━━•── پنل مالک ربات ──•━━")
                + table(["مورد", "مقدار"], [["گروه‌ها", fa(len(chats))], ["شارژ فعال", fa(active)],
                                            ["بدون اعتبار", fa(len(chats) - active)], ["پیام امروز", fa(msgs)],
                                            ["کل پیام‌ها", fa(total)], ["کد شارژ استفاده نشده", fa(unused)]])
                + details("وضعیت سرویس‌ها ⚙️", table(["سرویس", "وضعیت"], [
                    ["سیستم اشتراک", "روشن ✓" if subscription() else "خاموش ✗"],
                    ["دیتابیس ماندگار", "وصل ✓" if os.getenv("TURSO_URL") else "تنظیم نشده ✗"],
                    ["اکانت هلپر", helper],
                    ["ضد پورن", "وصل ✓" if os.getenv("SIGHTENGINE_USER") else "تنظیم نشده ✗"]])))
        return body, kb([
            [btn("• گروه‌ها 👥", "o:list:0", GREEN), btn("• کدهای شارژ 💳", "o:codes", GREEN)],
            [btn("• همگانی 📢", "o:bc", GREEN), btn("• اشتراک ⚙️", "o:sub", GREEN)],
            [btn("• ایموجی پریمیوم ✨", "o:emoji")],
            [btn("• بروزرسانی 🔄", "o:home", None), btn("بستن ✗", "o:close", None)]])

    async def group_list(bot, page):
        chats = [r[0] for r in await db.run("SELECT chat_id FROM groups ORDER BY chat_id")]
        rows = []
        for chat_id in chats[page * 8:page * 8 + 8]:
            alive = (await core.xget(chat_id))["expire"] > time.time()
            mark = "🟢" if alive or not subscription() else "🔴"
            rows.append([btn(f"{mark} {await title_of(bot, chat_id)}"[:60], f"o:g:{chat_id}", None)])
        nav = []
        if (page + 1) * 8 < len(chats):
            nav.append(btn("► بعدی", f"o:list:{page + 1}"))
        if page:
            nav.append(btn("قبلی ◄", f"o:list:{page - 1}"))
        rows += ([nav] if nav else []) + [[btn("→ بازگشت", "o:home", None)]]
        return p(f"👥 گروه‌ها : {fa(len(chats))}", "" if chats else "هنوز ربات در گروهی نصب نشده ."), kb(rows)

    async def group_page(bot, chat_id):
        try:
            members = fa(await bot.get_chat_member_count(chat_id))
        except TelegramAPIError:
            members = "-"
        end = (await core.xget(chat_id))["expire"]
        body = (p(f"👥 <b>{esc(await title_of(bot, chat_id))}</b>")
                + table(["مورد", "مقدار"], [["آیدی", f"<code>{chat_id}</code>"], ["اعضا", members],
                                            ["اعتبار", await remaining(chat_id)], ["پایان", stamp(end)]]))
        return body, kb([
            [btn(f"+{fa(d)} روز", f"o:add:{chat_id}:{d}", GREEN) for d in (1, 7)],
            [btn(f"+{fa(d)} روز", f"o:add:{chat_id}:{d}", GREEN) for d in (30, 90)],
            [btn("• صفر کردن اعتبار", f"o:add:{chat_id}:0"), btn("• لینک گروه 🔗", f"o:link:{chat_id}", None)],
            [btn("• خروج ربات از گروه", f"o:ask:{chat_id}")],
            [btn("→ بازگشت", "o:list:0", None)]])

    async def codes_page():
        rows = await db.run("SELECT code, days FROM codes WHERE used_by=0 ORDER BY made DESC LIMIT 20")
        listed = table(["کد", "روز"], [[f"<code>{c}</code>", fa(d)] for c, d in rows]) if rows else \
            p("کد استفاده نشده‌ای نداری .")
        body = (p("💳 ━━•── کدهای شارژ ──•━━", "روی کد بزن تا کپی شود . هر کد فقط یک بار کار می‌کند .") + listed)
        return body, kb([[btn(f"ساخت کد {fa(d)} روزه", f"o:new:{d}", GREEN) for d in (30, 90)],
                         [btn(f"ساخت کد {fa(d)} روزه", f"o:new:{d}", GREEN) for d in (180, 365)],
                         [btn("• حذف کدهای استفاده نشده", "o:purge")], [btn("→ بازگشت", "o:home", None)]])

    def sub_page():
        on, days = subscription(), conf.get("trialdays", 3)
        body = p("⚙️ ━━•── اشتراک ──•━━",
                 "وقتی روشن باشد ، گروه بدون اعتبار محافظت نمی‌شود .",
                 "⚠️ قبل از روشن کردن ، گروه‌های فعلی را شارژ کن .")
        return body, kb([[btn(f"• سیستم اشتراک : {'روشن ✓' if on else 'خاموش ✗'}", "o:subtoggle", GREEN if on else RED)],
                         [btn(f"• هدیه نصب اول : {fa(days)} روز", "o:trial", None)],
                         [btn("→ بازگشت", "o:home", None)]])

    def emoji_page():
        chars, words = conf.get("emoji", {}), conf.get("emojiwords", {})
        rows = [[f'<tg-emoji emoji-id="{i}">{c}</tg-emoji>', f"همه‌ی {c}"] for c, i in chars.items()]
        rows += [["✨", f"دکمه‌های «{esc(w)}»"] for w in words]
        body = (p("✨ ━━•── ایموجی پریمیوم ──•━━",
                  "الان یک ایموجی پریمیوم برایم بفرست :",
                  "• فقط ایموجی ← هر جا همان ایموجی ساده هست ، پریمیوم می‌شود .",
                  "• ایموجی + نام بخش ( مثلا ✨ پاکسازی ) ← آیکن دکمه‌های آن بخش می‌شود .",
                  "⚠️ تلگرام فقط وقتی اجازه می‌دهد که اکانت سازنده‌ی ربات Telegram Premium داشته باشد .")
                + (table(["ایموجی", "کجا"], rows[:60]) if rows else p("هنوز چیزی ثبت نشده .")))
        return body, kb([[btn("• حذف همه", "o:emojiclear")], [btn("→ بازگشت", "o:home", None)]])

    @router.message(Command("id"))
    async def my_id(m: Message):
        if m.from_user:
            await m.reply(f"<code>{m.from_user.id}</code>")

    @router.message(private, Command("panel"))
    @router.message(private, F.text.in_({"پنل", "پنل اونر", "پنل مالک", "panel"}))
    async def open_panel(m: Message, bot: Bot):
        if m.from_user.id != OWNER_ID:
            hint = "" if OWNER_ID else "\nمتغیر OWNER_ID در Render تنظیم نشده ؛ آیدی خودت را با /id بگیر و آنجا بگذار ."
            return await m.answer("✗ این پنل فقط مخصوص مالک ربات است ." + hint)
        waiting.pop(OWNER_ID, None)
        body, markup = await home(bot)
        await rich.send(bot, m.chat.id, body, markup)

    @router.message(private, mine, F.text.regexp(r"^شارژ (-\d{5,20}) (\d{1,4})$").as_("match"))
    async def remote_charge(m: Message, match: re.Match):
        chat_id = int(match[1])
        if await core.get_locks(chat_id) is None:
            return await m.answer("ربات در این گروه نصب نیست .")
        end = await charge(chat_id, int(match[2]))
        await m.answer(f"✓ شارژ شد . پایان اعتبار : {stamp(end)}")

    async def send_all(bot, origin, message_id):
        sent = failed = 0
        for (chat_id,) in await db.run("SELECT chat_id FROM groups"):
            try:
                await bot.copy_message(chat_id, origin, message_id)
                sent += 1
            except TelegramAPIError:
                failed += 1
            await asyncio.sleep(0.1)
        await bot.send_message(origin, f"📢 ارسال شد به {fa(sent)} گروه ( ناموفق : {fa(failed)} ) .")

    @router.message(private, mine, lambda m: waiting.get(OWNER_ID) is not None and not (m.text or "").startswith("/"))
    async def pending(m: Message, bot: Bot):
        kind = waiting[OWNER_ID][0]
        if kind == "bc":
            waiting[OWNER_ID] = ("confirm", m.message_id)
            return await m.reply("این پیام به همه‌ی گروه‌ها ارسال شود ؟", reply_markup=kb(
                [[btn("✗ خیر", "o:home"), btn("✓ بله", "o:send", GREEN)]]))
        if kind == "emoji":
            found = [e for e in m.entities or [] if e.type == "custom_emoji"]
            if not found:
                return await m.reply("ایموجی پریمیوم پیدا نکردم . دوباره بفرست یا /panel")
            rest = m.text
            for e in found:
                rest = rest.replace(e.extract_from(m.text), "", 1)
            word = rest.strip()
            if word:
                await save("emojiwords", conf.get("emojiwords", {}) | {word[:30]: found[0].custom_emoji_id})
            else:
                await save("emoji", conf.get("emoji", {}) | {
                    e.extract_from(m.text): e.custom_emoji_id for e in found})
            body, markup = emoji_page()
            return await rich.send(bot, m.chat.id, p("✓ ثبت شد .") + body, markup)

    @router.callback_query(F.data.startswith("o:"))
    async def click(c: CallbackQuery, bot: Bot):
        if c.from_user.id != OWNER_ID:
            return await c.answer("فقط مالک ربات", show_alert=True)
        _, act, *a = c.data.split(":")
        toast = None
        if act == "close":
            waiting.pop(OWNER_ID, None)
            await c.message.delete()
            return await c.answer()
        if act == "send":
            state = waiting.pop(OWNER_ID, None)
            if not state or state[0] != "confirm":
                return await c.answer("پیامی در انتظار ارسال نیست", show_alert=True)
            task = asyncio.create_task(send_all(bot, c.message.chat.id, state[1]))
            tasks.add(task)
            task.add_done_callback(tasks.discard)
            await c.message.edit_text("در حال ارسال ...")
            return await c.answer()
        if act not in ("emoji", "emojiclear", "bc"):
            waiting.pop(OWNER_ID, None)
        if act == "home":
            body, markup = await home(bot)
        elif act == "list":
            body, markup = await group_list(bot, int(a[0]))
        elif act == "g":
            body, markup = await group_page(bot, int(a[0]))
        elif act == "add":
            chat_id, days = int(a[0]), int(a[1])
            await charge(chat_id, days)
            toast = f"{fa(days)} روز اضافه شد" if days else "اعتبار صفر شد"
            body, markup = await group_page(bot, chat_id)
        elif act == "link":
            try:
                link = (await bot.create_chat_invite_link(int(a[0]), name="owner", member_limit=1)).invite_link
                await c.message.answer(f"🔗 لینک یک‌بار مصرف : {link}")
                return await c.answer()
            except TelegramAPIError:
                return await c.answer("ربات دسترسی ساخت لینک ندارد", show_alert=True)
        elif act == "ask":
            body = p(f"ربات از «{esc(await title_of(bot, int(a[0])))}» خارج شود ؟")
            markup = kb([[btn("✗ خیر", f"o:g:{a[0]}"), btn("✓ بله", f"o:leave:{a[0]}", GREEN)]])
        elif act == "leave":
            try:
                await bot.leave_chat(int(a[0]))
            except TelegramAPIError:
                pass
            await db.run("DELETE FROM groups WHERE chat_id=?", int(a[0]))
            core.cache.pop(int(a[0]), None)
            toast, (body, markup) = "خارج شد", await group_list(bot, 0)
        elif act in ("codes", "new", "purge"):
            if act == "new":
                code = "D4RK-" + secrets.token_hex(5).upper()
                await db.run("INSERT INTO codes VALUES(?,?,?,0,0)", code, int(a[0]), int(time.time()))
                toast = f"ساخته شد : {code}"
            if act == "purge":
                await db.run("DELETE FROM codes WHERE used_by=0")
                toast = "حذف شد"
            body, markup = await codes_page()
        elif act in ("sub", "subtoggle", "trial"):
            if act == "subtoggle":
                await save("subscription", not subscription())
            if act == "trial":
                now = conf.get("trialdays", 3)
                await save("trialdays", TRIALS[(TRIALS.index(now) + 1) % len(TRIALS)] if now in TRIALS else 3)
            body, markup = sub_page()
        elif act == "bc":
            waiting[OWNER_ID] = ("bc",)
            body = p("📢 پیامی که می‌خواهی به همه‌ی گروه‌ها برود را بفرست ( متن ، عکس ، فیلم ... ) .")
            markup = kb([[btn("✗ انصراف", "o:home", None)]])
        elif act in ("emoji", "emojiclear"):
            waiting[OWNER_ID] = ("emoji",)
            if act == "emojiclear":
                await save("emoji", {})
                await save("emojiwords", {})
                toast = "حذف شد"
            body, markup = emoji_page()
        else:
            return await c.answer()
        await rich.edit(c, body, markup)
        await c.answer(toast)

    # ---------- premium emoji on everything the bot sends ----------
    def decorate_text(text, chars):
        if "<tg-emoji" in text:
            return text
        pattern = "|".join(map(re.escape, sorted(chars, key=len, reverse=True)))
        return re.sub(pattern, lambda m: f'<tg-emoji emoji-id="{chars[m[0]]}">{m[0]}</tg-emoji>', text)

    def decorate_markup(markup, chars, words):
        rows = []
        for row in markup.inline_keyboard:
            new = []
            for b in row:
                update = {}
                for char, emoji_id in chars.items():
                    if char in b.text and b.text.replace(char, "").strip():
                        update = {"icon_custom_emoji_id": emoji_id, "text": b.text.replace(char, "").strip()}
                        break
                if not update:
                    for word, emoji_id in words.items():
                        if word in b.text:
                            update = {"icon_custom_emoji_id": emoji_id}
                            break
                new.append(b.model_copy(update=update) if update else b)
            rows.append(new)
        return InlineKeyboardMarkup(inline_keyboard=rows)

    class Premium(BaseRequestMiddleware):
        async def __call__(self, make, bot, method):
            chars, words = conf.get("emoji", {}), conf.get("emojiwords", {})
            if not chars and not words:
                return await make(bot, method)
            update = {}
            markup = getattr(method, "reply_markup", None)
            if isinstance(markup, InlineKeyboardMarkup):
                update["reply_markup"] = decorate_markup(markup, chars, words)
            if chars:
                text = getattr(method, "text", None)
                if type(method).__name__ in ("SendMessage", "EditMessageText") and text \
                        and method.parse_mode is not None and not method.entities:
                    update["text"] = decorate_text(text, chars)
                body = getattr(method, "rich_message", None)
                if body and body.html:
                    update["rich_message"] = InputRichMessage(html=decorate_text(body.html, chars), is_rtl=body.is_rtl)
            if not update:
                return await make(bot, method)
            try:
                return await make(bot, method.model_copy(update=update))
            except TelegramBadRequest as e:  # e.g. the owner has no Premium: send it plain
                core.log.warning("premium emoji refused: %s", e)
                return await make(bot, method)

    # ---------- expiry reminders ----------
    async def remind(bot):
        while True:
            await asyncio.sleep(3600)
            try:
                if not subscription():
                    continue
                for (chat_id,) in await db.run("SELECT chat_id FROM groups"):
                    x = await core.xget(chat_id)
                    left = x["expire"] - time.time()
                    mark = f"{x['expire']}:{'out' if left <= 0 else 'soon'}"
                    if not x["expire"] or left > 3 * DAY or x.get("reminded") == mark:
                        continue
                    await core.xput(chat_id, "reminded", mark)
                    text = "⛔️ اعتبار گروه تمام شد ." if left <= 0 else \
                        f"⏳ اعتبار گروه رو به پایان است : {await remaining(chat_id)}"
                    try:
                        await bot.send_message(chat_id, text + "\nبرای تمدید : «اعتبار»",
                                               reply_markup=kb(support_row()) if support_row() else None)
                    except TelegramAPIError:
                        pass
            except Exception:
                core.log.exception("subscription loop")

    async def init(bot):
        await db.run("CREATE TABLE IF NOT EXISTS botcfg(k TEXT PRIMARY KEY, v TEXT)")
        await db.run("CREATE TABLE IF NOT EXISTS codes(code TEXT PRIMARY KEY, days INTEGER, made INTEGER, "
                     "used_by INTEGER, used_at INTEGER)")
        await load()
        bot.session.middleware(Premium())
        task = asyncio.create_task(remind(bot))
        tasks.add(task)

    return router, init
