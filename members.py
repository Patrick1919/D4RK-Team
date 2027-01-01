"""D4RK Team - moderation replies, ranks, the user panel and per-user permissions"""
import html, os, re, time
from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, ChatPermissions, Message

from submenus import report_hit
from ui import GREEN, RED, back, btn, fa, kb, switch, title, who

OWNER_ID = int(os.getenv("OWNER_ID", "0"))
SUDO = {int(i) for i in os.getenv("SUDO_IDS", "").split(",") if i.strip().isdigit()}
NO_SEND = ChatPermissions(can_send_messages=False)
# per-user content permissions (lock keys); "filterword" lets someone use filtered words
CONTENT = [("photo", "عکس"), ("video", "فیلم"), ("gif", "گیف"), ("sticker", "استیکر"), ("voice", "ویس"),
           ("file", "فایل"), ("link", "لینک"), ("hashtag", "هشتگ"), ("username", "یوزرنیم"), ("forward", "فوروارد"),
           ("swear", "فحش"), ("filterword", "کلمه فیلتر"), ("english", "انگلیسی"), ("edittext", "ویرایش متن"),
           ("editmedia", "ویرایش رسانه"), ("foreign", "زبان‌های خارجی")]
ADMIN_USER_PERMS = [("link", "دریافت لینک"), ("tag", "تگ"), ("filter", "فیلتر"), ("exempt", "معاف"), ("ban", "مسدود"),
                    ("warn", "اخطار"), ("mute", "سکوت"), ("pin", "سنجاق"), ("free", "رهایی"), ("vip", "مجاز کردن"),
                    ("locks", "قفل‌ها"), ("purge", "پاکسازی"), ("panel", "پنل مدیریت"), ("info", "اطلاعات گروه"),
                    ("config", "پیکربندی")]
# command word -> action
COMMANDS = {
    "سکوت": "mute", "mute": "mute", "حذف سکوت": "unmute", "رفع سکوت": "unmute", "unmute": "unmute",
    "مسدود": "ban", "بن": "ban", "ban": "ban", "حذف مسدود": "unban", "رفع مسدود": "unban", "unban": "unban",
    "اخطار": "warn", "warn": "warn", "حذف اخطار": "unwarn", "unwarn": "unwarn", "اخراج": "kick", "kick": "kick",
    "تبچی": "tabchi", "حذف تبچی": "untabchi", "تبچی کلی": "gtabchi", "حذف تبچی کلی": "ungtabchi",
    "مالک": "owner+", "تنظیم مالک": "owner+", "ارتقا مالک": "owner+", "setowner": "owner+",
    "حذف مالک": "owner-", "عزل مالک": "owner-", "remowner": "owner-",
    "ترفیع": "promote", "promote": "promote", "عزل": "demote", "demote": "demote",
    "ادمین": "mod+", "افزودن مدیر": "mod+", "تنظیم مدیر": "mod+", "ارتقا مقام": "mod+", "عزل مدیر": "mod-",
    "تنظیم معاون": "deputy+", "setnazem": "deputy+", "حذف معاون": "deputy-", "عزل معاون": "deputy-",
    "remnazem": "deputy-",
    "ویژه": "vip+", "setvip": "vip+", "ارتقا به ویژه": "vip+", "ارتقا به عضو ویژه": "vip+",
    "حذف ویژه": "vip-", "demvip": "vip-", "حذف از ویژه": "vip-", "حذف از عضو ویژه": "vip-",
    "مدیریت": "honor+", "manage": "honor+", "حذف مدیریت": "honor-",
    "حذف لقب": "rank-", "delrank": "rank-", "حذف عنوان": "title-", "حذف عنوان متن": "title-",
    "remcustomtitle": "title-",
}
# commands that show or empty a list
SHOW = {"لیست سکوت": "muted", "mute list": "muted", "لیست مسدود": "banned", "ban list": "banned",
        "لیست اخطار": "warns", "لیست تبچی": "tabchi", "لیست مالکان": "owners", "لیست مالکین": "owners",
        "لیست صاحبان ارشد": "owners", "ownerlist": "owners", "لیست مدیران": "mods", "لیست مدیران گروه": "mods",
        "modlist": "mods", "لیست معاون ها": "deputies", "لیست معاونین": "deputies", "nazemlist": "deputies",
        "لیست ویژه": "vip", "لیست اعضای ویژه": "vip", "viplist": "vip", "لیست مدیران افتخاری": "honorary",
        "modlisttest": "honorary"}
