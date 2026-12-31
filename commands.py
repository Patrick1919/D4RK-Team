"""D4RK Team - text commands taken from the reference commands channel"""
import html, re, unicodedata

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
                                 m.caption_entities or []) or re.search(r"[$€£¥₿]", core.text_of(m))),
                     "hyperlink": ("هایپرلینک", lambda m: any(e.type == "text_link" for e in m.entities or
                                   m.caption_entities or [])),
                     "weblink": ("لینک وب", lambda m: any(not re.search(r"(t|telegram)\.me/", u) for u in re.findall(
                                 r"(?i)(?:https?://|www\.)\S+", core.text_of(m))))})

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
        locking = match[1] in ("قفل", "Lock")
        key = "everything" if key == "allmedia" else key
        if core.is_on(locks, key) != locking:
            core.toggle_lock(locks, key)
        await core.save_locks(chat_id, locks)
        key = "allmedia" if key == "everything" else key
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

    @command(r"^(نجوا گروه|بازی) (فعال|غیرفعال)$")
    async def toggles(m, bot, match):
        await core.mput(m.chat.id, "games" if match[1] == "بازی" else "whisper", match[2] == "فعال")
        await ok(m)

    return router
