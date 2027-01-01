"""D4RK Team - the bot owner's panel, group subscriptions and premium emoji."""
import asyncio, json, os, re, secrets, time
from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, ChatMemberUpdated, Message

import rich
from premium import WORD
from rich import details, esc, p, table
from ui import GREEN, RED, btn, fa, kb, notice, who

BOT_RIGHTS = [("change_info", "تغییر اطلاعات گروه"), ("delete_messages", "حذف پیام"),
              ("ban_users", "محدود کردن کاربر"), ("invite_users", "افزودن عضو"),
              ("pin_messages", "سنجاق پیام"), ("manage_call", "مدیریت تماس")]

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
        return (p("━━•── <b>اعتبار گروه</b> ──•━━")
                + table(["مورد", "مقدار"], [["اعتبار باقی‌مانده", await remaining(chat_id)],
                                            ["پایان اعتبار", stamp(end)], ["آیدی گروه", f"<code>{chat_id}</code>"]])
                + details("روش تمدید 💳", p("کد شارژ را از مالک ربات بگیرید و در گروه بنویسید :",
                                            "<code>فعالسازی CODE</code>   |   <code>activate CODE</code>"), True))

    def support_row():
        # renewal always goes to the bot owner's account
        return [[btn("◇ تمدید ربات", style=GREEN, url=f"tg://user?id={OWNER_ID}")]] if OWNER_ID else []

    group = F.chat.type.in_({"group", "supergroup"})

    # ---------- charging inside the group ----------
    @router.message(group, F.text.regexp(r"^شارژ (\d{1,4})$").as_("match"))
    async def group_charge(m: Message, bot: Bot, match: re.Match):
        if not m.from_user or m.from_user.id != OWNER_ID or await core.get_locks(m.chat.id) is None:
            return
        end = await charge(m.chat.id, int(match[1]))
        await m.reply(f"✓ گروه شارژ شد .\n• مدت : {fa(match[1])} روز\n• اعتبار : {await remaining(m.chat.id)}\n"
                      f"• پایان : {stamp(end)}")

    # ---------- anti-porn has its own credit (separate from the group's credit) ----------
    async def charge_porn(chat_id, days):
        start = max(time.time(), (await core.xget(chat_id)).get("porn_expire", 0))
        end = int(start) + days * DAY
        await core.xput(chat_id, "porn_expire", end)
        return end

    @router.message(group, F.text.regexp(r"^شارژ ضدپورن (\d{1,4})$").as_("match"))
    async def group_charge_porn(m: Message, bot: Bot, match: re.Match):
        if not m.from_user or m.from_user.id != OWNER_ID or await core.get_locks(m.chat.id) is None:
            return
        end = await charge_porn(m.chat.id, int(match[1]))
        await m.reply(f"✓ ضدپورن این گروه شارژ شد .\n• مدت : {fa(match[1])} روز\n• پایان : {stamp(end)}")

    @router.message((F.chat.type == "private") & (F.from_user.id == OWNER_ID), F.text.regexp(r"^شارژ ضدپورن (-\d{5,20}) (\d{1,4})$").as_("match"))
    async def remote_charge_porn(m: Message, match: re.Match):
        chat_id = int(match[1])
        if await core.get_locks(chat_id) is None:
            return await m.answer("ربات در این گروه نصب نیست .")
        end = await charge_porn(chat_id, int(match[2]))
        await m.answer(f"✓ ضدپورن شارژ شد . پایان : {stamp(end)}")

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
    async def self_admin(chat_id, bot):
        """Bots cannot promote themselves. The helper account does it when it is an admin of the group."""
        if not core.helper_ready():
            return False
        me = await bot.get_me()
        try:
            client = await core.get_helper()
            await client.edit_admin(chat_id, me.username, **{k: True for k, _ in BOT_RIGHTS})
            return True
        except Exception as e:  # noqa: BLE001 - the helper may not be an admin in this group
            core.log.info("helper could not make the bot admin in %s: %s", chat_id, e)
            return False

    @router.my_chat_member(F.chat.type.in_({"group", "supergroup"}))
    async def added(ev: ChatMemberUpdated, bot: Bot):
        before, after = ev.old_chat_member.status, ev.new_chat_member.status
        if after in ("left", "kicked") or before == "administrator":
            return
        core.admin_cache.pop(ev.chat.id, None)
        try:
            if after == "administrator":
                helper_note = ""
                if core.helper_ready():  # the bot, as admin, makes the helper account admin too
                    try:
                        client = await core.get_helper()
                        hid = (await client.get_me()).id
                        await bot.promote_chat_member(ev.chat.id, hid, can_manage_chat=True, can_delete_messages=True,
                                                      can_restrict_members=True, can_invite_users=True,
                                                      can_pin_messages=True, can_manage_video_chats=True)
                        helper_note = "\n• هلپر هم ادمین شد ✓"
                    except Exception as e:  # noqa: BLE001 - e.g. the bot lacks the right to add admins
                        core.log.info("could not make the helper admin in %s: %s", ev.chat.id, e)
                await bot.send_message(ev.chat.id, "• ربات ادمین شد ✓" + helper_note
                                       + "\n• برای نصب بنویسید : «نصب» یا install")
            elif before in ("left", "kicked"):
                # on success the helper's promotion fires the admin event, which posts the reply
                if not await self_admin(ev.chat.id, bot):
                    rights = "\n".join(f"• {label}" for _, label in BOT_RIGHTS)
                    await bot.send_message(ev.chat.id, notice("👋", "سلام", [
                        ("🔑 کار بعدی", "ربات را ادمین کن با این دسترسی‌ها :\n" + rights),
                        ("➡️ بعدی", "بنویس «نصب»")]))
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
        body = (p("👑 ━━•── <b>پنل مالک ربات</b> ──•━━")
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
            [btn("• جرئت حقیقت 🎲", "o:tf", None), btn("• سرویس و بازی‌ها ⚙️", "o:svc", None)],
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
        body = (p("💳 ━━•── <b>کدهای شارژ</b> ──•━━", "روی کد بزن تا کپی شود . هر کد فقط یک بار کار می‌کند .") + listed)
        return body, kb([[btn(f"ساخت کد {fa(d)} روزه", f"o:new:{d}", GREEN) for d in (30, 90)],
                         [btn(f"ساخت کد {fa(d)} روزه", f"o:new:{d}", GREEN) for d in (180, 365)],
                         [btn("• حذف کدهای استفاده نشده", "o:purge")], [btn("→ بازگشت", "o:home", None)]])

    def sub_page():
        on, days = subscription(), conf.get("trialdays", 3)
        body = p("⚙️ ━━•── <b>اشتراک</b> ──•━━",
                 "وقتی روشن باشد ، گروه بدون اعتبار محافظت نمی‌شود .",
                 "⚠️ قبل از روشن کردن ، گروه‌های فعلی را شارژ کن .")
        return body, kb([[btn(f"• سیستم اشتراک : {'روشن ✓' if on else 'خاموش ✗'}", "o:subtoggle", GREEN if on else RED)],
                         [btn(f"• هدیه نصب اول : {fa(days)} روز", "o:trial", None)],
                         [btn("→ بازگشت", "o:home", None)]])

    def emoji_page():
        rows = [[f'<tg-emoji emoji-id="{i}">{c}</tg-emoji>', f"همه‌ی {c}"] for c, i in core.premium.items()
                if not c.startswith(WORD)]
        rows += [["✨", f"دکمه‌های «{esc(c[len(WORD):])}»"] for c in core.premium if c.startswith(WORD)]
        body = (p("✨ ━━•── <b>ایموجی پریمیوم</b> ──•━━",
                  "• لینک یک ست ایموجی پریمیوم ( t.me/addemoji/... ) را بفرست ← همه‌ی ایموجی‌های آن ست ثبت می‌شود .",
                  "• یا الان یک ایموجی پریمیوم برایم بفرست :",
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
            word = rest.strip()[:30]
            if word:
                await core.premium_add({WORD + word: found[0].custom_emoji_id})
            else:
                await core.premium_add({e.extract_from(m.text).replace("\ufe0f", ""): e.custom_emoji_id
                                        for e in found})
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
                await core.premium_clear()
                toast = "حذف شد"
            body, markup = emoji_page()
        else:
            return await c.answer()
        await rich.edit(c, body, markup)
        await c.answer(toast)

    # ---------- expiry reminders ----------
    async def owner_line(bot, chat_id):
        names = []
        try:
            names += [who(a.user.id, a.user.full_name) for a in await bot.get_chat_administrators(chat_id)
                      if a.status == "creator"]
        except TelegramAPIError:
            pass
        names += [who(u) for u in (await core.xget(chat_id)).get("owners", [])]
        return "، ".join(dict.fromkeys(names)) or "—"

    async def expiry_card(bot, chat_id, end, expired_now):
        rule = "━━━━━━━━━━━━"
        head = "⛔️ <b>اعتبار گروه تمام شد</b>" if expired_now else "⏳ <b>اعتبار گروه رو به پایان است</b>"
        text = (f"{rule}\n{head}\n{rule}\n"
                f"👑 مالک گروه : {await owner_line(bot, chat_id)}\n"
                f"🕒 اعتبار باقی‌مانده : {await remaining(chat_id)}\n"
                f"📅 پایان : {stamp(end)}\n\n"
                "برای تمدید دکمه‌ی زیر را بزن یا کد شارژ را در گروه بنویس : «فعالسازی CODE»")
        return text, kb(support_row()) if support_row() else None

    async def remind(bot):
        """Once a day, for the last three days of every subscribed group, until it is renewed."""
        while True:
            await asyncio.sleep(3600)
            try:
                if not subscription():
                    continue
                today = datetime.now(core.TEHRAN).strftime("%Y-%m-%d")
                for (chat_id,) in await db.run("SELECT chat_id FROM groups"):
                    x = await core.xget(chat_id)
                    if not x.get("expire") or x["expire"] - time.time() > 3 * DAY:
                        continue
                    if x.get("reminded_day") == today:
                        continue
                    await core.xput(chat_id, "reminded_day", today)
                    text, markup = await expiry_card(bot, chat_id, x["expire"], x["expire"] <= time.time())
                    try:
                        await bot.send_message(chat_id, text, reply_markup=markup)
                    except TelegramAPIError:
                        pass
            except Exception:
                core.log.exception("subscription loop")

    async def init(bot):
        await db.run("CREATE TABLE IF NOT EXISTS botcfg(k TEXT PRIMARY KEY, v TEXT)")
        await db.run("CREATE TABLE IF NOT EXISTS codes(code TEXT PRIMARY KEY, days INTEGER, made INTEGER, "
                     "used_by INTEGER, used_at INTEGER)")
        await load()
        task = asyncio.create_task(remind(bot))
        tasks.add(task)

    return router, init
