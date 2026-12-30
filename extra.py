"""D4RK Team - phases 2 and 3: moderation, protection, members, stats, subscription"""
import html, json, os, re, time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import ChatPermissions, Message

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
    cache, hits, recent = {}, defaultdict(deque), defaultdict(lambda: deque(maxlen=500))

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

    def today():
        return datetime.now(TEHRAN).strftime("%Y-%m-%d")

    async def delete(m):
        try:
            await m.delete()
        except TelegramAPIError:
            pass

    async def violation(m, cfg, bot):
        """Returns True when the message must be removed."""
        user, text = m.from_user, core.text_of(m)
        night = cfg["night"]
        if night:
            start, end, hour = *night, datetime.now(TEHRAN).hour
            if (start <= hour < end) if start < end else (hour >= start or hour < end):
                return True
        if m.sender_chat:
            return False
        if cfg["channel"] and user.id not in cfg.get("free_join", []):
            try:
                member = await bot.get_chat_member(cfg["channel"], user.id)
                if member.status in ("left", "kicked"):
                    await m.answer((cfg.get("jointext") or "{name} اول عضو کانال شو.").replace(
                        "{name}", mention(user)).replace("{gpname}", html.escape(m.chat.title or ""))
                        + f"\n{cfg['channel']}")
                    return True
            except TelegramAPIError:
                pass
        if cfg["add"] and user.id not in cfg.get("free_add", []):
            rows = await db.run("SELECT n FROM adds WHERE chat_id=? AND user_id=?", m.chat.id, user.id)
            done = rows[0][0] if rows else 0
            if done < cfg["add"]:
                await m.answer(f"{mention(user)} برای پیام دادن {cfg['add'] - done} نفر اد کن.")
                return True
        if cfg["long"] and len(text) > cfg["long"]:
            await core.punish(m, bot, cfg.get("longmode") or "mute")
            return False
        low = text.lower()
        if any(w in low for w in cfg["words"]):
            return True
        if cfg["flood"]:
            q, now = hits[m.chat.id, user.id], time.time()
            q.append(now)
            while now - q[0] > 10:
                q.popleft()
            if len(q) > cfg["flood"]:
                q.clear()
                await core.punish(m, bot, cfg.get("floodmode") or "mute")
                return False
        return False

    async def middleware(handler, m: Message, data):
        if m.chat.type not in ("group", "supergroup") or await core.get_locks(m.chat.id) is None:
            return await handler(m, data)
        bot, cfg = data["bot"], await get(m.chat.id)
        if OWNER_ID and os.getenv("SUBSCRIPTION") and cfg["expire"] < time.time():  # subscription ended
            if m.from_user and m.from_user.id == OWNER_ID:
                return await handler(m, data)
            return
        recent[m.chat.id].append(m.message_id)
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
                        sent = await m.answer(cfg["welcome"].replace("{name}", mention(u)).replace("{gpname}", html.escape(m.chat.title or "")))
                        if cfg.get("welcome_del"):
                            core.later(cfg["welcome_del"], sent.delete)
            return
        if m.left_chat_member:
            if cfg["bye"]:
                await m.answer(cfg["bye"].replace("{name}", mention(m.left_chat_member)).replace("{gpname}", html.escape(m.chat.title or "")))
            return
        user = m.from_user
        if not m.is_automatic_forward and user and not await core.sender_is_admin(m, bot):
            if user.id not in cfg["vip"] or (await core.mget(m.chat.id)).get("limit_vip"):
                try:
                    if await violation(m, cfg, bot):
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

    async def target(m, bot):
        reply = m.reply_to_message
        if not reply or not reply.from_user or reply.sender_chat:
            await m.reply("روی پیام کاربر ریپلای کن.")
        elif await core.is_admin(bot, m.chat.id, reply.from_user.id):
            await m.reply("روی مدیرها اجرا نمی‌شه.")
        else:
            return reply.from_user

    @command(r"^(اخطار|حذف اخطار|سکوت|رفع سکوت|بن|ویژه|حذف ویژه)(?: (\d+))?$")
    async def moderate(m, bot, match):
        user = await target(m, bot)
        if not user:
            return
        action, chat_id, key = match[1], m.chat.id, (m.chat.id, user.id)
        if action == "اخطار":
            n = (await db.run("INSERT INTO warns VALUES(?,?,1) ON CONFLICT(chat_id,user_id) "
                              "DO UPDATE SET n=n+1 RETURNING n", *key))[0][0]
            conf = await core.mget(chat_id)
            limit = conf.get("warn_limit", core.WARN_LIMIT)
            if n < limit:
                return await m.answer(f"⚠️ {mention(user)} اخطار {n}/{limit}")
            await db.run("DELETE FROM warns WHERE chat_id=? AND user_id=?", *key)
            action = {"mute": "سکوت", "ban": "بن", "kick": "اخراج"}[conf.get("warn_mode", "mute")]
        if action == "حذف اخطار":
            await db.run("DELETE FROM warns WHERE chat_id=? AND user_id=?", *key)
        elif action == "سکوت":
            until = timedelta(minutes=int(match[2])) if match[2] else None
            await bot.restrict_chat_member(chat_id, user.id, ChatPermissions(can_send_messages=False),
                                           until_date=until)
        elif action == "رفع سکوت":
            await bot.restrict_chat_member(chat_id, user.id, (await bot.get_chat(chat_id)).permissions)
        elif action == "بن":
            await bot.ban_chat_member(chat_id, user.id)
        elif action == "اخراج":
            await bot.ban_chat_member(chat_id, user.id)
            await bot.unban_chat_member(chat_id, user.id)
        else:
            vip = set((await get(chat_id))["vip"])
            vip = vip | {user.id} if action == "ویژه" else vip - {user.id}
            await put(chat_id, vip=list(vip))
        await m.answer(f"✅ {action}: {mention(user)}")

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

    @command(r"^پاکسازی (\d{1,3})$")
    async def purge(m, bot, match):
        q = recent[m.chat.id]
        ids = [q.pop() for _ in range(min(int(match[1]) + 1, len(q)))]
        for i in range(0, len(ids), 100):
            await bot.delete_messages(m.chat.id, ids[i:i + 100])
        await m.answer(f"🧹 {max(len(ids) - 1, 0)} پیام پاک شد.")

    @command(r"^آمار$")
    async def stats(m, bot, match):
        rows = await db.run("SELECT name, n FROM stats WHERE chat_id=? AND day=? ORDER BY n DESC",
                            m.chat.id, today())
        top = "\n".join(f"{i}. {html.escape(name)}: {n}" for i, (name, n) in enumerate(rows[:10], 1))
        await m.reply(f"📊 امروز: {sum(n for _, n in rows)} پیام از {len(rows)} نفر\n{top}")

    @command(r"^وضعیت$")
    async def status(m, bot, match):
        c = await get(m.chat.id)
        days = max(0, int((c["expire"] - time.time()) / 86400)) if os.getenv("SUBSCRIPTION") else "نامحدود"
        await m.reply(f"فلود: {c['flood']}\nطول: {c['long']}\nاد اجباری: {c['add']}\n"
                      f"عضویت: {c['channel'] or 'خاموش'}\nقفل خودکار: {c['night'] or 'خاموش'}\n"
                      f"فیلترها: {len(c['words'])}\nاعتبار (روز): {days}")

    @command(r"^راهنما$")
    async def guide(m, bot, match):
        await m.reply(HELP + "\n<code>راهنمای پیشرفته</code>")

    @router.message(group, F.text.regexp(r"^شارژ (\d{1,4})$").as_("match"))
    async def charge(m: Message, match: re.Match):
        if OWNER_ID and m.from_user.id == OWNER_ID and await core.get_locks(m.chat.id) is not None:
            start = max(time.time(), (await get(m.chat.id))["expire"])
            await put(m.chat.id, expire=int(start) + int(match[1]) * 86400)
            await m.reply(f"✅ {match[1]} روز شارژ شد.")

    return router, middleware, init
