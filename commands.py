"""D4RK Team - text commands taken from the reference commands channel"""
import html, re, time, unicodedata

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import ChatPermissions, Message

ALIASES = {"ویدیو": "video", "وویس": "voice", "ریچ": "rich", "زبان": "foreign", "فوروارد": "forward",
           "لینک": "link", "نظرسنجی": "poll", "چک لیست": "checklist", "رسانه": "allmedia",
           "کشتگ": "cashtag", "Cashtag": "cashtag"}


def attack(m):
    t = m.text or m.caption or ""
    hidden = sum(unicodedata.category(c) in ("Cf", "Mn") and c != "\u200c" for c in t)
    return hidden > 40 or len(t) > 3500


def setup(core):
    db, router = core.db, Router()
    core.ALL.update({"attack": ("اتک", attack),
                     "cashtag": ("کشتگ", lambda m: any(e.type == "cashtag" for e in m.entities or
                                 m.caption_entities or []) or re.search(r"[$€£¥₿]", core.text_of(m)))})

    # username lock ignores white-listed tags (filled from each group's settings)
    white: dict[int, set] = {}

    def username(m):
        tags = {t.lower() for t in re.findall(r"@(\w{4,})", core.text_of(m))}
        return "mention" in {e.type for e in (m.entities or m.caption_entities or [])} \
            and bool(tags - white.get(m.chat.id, set()))

    core.ALL["username"] = core.MAIN["username"] = ("یوزرنیم", username)

    async def load_white(handler, m, data):
        if m.chat.type != "private":
            white[m.chat.id] = set((await core.xget(m.chat.id)).get("white", []))
        return await handler(m, data)

    core.load_white = load_white

    group = F.chat.type.in_({"group", "supergroup"})

    def command(pattern, level="admin"):
        def wrap(fn):
            async def run(m: Message, bot: Bot, match: re.Match):
                if await core.get_locks(m.chat.id) is None or not m.from_user:
                    return
                if not await core.sender_is_admin(m, bot):
                    return
                if level == "owner":
                    member = await bot.get_chat_member(m.chat.id, m.from_user.id)
                    if member.status != "creator" and m.from_user.id not in (
                            await core.xget(m.chat.id)).get("owners", []):
                        return await m.reply("فقط مالک گروه")
                try:
                    await fn(m, bot, match)
                except TelegramAPIError:
                    await m.reply("انجام نشد. دسترسی‌های ربات رو چک کن.")
            router.message.register(run, group, F.text.regexp(pattern).as_("match"))
            return fn
        return wrap

    async def ok(m):
        await m.reply("✅ انجام شد.")

    names = {label: key for key, (label, _) in core.ALL.items()} | ALIASES
    alt = "|".join(map(re.escape, sorted(names, key=len, reverse=True)))

    @command(rf"^(قفل|باز ?کردن|Lock|Unlock) ({alt})(?: (همه|کاربر/ویژه|عادی))?$")
    async def lock(m, bot, match):
        key, chat_id = names[match[2]], m.chat.id
        locks = dict(await core.get_locks(chat_id))
        if match[1] in ("قفل", "Lock"):
            locks.setdefault(key, "delete")
        else:
            locks.pop(key, None)
        await core.save_locks(chat_id, locks)
        if match[3]:
            deny = set((await core.xget(chat_id)).get("vipdeny", []))
            deny = deny - {key} if match[3] == "عادی" else deny | {key}
            await core.xput(chat_id, "vipdeny", list(deny))
        await ok(m)

    @command(r"^(قفل|باز ?کردن) گروه$")
    async def lock_group(m, bot, match):
        is_open = match[1] != "قفل"
        await bot.set_chat_permissions(m.chat.id, ChatPermissions(
            can_send_messages=is_open, can_send_photos=is_open, can_send_videos=is_open,
            can_send_documents=is_open, can_send_audios=is_open, can_send_voice_notes=is_open,
            can_send_video_notes=is_open, can_send_polls=is_open, can_send_other_messages=is_open),
            use_independent_chat_permissions=True)
        await ok(m)

    @command(r"^(قفل|باز ?کردن) (پورن|مخدر|خشونت)$", "owner")
    async def nsfw(m, bot, match):
        key = {"پورن": "porn", "مخدر": "drug", "خشونت": "violence"}[match[2]]
        await core.mput(m.chat.id, key, match[1] == "قفل")
        if key != "porn" and match[1] == "قفل":
            await core.mput(m.chat.id, "porn", True)
        await ok(m)

    @command(r"^حساسیت بررسی پورن (زیاد|کم)$", "owner")
    async def level(m, bot, match):
        await core.mput(m.chat.id, "threshold", 40 if match[1] == "زیاد" else 75)
        await ok(m)

    @command(r"(?s)^(مسدود|سکوت) (?!\d+$)(.+)$|^مسدود$")
    async def reason(m, bot, match):
        reply = m.reply_to_message
        if not reply or not reply.from_user or await core.is_admin(bot, m.chat.id, reply.from_user.id):
            return await m.reply("روی پیام یک عضو عادی ریپلای کن.")
        action, why = match[1] or "مسدود", match[2]
        if action == "مسدود":
            await bot.ban_chat_member(m.chat.id, reply.from_user.id)
        else:
            await bot.restrict_chat_member(m.chat.id, reply.from_user.id, ChatPermissions(can_send_messages=False))
        await m.answer(f"✅ {action}: {html.escape(reply.from_user.full_name)}"
                       + (f"\nدلیل: {html.escape(why)}" if why else ""))

    @command(r"^تنظیم متن (خوشامد|جوین اجباری|لفت بک)$")
    async def texts(m, bot, match):
        reply = m.reply_to_message
        if not reply or not reply.text:
            return await m.reply("روی متن موردنظر ریپلای کن.")
        text = re.sub(r"(?<![\w{])(gpname|name)(?![\w}])", r"{\1}", html.escape(reply.text))
        key = {"خوشامد": "welcome", "جوین اجباری": "jointext", "لفت بک": "bye"}[match[1]]
        await core.xput(m.chat.id, key, text)
        await ok(m)

    @command(r"^عملکرد (گروه|کاربر)$")
    async def report(m, bot, match):
        if match[1] == "گروه":
            row = (await db.run("SELECT COALESCE(SUM(n),0), COUNT(DISTINCT user_id), COUNT(DISTINCT day) "
                                "FROM stats WHERE chat_id=?", m.chat.id))[0]
            return await m.reply(f"📊 کل پیام‌ها: {row[0]}\nاعضای فعال: {row[1]}\nروزها: {row[2]}")
        if not m.reply_to_message:
            return await m.reply("روی پیام کاربر ریپلای کن.")
        user = m.reply_to_message.from_user
        total = (await db.run("SELECT COALESCE(SUM(n),0) FROM stats WHERE chat_id=? AND user_id=?",
                              m.chat.id, user.id))[0][0]
        warn = await db.run("SELECT n FROM warns WHERE chat_id=? AND user_id=?", m.chat.id, user.id)
        await m.reply(f"📊 {html.escape(user.full_name)}\nپیام‌ها: {total}\nاخطار: {warn[0][0] if warn else 0}")

    # white tags
    @command(r"^(?:تنظیم تگ سفید|SetWhiteTag|حذف تگ سفید|RemoveWhiteTag)(?: @(\w{4,}))?$", "owner")
    async def white_tag(m, bot, match):
        reply = m.reply_to_message
        tag = match[1] or (reply and reply.from_user and reply.from_user.username)
        if not tag:
            return await m.reply("یوزرنیم بده یا روی پیامش ریپلای کن.")
        tags = set((await core.xget(m.chat.id)).get("white", []))
        removing = match[0].startswith(("حذف", "Remove"))
        tags = tags - {tag.lower()} if removing else tags | {tag.lower()}
        await core.xput(m.chat.id, "white", list(tags))
        await ok(m)

    @command(r"^(لیست تگ سفید|WhiteTagList|پاکسازی لیست تگ سفید|ClearWhiteTagList)$", "owner")
    async def white_list(m, bot, match):
        if match[1].startswith(("پاکسازی", "Clear")):
            await core.xput(m.chat.id, "white", [])
            return await ok(m)
        await m.reply("\n".join("@" + t for t in (await core.xget(m.chat.id)).get("white", [])) or "خالیه.")

    # ranks and VIP
    RANKS = {"مالک": "owners", "مدیر": "mods"}

    @command(r"^(تنظیم مالک|ارتقا مالک|عزل مالک|افزودن مدیر|تنظیم مدیر|ادمین|ارتقا مقام|عزل مدیر|"
             r"ارتقا به (?:عضو )?ویژه|حذف از (?:عضو )?ویژه)(?: (\d+))?$")
    async def rank(m, bot, match):
        reply, action = m.reply_to_message, match[1]
        if not reply or not reply.from_user:
            return await m.reply("روی پیام کاربر ریپلای کن.")
        user, chat_id = reply.from_user.id, m.chat.id
        if "ویژه" in action:
            vip = set((await core.xget(chat_id))["vip"])
            vip = vip - {user} if action.startswith("حذف") else vip | {user}
            await core.xput(chat_id, "vip", list(vip))
            if match[2]:  # temporary VIP, in hours
                until = dict((await core.xget(chat_id)).get("vipuntil", {}))
                until[str(user)] = int(time.time()) + int(match[2]) * 3600
                await core.xput(chat_id, "vipuntil", until)
            return await ok(m)
        member = await bot.get_chat_member(chat_id, m.from_user.id)
        owners = (await core.xget(chat_id)).get("owners", [])
        if member.status != "creator" and ("مالک" in action or m.from_user.id not in owners):
            return await m.reply("دسترسی نداری.")
        key = "owners" if "مالک" in action else "mods"
        people = set((await core.xget(chat_id)).get(key, []))
        people = people - {user} if action.startswith("عزل") else people | {user}
        await core.xput(chat_id, key, list(people))
        await ok(m)

    @command(r"^لیست (صاحبان ارشد|مالکین|مدیران گروه|مدیران|اعضای ویژه)$")
    async def rank_list(m, bot, match):
        key = "vip" if "ویژه" in match[1] else "owners" if match[1] in ("صاحبان ارشد", "مالکین") else "mods"
        ids = (await core.xget(m.chat.id)).get(key, [])
        await m.reply("\n".join(f'<a href="tg://user?id={i}">{i}</a>' for i in ids) or "خالیه.")

    @command(r"^پاکسازی لیست مدیران$", "owner")
    async def clear_mods(m, bot, match):
        await core.xput(m.chat.id, "mods", [])
        await ok(m)

    @command(r"^(نجوا گروه|بازی) (فعال|غیرفعال)$")
    async def toggles(m, bot, match):
        await core.mput(m.chat.id, "games" if match[1] == "بازی" else "whisper", match[2] == "فعال")
        await ok(m)

    return router
