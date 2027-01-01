"""D4RK Team - phases 2 and 3: moderation, protection, members, stats, subscription"""
import html, json, os, re, time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

OWNER_ID = int(os.getenv("OWNER_ID", "0"))
TEHRAN = timezone(timedelta(hours=3, minutes=30))
DEFAULT = {"flood": 0, "long": 0, "words": [], "welcome": "", "bye": "", "channel": "",
           "add": 0, "night": None, "vip": [], "expire": 0}
HELP = """<b>راهنمای D4RK Team</b>
<b>روی پیام کاربر ریپلای کن:</b> اخطار | حذف اخطار | سکوت [دقیقه] | رفع سکوت | بن | ویژه | حذف ویژه
<code>فلود 5</code> پیام در ۱۰ ثانیه (0 = خاموش)
<code>طول 400</code> حداکثر کاراکتر
<code>فیلتر کلمه</code> | <code>حذف فیلتر کلمه</code> | لیست فیلتر
<code>خوشامد متن {name}</code> | <code>خداحافظی متن {name}</code> (خاموش: off)
<code>عضویت @channel</code> | <code>اد اجباری 3</code>
<code>قفل خودکار 23 7</code> (ساعت تهران) | <code>قفل خودکار off</code>
<code>پاکسازی 100</code> | آمار | وضعیت
بازکردن «اد اجباری» و «فلود» و «طول»: عدد 0 | عضویت: <code>عضویت off</code>"""