CLEAR = {"پاکسازی لیست سکوت": "muted", "clean mutelist": "muted", "پاکسازی لیست مسدود": "banned",
         "clean banlist": "banned", "پاکسازی لیست اخطار": "warns", "پاکسازی لیست تبچی": "tabchi",
         "پاکسازی لیست مدیران": "mods", "پاکسازی اعضای ویژه": "vip", "پاکسازی لیست ویژه": "vip",
         "clean viplist": "vip"}
NAMES = {"muted": "سکوت", "banned": "مسدود", "warns": "اخطار", "tabchi": "تبچی", "owners": "مالکین",
         "mods": "مدیران", "deputies": "معاونین", "vip": "اعضای ویژه", "honorary": "مدیران افتخاری"}
# action -> (verb shown in errors, success sentence, header)
TEXTS = {
    "mute": ("سکوت کردن", "در حالت سکوت قرار گرفت.", "سکوت کاربر"),
    "unmute": ("", "از لیست سکوت حذف شد.", "حذف سکوت"),
    "ban": ("مسدود کردن", "مسدود شد.", "مسدود کاربر"),
    "unban": ("", "از لیست مسدود حذف شد.", "حذف مسدود"),
    "warn": ("اخطار دادن", "اخطار گرفت.", "اخطار کاربر"),
    "unwarn": ("", "اخطارهایش حذف شد.", "حذف اخطار"),
    "kick": ("اخراج کردن", "اخراج شد.", "اخراج کاربر"),
    "tabchi": ("تبچی کردن", "به لیست تبچی اضافه و مسدود شد.", "تبچی"),
    "untabchi": ("", "از لیست تبچی حذف شد.", "حذف تبچی"),
    "gtabchi": ("تبچی کلی کردن", "در همه گروه‌ها مسدود شد.", "تبچی کلی"),
    "ungtabchi": ("", "از لیست تبچی کلی حذف شد.", "حذف تبچی کلی"),
    "owner+": ("", "مالک ربات در این گروه شد.", "ارتقا مقام"), "owner-": ("", "از لیست مالکین حذف شد.", "عزل مقام"),
    "promote": ("", "به مقام مدیر ارتقا یافت.", "ارتقا مقام"), "demote": ("", "از مقام مدیریت عزل شد.", "عزل مقام"),
    "mod+": ("", "به مقام ادمین ربات ارتقا یافت.", "ارتقا مقام"), "mod-": ("", "از مدیران ربات حذف شد.", "عزل مقام"),
    "deputy+": ("", "به معاون ربات ارتقا یافت.", "ارتقا مقام"), "deputy-": ("", "از معاونت عزل شد.", "عزل مقام"),
    "vip+": ("", "عضو ویژه شد.", "عضو ویژه"), "vip-": ("", "از اعضای ویژه حذف شد.", "حذف ویژه"),
    "honor+": ("", "مدیر افتخاری شد.", "عضو افتخاری"), "honor-": ("", "از مدیران افتخاری حذف شد.", "حذف افتخاری"),
    "rank+": ("", "لقبش ثبت شد.", "لقب"), "rank-": ("", "لقبش حذف شد.", "لقب"),
    "title+": ("", "عنوانش تنظیم شد.", "عنوان"), "title-": ("", "عنوانش حذف شد.", "عنوان"),
}
LIMITING = {"mute", "ban", "warn", "kick", "tabchi", "gtabchi"}
OWNER_ONLY = {"owner+", "owner-", "promote", "demote", "mod+", "mod-", "deputy+", "deputy-", "honor+", "honor-",
              "title+", "title-"}