def setup(core):
    db, router = core.db, Router()
    cache, hits = {}, defaultdict(deque)

    async def init():
        await db.run("CREATE TABLE IF NOT EXISTS cfg(chat_id INTEGER PRIMARY KEY, data TEXT)")
        await db.run("CREATE TABLE IF NOT EXISTS stats(chat_id INTEGER, day TEXT, user_id INTEGER, "
                     "name TEXT, n INTEGER, PRIMARY KEY(chat_id, day, user_id))")
        await db.run("CREATE TABLE IF NOT EXISTS adds(chat_id INTEGER, user_id INTEGER, n INTEGER, "
                     "PRIMARY KEY(chat_id, user_id))")

    async def get(chat_id):
        if chat_id not in cache:
            rows = await db.run("SELECT data FROM cfg WHERE chat_id=?", chat_id)
            cache[chat_id] = DEFAULT | (json.loads(rows[0][0]) if rows else {})
        return cache[chat_id]

    async def put(chat_id, **changes):
        cfg = (await get(chat_id)) | changes
        await db.run("INSERT INTO cfg VALUES(?,?) ON CONFLICT(chat_id) DO UPDATE SET data=excluded.data",
                     chat_id, json.dumps(cfg, ensure_ascii=False))
        cache[chat_id] = cfg

    async def put_one(chat_id, key, value):
        await put(chat_id, **{key: value})

    core.xget, core.xput, core.TEHRAN = get, put_one, TEHRAN
    core.drop_xcache = lambda chat_id: cache.pop(chat_id, None)

    def mention(user):
        return f'<a href="tg://user?id={user.id}">{html.escape(user.full_name)}</a>'

    def time_greeting(hour):
        if 5 <= hour < 12:
            return "صبح بخیر ☀️"
        if 12 <= hour < 17:
            return "ظهر بخیر 🌤"
        if 17 <= hour < 20:
            return "عصر بخیر 🌇"
        return "شب بخیر 🌙"

    def fill_text(template, user, chat):
        """{name} {gpname} {time} {date} in the welcome and bye texts."""
        now = datetime.now(TEHRAN)
        y, mo, d = core.jalali(now)
        return (template.replace("{name}", mention(user))
                .replace("{gpname}", html.escape(chat.title or ""))
                .replace("{time}", time_greeting(now.hour))
                .replace("{date}", f"{y}/{mo:02}/{d:02}".translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))))

    core.fill_text = fill_text

    def today():
        return datetime.now(TEHRAN).strftime("%Y-%m-%d")

    async def delete(m):
        try:
            await m.delete()
        except TelegramAPIError:
            pass

    async def removed(m, bot, reason):
        """Says whose message went and why, then tidies that notice away after a while."""
        if not (await get(m.chat.id)).get("delnotice", True):
            return
        user = m.from_user
        label = mention(user) if user else html.escape(m.sender_chat.title if m.sender_chat else "?")
        try:
            body = (f"🗑 <b>پیام حذف شد</b>\n━━━━━━━━━━━━\n<b>🚫</b>\n━━━━━━━━━━━━\n"
                    f"👤 کاربر : {label}\n📌 دلیل : قوانین گروه\n🔸 مورد : {html.escape(reason)}")
            notice = await bot.send_message(m.chat.id, body)
        except TelegramAPIError:
            return
        core.later(20, notice.delete)

    core.removed = removed

    async def violation(m, cfg, bot):
        """Returns the reason when the message must be removed, otherwise False."""
        user, text = m.from_user, core.text_of(m)
        night = cfg["night"]
        if night:
            start, end, hour = *night, datetime.now(TEHRAN).hour
            if (start <= hour < end) if start < end else (hour >= start or hour < end):
                return "قفل خودکار ساعتی"
        if m.sender_chat:
            return False
        if cfg["channel"] and user.id not in cfg.get("free_join", []):
            try:
                member = await bot.get_chat_member(cfg["channel"], user.id)
                if member.status in ("left", "kicked"):
                    await m.answer((cfg.get("jointext") or "{name} اول عضو کانال شو.").replace(
                        "{name}", mention(user)).replace("{gpname}", html.escape(m.chat.title or ""))
                        + f"\n{cfg['channel']}")
                    return "عضو نبودن در کانال اجباری"
            except TelegramAPIError:
                pass
        if cfg["add"] and user.id not in cfg.get("free_add", []):
            rows = await db.run("SELECT n FROM adds WHERE chat_id=? AND user_id=?", m.chat.id, user.id)
            done = rows[0][0] if rows else 0
            if done < cfg["add"]:
                await m.answer(f"{mention(user)} برای پیام دادن {cfg['add'] - done} نفر اد کن.")
                return "اد اجباری انجام نشده"
        if cfg["long"] and len(text) > cfg["long"]:
            await core.punish(m, bot, cfg.get("longmode") or "delete", f"پیام بیش از {cfg['long']} کاراکتر")
            return False
        low = text.lower()
        if user.id not in cfg.get("wordfree", []) and any(w in low for w in cfg["words"]):
            return "کلمه‌ی ممنوعه"
        if cfg["flood"]:
            q, now = hits[m.chat.id, user.id], time.time()
            q.append(now)
            while now - q[0] > 10:
                q.popleft()
            if len(q) > cfg["flood"]:
                q.clear()
                await core.punish(m, bot, cfg.get("floodmode") or "mute",
                                  f"ارسال رگباری بیش از {cfg['flood']} پیام در ۱۰ ثانیه ( فلود )")
                return False
        return False

    async def middleware(handler, m: Message, data):
        if m.chat.type not in ("group", "supergroup") or await core.get_locks(m.chat.id) is None:
            return await handler(m, data)
        bot, cfg = data["bot"], await get(m.chat.id)
        if await core.expired(m.chat.id):  # subscription ended
            if m.from_user and m.from_user.id == OWNER_ID:
                return await handler(m, data)
            return
        expired_vip = [u for u, t in cfg.get("vipuntil", {}).items() if t < time.time()]
        if expired_vip:
            await put(m.chat.id, vip=[u for u in cfg["vip"] if str(u) not in expired_vip],
                      vipuntil={u: t for u, t in cfg["vipuntil"].items() if u not in expired_vip})
            cfg = await get(m.chat.id)
        if m.new_chat_members:
            added = [u for u in m.new_chat_members if not u.is_bot and u.id != m.from_user.id]
            if added:
                await db.run("INSERT INTO adds VALUES(?,?,?) ON CONFLICT(chat_id,user_id) "
                             "DO UPDATE SET n=n+excluded.n", m.chat.id, m.from_user.id, len(added))
            if cfg["welcome"] and cfg.get("welcome_on", True):
                for u in m.new_chat_members:
                    if not u.is_bot:
                        link = cfg.get("welcome_link") and cfg.get("invite")
                        sent = await m.answer(
                            core.fill_text(cfg["welcome"], u, m.chat),
                            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                                text="🔗 لینک گروه", url=link)]]) if link else None)
                        if cfg.get("welcome_del"):
                            core.later(cfg["welcome_del"], sent.delete)
            return
        if m.left_chat_member:
            if cfg["bye"]:
                await m.answer(core.fill_text(cfg["bye"], m.left_chat_member, m.chat))
            return
        user = m.from_user
        if not m.is_automatic_forward and user and not await core.sender_is_admin(m, bot):
            if user.id not in cfg["vip"] or (await core.mget(m.chat.id)).get("limit_vip"):
                try:
                    reason = await violation(m, cfg, bot)
                    if reason:
                        await core.removed(m, bot, reason)
                        return await delete(m)
                except TelegramAPIError as e:
                    core.log.warning("protection failed in %s: %s", m.chat.id, e)
        if user and not m.sender_chat:
            await db.run("INSERT INTO stats VALUES(?,?,?,?,1) ON CONFLICT(chat_id,day,user_id) "
                         "DO UPDATE SET n=n+1, name=excluded.name",
                         m.chat.id, today(), user.id, user.full_name)
        return await handler(m, data)

    group = F.chat.type.in_({"group", "supergroup"})

    def command(pattern):
        def wrap(fn):
            async def run(m: Message, bot: Bot, match: re.Match):
                if await core.get_locks(m.chat.id) is None or not await core.sender_is_admin(m, bot):
                    return
                try:
                    await fn(m, bot, match)
                except TelegramAPIError:
                    await m.reply("انجام نشد. دسترسی‌های ربات رو چک کن.")
            router.message.register(run, group, F.text.regexp(pattern).as_("match"))
            return fn
        return wrap

    @command(r"^(فلود|طول|اد اجباری) (\d{1,4})$")
    async def number(m, bot, match):
        await put(m.chat.id, **{{"فلود": "flood", "طول": "long", "اد اجباری": "add"}[match[1]]: int(match[2])})
        await m.reply("✅ ذخیره شد.")

    @command(r"(?s)^(خوشامد|خداحافظی) (.+)$")
    async def greeting(m, bot, match):
        key = "welcome" if match[1] == "خوشامد" else "bye"
        await put(m.chat.id, **{key: "" if match[2] == "off" else html.escape(match[2])})
        await m.reply("✅ ذخیره شد.")

    @command(r"^عضویت (@\w+|off)$")
    async def channel(m, bot, match):
        await put(m.chat.id, channel="" if match[1] == "off" else match[1])
        await m.reply("✅ ذخیره شد. ربات باید تو اون کانال ادمین باشه.")

    @command(r"^(فیلتر|حذف فیلتر) (.+)$")
    async def words(m, bot, match):
        current, word = set((await get(m.chat.id))["words"]), match[2].strip().lower()
        current = current | {word} if match[1] == "فیلتر" else current - {word}
        await put(m.chat.id, words=list(current))
        await m.reply("✅ ذخیره شد.")

    @command(r"^لیست فیلتر$")
    async def word_list(m, bot, match):
        await m.reply(html.escape("\n".join((await get(m.chat.id))["words"])) or "خالیه.")

    @command(r"^قفل خودکار (off|(\d{1,2}) (\d{1,2}))$")
    async def night(m, bot, match):
        value = None if match[1] == "off" else [int(match[2]) % 24, int(match[3]) % 24]
        await put(m.chat.id, night=value)
        await m.reply("✅ ذخیره شد.")

    @command(r"^وضعیت$")
    async def status(m, bot, match):
        c = await get(m.chat.id)
        days = max(0, int((c["expire"] - time.time()) / 86400)) if core.subscription() else "نامحدود"
        await m.reply(f"فلود: {c['flood']}\nطول: {c['long']}\nاد اجباری: {c['add']}\n"
                      f"عضویت: {c['channel'] or 'خاموش'}\nقفل خودکار: {c['night'] or 'خاموش'}\n"
                      f"فیلترها: {len(c['words'])}\nاعتبار (روز): {days}")

    return router, middleware, init