NOT_EDITABLE = ("• امکان عزل این ادمین وجود ندارد ، چون توسط خود ربات ادمین نشده است و تلگرام فقط اجازه ی عزل "
                "ادمین‌هایی را میدهد که ربات خودش آن‌ها را ادمین کرده باشد.")


def box(name, sentence, header, by, extra=""):
    return f"✓ کاربر 〚 {name} 〛 {sentence}\n┄┅┅━{header}━┅┅┄\n◈توسط : {by}{extra}"


def error(by, body):
    return f"△ کاربر عزیز : 〚 {by} 〛\n┄┅┅━خطا━┅┅┄\n🚫 {body}"


def setup(core):
    db, router = core.db, Router()

    async def xset(chat_id, key, user_id, on):
        ids = set((await core.xget(chat_id)).get(key, []))
        await core.xput(chat_id, key, sorted(ids | {user_id} if on else ids - {user_id}))

    async def global_list():
        rows = await db.run("SELECT user_id FROM gtabchi")
        return {r[0] for r in rows}

    async def role_of(bot, chat_id, user_id):
        member = await bot.get_chat_member(chat_id, user_id)
        x = await core.xget(chat_id)
        if member.status == "creator" or user_id in x.get("owners", []) or (OWNER_ID and user_id == OWNER_ID):
            return "مالک"
        if user_id in x.get("deputies", []) or user_id in x.get("seniors", []):
            return "معاون"
        if user_id in x.get("honorary", []):
            return None
        return "ادمین" if await core.is_admin(bot, chat_id, user_id) else None

    async def warn(bot, chat_id, user_id):
        """Returns (count, limit, punishment applied or None)."""
        n = (await db.run("INSERT INTO warns VALUES(?,?,1) ON CONFLICT(chat_id,user_id) "
                          "DO UPDATE SET n=n+1 RETURNING n", chat_id, user_id))[0][0]
        c = await core.mget(chat_id)
        limit = c.get("warn_limit", core.WARN_LIMIT)
        if n < limit:
            return n, limit, None
        await db.run("DELETE FROM warns WHERE chat_id=? AND user_id=?", chat_id, user_id)
        mode = c.get("warn_mode", "mute")
        if mode == "mute":
            await bot.restrict_chat_member(chat_id, user_id, NO_SEND)
        else:
            await bot.ban_chat_member(chat_id, user_id)
            if mode == "kick":
                await bot.unban_chat_member(chat_id, user_id)
        return n, limit, {"mute": "سکوت", "ban": "مسدود", "kick": "اخراج"}[mode]

    async def apply(bot, chat_id, action, user_id, arg=""):
        """Runs one action; returns an error text or an extra line for the reply."""
        kind, sign = action[:-1], action[-1]
        if action == "mute":
            until = timedelta(minutes=int(arg)) if arg.isdigit() else None
            await bot.restrict_chat_member(chat_id, user_id, NO_SEND, until_date=until)
            return None, f"\n◈مدت : {fa(arg)} دقیقه" if until else (f"\n◈دلیل : {html.escape(arg)}" if arg else "")
        if action == "unmute":
            await bot.restrict_chat_member(chat_id, user_id, (await bot.get_chat(chat_id)).permissions)
        elif action in ("ban", "kick"):
            await bot.ban_chat_member(chat_id, user_id)
            if action == "kick":
                await bot.unban_chat_member(chat_id, user_id)
            return None, f"\n◈دلیل : {html.escape(arg)}" if arg else ""
        elif action == "unban":
            await bot.unban_chat_member(chat_id, user_id, only_if_banned=True)
        elif action == "warn":
            n, limit, done = await warn(bot, chat_id, user_id)
            return None, f"\n◈اخطار : {fa(n)} از {fa(limit)}" + (f"\n◈به حد نصاب رسید : {done}" if done else "")
        elif action == "unwarn":
            await db.run("DELETE FROM warns WHERE chat_id=? AND user_id=?", chat_id, user_id)
        elif action in ("tabchi", "untabchi"):
            on = action == "tabchi"
            if on:
                await bot.ban_chat_member(chat_id, user_id)
            else:
                await bot.unban_chat_member(chat_id, user_id, only_if_banned=True)
            await xset(chat_id, "tabchi", user_id, on)
            if on:
                await core.count(chat_id, "tabchi", user_id)
        elif action in ("gtabchi", "ungtabchi"):
            on = action == "gtabchi"
            if on:
                await db.run("INSERT OR IGNORE INTO gtabchi VALUES(?)", user_id)
            else:
                await db.run("DELETE FROM gtabchi WHERE user_id=?", user_id)
            for (group_id,) in await db.run("SELECT chat_id FROM groups"):
                try:
                    if on:
                        await bot.ban_chat_member(group_id, user_id)
                    else:
                        await bot.unban_chat_member(group_id, user_id, only_if_banned=True)
                except TelegramAPIError:
                    pass
        elif kind in ("owner", "mod", "deputy"):
            await xset(chat_id, {"owner": "owners", "mod": "mods", "deputy": "deputies"}[kind], user_id, sign == "+")
        elif kind == "vip":
            await xset(chat_id, "vip", user_id, sign == "+")
            if sign == "+" and arg.isdigit():
                until = dict((await core.xget(chat_id)).get("vipuntil", {}))
                until[str(user_id)] = int(time.time()) + int(arg) * 3600
                await core.xput(chat_id, "vipuntil", until)
                return None, f"\n◈مدت : {fa(arg)} ساعت"
        elif action == "promote":
            await bot.promote_chat_member(chat_id, user_id, can_manage_chat=True, can_delete_messages=True,
                                          can_restrict_members=True, can_invite_users=True, can_pin_messages=True)
            await xset(chat_id, "honorary", user_id, False)
        elif action in ("demote", "honor-"):
            member = await bot.get_chat_member(chat_id, user_id)
            if member.status == "administrator":
                if not member.can_be_edited:
                    return NOT_EDITABLE, ""
                await bot.promote_chat_member(chat_id, user_id, can_manage_chat=False, can_delete_messages=False,
                                              can_restrict_members=False, can_invite_users=False,
                                              can_pin_messages=False)
            for key in ("mods", "honorary"):
                await xset(chat_id, key, user_id, False)
        elif action == "honor+":
            await bot.promote_chat_member(chat_id, user_id, can_manage_chat=True)
            await xset(chat_id, "honorary", user_id, True)
        elif kind == "rank":
            titles = dict((await core.xget(chat_id)).get("titles", {}))
            if sign == "+":
                titles[str(user_id)] = arg[:32]
            else:
                titles.pop(str(user_id), None)
            await core.xput(chat_id, "titles", titles)
        elif kind == "title":
            member = await bot.get_chat_member(chat_id, user_id)
            if member.status != "administrator" or not member.can_be_edited:
                return "• عنوان فقط برای ادمینی تنظیم می‌شود که خود ربات او را ادمین کرده باشد .", ""
            await bot.set_chat_administrator_custom_title(chat_id, user_id, arg[:16] if sign == "+" else "")
        core.admin_cache.pop(chat_id, None)
        return None, ""

    # ---------- text commands ----------
    group = F.chat.type.in_({"group", "supergroup"})
    alternatives = "|".join(map(re.escape, sorted(COMMANDS, key=len, reverse=True)))
    pattern = re.compile(rf"^({alternatives})(?: (.+))?$", re.I | re.S)
    titled = re.compile(r"^(تنظیم لقب|setrank|تنظیم عنوان متن|تنظیم عنوان|setcustomtitle) (.+)$", re.I)

    def parse(m):
        text = (m.text or "").strip()
        if text.lower() in SHOW or text.lower() in CLEAR:
            return None
        if match := titled.match(text):
            return ("rank+" if match[1].lower() in ("تنظیم لقب", "setrank") else "title+"), match[2].strip()
        if not (match := pattern.match(text)):
            return None
        action, arg = COMMANDS[match[1].lower()], (match[2] or "").strip()
        if arg.endswith(" ساعت"):
            arg = arg[:-5]
        # normal chat that merely starts with a command word is left alone
        if arg and not (arg.isdigit() or (action in ("mute", "ban") and m.reply_to_message)):
            return None
        return action, arg

    @router.message(group, F.text, lambda m: parse(m) is not None)
    async def command(m: Message, bot: Bot):
        chat_id = m.chat.id
        if await core.get_locks(chat_id) is None or not m.from_user or not await core.sender_is_admin(m, bot):
            return
        action, arg = parse(m)
        reply = m.reply_to_message
        by = who(m.from_user.id, m.from_user.first_name)
        if reply and reply.from_user and not reply.sender_chat:
            user_id, name = reply.from_user.id, reply.from_user.full_name
        elif arg.isdigit() and len(arg) >= 6:
            user_id, name, arg = int(arg), arg, ""
        else:
            return await m.reply("روی پیام کاربر ریپلای کن.")
        try:
            anonymous = bool(m.sender_chat)
            if action in OWNER_ONLY and not (anonymous or await core.is_owner(bot, chat_id, m.from_user.id)):
                return await m.reply(error(by, "این دستور مخصوص مالک گروه است !"))
            if action in ("gtabchi", "ungtabchi") and m.from_user.id != OWNER_ID:
                return await m.reply(error(by, "تبچی کلی فقط مخصوص رئیس ربات است !"))
            verb, sentence, header = TEXTS[action]
            if action in LIMITING:
                role = "ربات" if user_id == bot.id else await role_of(bot, chat_id, user_id)
                if role:
                    return await m.reply(error(by, f"کاربر 〚 {who(user_id, name)} 〛 {role} گروه می باشد\n"
                                                   f"امکان {verb} ندارید!"))
            failure, extra = await apply(bot, chat_id, action, user_id, arg)
            if failure:
                return await m.reply(failure)
            await m.reply(box(who(user_id, name), sentence, header, by, extra))
        except TelegramAPIError as e:
            core.log.warning("command %s: %s", action, e)
            await m.reply(error(by, "انجام نشد . دسترسی‌های ربات را بررسی کنید !"))

    async def listed(chat_id, key):
        if key == "warns":
            rows = await db.run("SELECT user_id, n FROM warns WHERE chat_id=?", chat_id)
            return [f"{who(u)} : {fa(n)}" for u, n in rows]
        return [who(u) for u in (await core.xget(chat_id)).get(key, [])]

    @router.message(group, lambda m: (m.text or "").strip().lower() in SHOW | CLEAR)
    async def lists(m: Message, bot: Bot):
        chat_id, text = m.chat.id, m.text.strip().lower()
        if await core.get_locks(chat_id) is None or not await core.sender_is_admin(m, bot):
            return
        if text in SHOW:
            key = SHOW[text]
            entries = await listed(chat_id, key)
            body = "\n".join(entries[:60]) if entries else "• لیست خالی است !"
            return await m.reply(f"• لیست {NAMES[key]} :\n\n{body}")
        if not (m.sender_chat or await core.is_owner(bot, chat_id, m.from_user.id)):
            return await m.reply("فقط مالک گروه")
        key = CLEAR[text]
        done = await core.clear_list(bot, chat_id, key)
        await m.reply(f"✓ لیست {NAMES[key]} پاکسازی شد ( {fa(done)} مورد ) .")

    @router.message(group, F.text.regexp(r"^(قوانین|تنظیم قوانین)$"))
    async def rules(m: Message, bot: Bot):
        if await core.get_locks(m.chat.id) is None:
            return
        if m.text == "قوانین":
            return await m.reply((await core.xget(m.chat.id)).get("rules") or "قوانینی ثبت نشده است .")
        if not await core.sender_is_admin(m, bot):
            return
        if not (m.reply_to_message and m.reply_to_message.text):
            return await m.reply("روی متن قوانین ریپلای کن.")
        await core.xput(m.chat.id, "rules", html.escape(m.reply_to_message.text))
        await m.reply("✓ قوانین ذخیره شد .")

    # ---------- user panel ----------
    async def status(bot, chat_id, uid):
        x, c = await core.xget(chat_id), await core.mget(chat_id)
        member = await bot.get_chat_member(chat_id, uid)
        yes = lambda v: "بله ✓" if v else "خیر ✗"
        warns = await db.run("SELECT n FROM warns WHERE chat_id=? AND user_id=?", chat_id, uid)
        added = await db.run("SELECT n FROM adds WHERE chat_id=? AND user_id=?", chat_id, uid)
        muted = member.status == "restricted" and not member.can_send_messages
        media_muted = muted or (member.status == "restricted" and not member.can_send_photos) \
            or all(k in x.get("userdeny", {}).get(str(uid), []) for k in ("photo", "video"))
        text = (f"❂ نمایش وضعیت کاربر {who(uid, member.user.full_name)}\n\n━━ وضعیت محدودیت ━━\n"
                f"✯ لیست تبچی : {yes(uid in x.get('tabchi', []))}\n✯ تبچی کلی : {yes(uid in await global_list())}\n"
                f"✯ مسدود : {yes(member.status == 'kicked')}\n✯ سکوت : {yes(muted)}\n"
                f"✯ سکوت رسانه : {yes(media_muted)}\n"
                f"✯ اخطار کاربر : {fa(warns[0][0] if warns else 0)} از {fa(c.get('warn_limit', core.WARN_LIMIT))}\n"
                f"✯ اد اجباری : {'معاف' if uid in x.get('free_add', []) else ('فعال' if x['add'] else 'غیرفعال')}\n"
                f"✯ تعداد اد اجباری : {fa(added[0][0] if added else 0)}\n\n━━ وضعیت مقامی ━━\n"
                f"• رئیس ربات : {yes(uid == OWNER_ID)}\n• سودو : {yes(uid in SUDO)}\n"
                f"• مالک گروه : {yes(member.status == 'creator')}\n• مالک ارشد : {yes(uid in x.get('owners', []))}\n"
                f"• معاون : {yes(uid in x.get('deputies', []))}\n"
                f"• ادمین : {yes(member.status == 'administrator' or uid in x.get('mods', []))}\n"
                f"• عضو ویژه : {yes(uid in x['vip'])}\n\n"
                f"• لقب کاربر : {html.escape(x.get('titles', {}).get(str(uid), 'ندارد'))}")
        return text, member

    async def view(bot, chat_id, name, uid):
        if name == "s":
            text, _ = await status(bot, chat_id, uid)
            return text, kb([[btn("• پنل مدیریت کاربر", f"u:m:{uid}", GREEN)], [btn("بستن ↺", "close")]])
        x = await core.xget(chat_id)
        member = await bot.get_chat_member(chat_id, uid)
        head = f"• کاربر : {who(uid, member.user.full_name)}\n• آیدی : <code>{uid}</code>"
        if name == "m":
            return title("مدیریت کاربر", head), kb([
                [btn("تنظیم دسترسی", f"u:c:{uid}"), btn("تنظیم ادمین", f"u:a:{uid}")],
                [btn("ارتقا و عزل مقام", f"u:r:{uid}", GREEN), btn("دسترسی ویژه", f"u:v:{uid}", GREEN)],
                back(f"u:s:{uid}"), [btn("بستن ⊵", "close")]])
        if name == "r":
            muted = member.status == "restricted" and not member.can_send_messages
            roles = [("owner", "مالک گروه", uid in x.get("owners", [])),
                     ("deputy", "معاون گروه", uid in x.get("deputies", [])),
                     ("admin", "مدیر گروه", member.status == "administrator"),
                     ("mod", "ادمین مخفی ( فقط ربات )", uid in x.get("mods", [])),
                     ("vip", "ویژه", uid in x["vip"]),
                     ("limited", "محدود از همه", len(x.get("userdeny", {}).get(str(uid), [])) >= len(CONTENT) - 1),
                     ("muted", "کاربر سکوت", muted)]
            rows = [[btn(f"• {label} : {'✓' if on else '✗'}", f"u:t:{key}:{uid}", GREEN if on else RED)]
                    for key, label, on in roles]
            return title("ارتقا و عزل", head), kb(rows + [back(f"u:m:{uid}")])
        if name == "c":
            deny, free = x.get("userdeny", {}).get(str(uid), []), x.get("wordfree", [])
            cells = []
            for key, label in CONTENT:
                ok = uid in free if key == "filterword" else key not in deny
                cells.append(btn(f"{label} : {'مجاز ✓' if ok else 'غیرمجاز ✗'}", f"u:p:{key}:{uid}",
                                 GREEN if ok else RED))
            rows = [cells[i:i + 2] for i in range(0, len(cells), 2)]
            return title("دسترسی ارسال", head), kb(rows + [back(f"u:m:{uid}")])
        if name == "a":
            off = x.get("useradm", {}).get(str(uid), [])
            cells = [btn(f"{label} : {'✗' if key in off else '✓'}", f"u:q:{key}:{uid}", RED if key in off else GREEN)
                     for key, label in ADMIN_USER_PERMS]
            rows = [cells[i:i + 2] for i in range(0, len(cells), 2)]
            return title("تنظیم ادمین", head + "\n\n• دسترسی این مدیر به دستورهای ربات ."), kb(rows + [back(f"u:m:{uid}")])
        return title("دسترسی ویژه", head), kb([
            switch("عضو ویژه", uid in x["vip"], f"u:t:vip:{uid}"),
            switch("معاف از عضویت اجباری", uid in x.get("free_join", []), f"u:t:freejoin:{uid}"),
            switch("معاف از اد اجباری", uid in x.get("free_add", []), f"u:t:freeadd:{uid}"),
            back(f"u:m:{uid}")])

    @router.message(group, F.text == "پنل کاربر")
    async def open_panel(m: Message, bot: Bot):
        if await core.get_locks(m.chat.id) is None or not await core.sender_is_admin(m, bot):
            return
        target = m.reply_to_message.from_user if m.reply_to_message else None
        if not target:
            return await m.reply("روی پیام کاربر ریپلای کن.")
        text, markup = await view(bot, m.chat.id, "s", target.id)
        core.keep_open(await m.reply(text, reply_markup=markup))

    @router.callback_query(F.data.startswith("u:"))
    async def click(c: CallbackQuery, bot: Bot):
        chat_id, actor = c.message.chat.id, c.from_user.id
        if not await core.is_admin(bot, chat_id, actor) or await core.get_locks(chat_id) is None:
            return await c.answer("کاربر عزیز اشتباه میزنی :(", show_alert=True)
        _, act, *rest = c.data.split(":")
        uid = int(rest[-1])
        toast = None
        try:
            if act in ("t", "p", "q"):
                key = rest[0]
                if key == "muted":
                    if not await core.allowed(bot, chat_id, actor, "mute"):
                        return await c.answer("دسترسی سکوت نداری.", show_alert=True)
                elif not await core.is_owner(bot, chat_id, actor):
                    return await c.answer("◆ صرفا مالک گروه اجازه‌ی تغییر دارد !", show_alert=True)
                x = await core.xget(chat_id)
                member = await bot.get_chat_member(chat_id, uid)
                if act == "p":
                    name = "c"
                    if key == "filterword":
                        await xset(chat_id, "wordfree", uid, uid not in x.get("wordfree", []))
                    else:
                        deny = dict(x.get("userdeny", {}))
                        deny[str(uid)] = sorted(set(deny.get(str(uid), [])) ^ {key})
                        await core.xput(chat_id, "userdeny", deny)
                elif act == "q":
                    name = "a"
                    off = dict(x.get("useradm", {}))
                    off[str(uid)] = sorted(set(off.get(str(uid), [])) ^ {key})
                    await core.xput(chat_id, "useradm", off)
                elif key in ("freejoin", "freeadd"):
                    name, store = "v", {"freejoin": "free_join", "freeadd": "free_add"}[key]
                    await xset(chat_id, store, uid, uid not in x.get(store, []))
                else:
                    name = "r"
                    if key in ("muted", "limited") and await role_of(bot, chat_id, uid):
                        return await c.answer("این کاربر جزو مقام‌داران است !", show_alert=True)
                    failure = None
                    if key == "muted":
                        muted = member.status == "restricted" and not member.can_send_messages
                        await apply(bot, chat_id, "unmute" if muted else "mute", uid)
                        toast = "سکوت کاربر برداشته شد !" if muted else "کاربر سکوت شد !"
                    elif key == "limited":
                        deny = dict(x.get("userdeny", {}))
                        full = len(deny.get(str(uid), [])) >= len(CONTENT) - 1
                        deny[str(uid)] = [] if full else [k for k, _ in CONTENT if k != "filterword"]
                        await core.xput(chat_id, "userdeny", deny)
                    elif key == "admin":
                        failure, _ = await apply(bot, chat_id, "demote" if member.status == "administrator"
                                                 else "promote", uid)
                        toast = "انجام شد !"
                    else:
                        store = {"owner": "owners", "deputy": "deputies", "mod": "mods", "vip": "vip"}[key]
                        on = uid not in x.get(store, [])
                        await xset(chat_id, store, uid, on)
                        label = {"owner": "مالک", "deputy": "معاون", "mod": "ادمین", "vip": "عضو ویژه"}[key]
                        toast = f"کاربر به {label} ربات ارتقا یافت!" if on else f"کاربر از {label} عزل شد!"
                    if failure:
                        return await c.answer(failure[:200], show_alert=True)
                    core.admin_cache.pop(chat_id, None)
                core.report(bot, c.message.chat, c.from_user, f"دسترسی/مقام کاربر {uid} تغییر کرد .")
            else:
                name = act
            text, markup = await view(bot, chat_id, name, uid)
            await c.message.edit_text(text, reply_markup=markup)
        except TelegramAPIError as e:
            if "not modified" not in str(e):
                core.log.warning("user panel: %s", e)
                return await c.answer("انجام نشد. دسترسی‌های ربات رو چک کن.", show_alert=True)
        await c.answer(toast, show_alert=bool(toast))

    # ---------- per message ----------
    async def middleware(handler, m: Message, data):
        if m.chat.type not in ("group", "supergroup") or await core.get_locks(m.chat.id) is None \
                or await core.expired(m.chat.id):
            return await handler(m, data)
        bot, chat_id = data["bot"], m.chat.id
        try:
            joined = [u for u in m.new_chat_members or [] if not u.is_bot]
            if joined:
                banned = await global_list()
                for u in joined:
                    if u.id in banned or u.id in (await core.xget(chat_id)).get("tabchi", []):
                        await bot.ban_chat_member(chat_id, u.id)
            user = m.from_user
            if user and not m.sender_chat and not m.is_automatic_forward and not joined \
                    and not await core.sender_is_admin(m, bot) and user.id not in (await core.xget(chat_id))["vip"]:
                c = await core.mget(chat_id)
                reason = report_hit(core.text_of(m), c.get("ar_cats", []), c.get("ar_words", []))
                if reason:
                    await core.removed(m, bot, f"محتوای گزارش‌شدنی ( {reason} )")
                    await m.delete()
                    mode = c.get("ar_mode") or "delete"
                    if mode == "mute":
                        await bot.restrict_chat_member(chat_id, user.id, NO_SEND)
                    elif mode == "ban":
                        await bot.ban_chat_member(chat_id, user.id)
                    await m.answer(f"🛡 پیام {who(user.id, user.full_name)} حذف شد ( ضد ریپورت : {reason} ) .")
                    return
        except TelegramAPIError as e:
            core.log.warning("members %s: %s", chat_id, e)
        return await handler(m, data)

    core.member_apply = apply

    async def init():
        await db.run("CREATE TABLE IF NOT EXISTS gtabchi(user_id INTEGER PRIMARY KEY)")

    return router, middleware, init
