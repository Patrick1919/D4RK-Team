"""D4RK Team - the management mini app (Telegram Web App), owner of the group only"""
import asyncio, hashlib, hmac, html, json, os, time
from pathlib import Path
from urllib.parse import parse_qsl

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, ChatPermissions, User, WebAppInfo
from aiohttp import web

from mgmt import CHOICES, DEF, LIMITS
from submenus import MODES, PERMS, REPORT, REPORT_MODES, SERVICES
from ui import btn, kb

PAGE = Path(__file__).with_name("webapp.html")
STAFF = {"owners": "مالک‌ها", "seniors": "مالک ارشد", "deputies": "معاون‌ها", "mods": "مدیرها", "vip": "ویژه‌ها"}
ADS = ["link", "username", "hashtag", "forward", "channelpost"]
# lock categories shown as chips
CATEGORIES = {
    "لینک و تبلیغ": ["link", "weblink", "hyperlink", "username", "hashtag", "mention", "phone", "buttons", "inline"],
    "فوروارد": ["forward", "fwdchannel", "fwdhidden", "fwduser", "channelpost"],
    "رسانه": ["photo", "video", "gif", "sticker", "animsticker", "voice", "music", "file", "videonote", "story",
              "paid", "livephoto", "spoiler", "editmedia"],
}
REPORT_NOTES = {"scam": "درآمد تضمینی ، ایردراپ ، درخواست کد تایید و رمز", "adult": "تبلیغ سکس‌چت و پورن",
                "goods": "فروش سلاح ، مواد ، مدرک و کارت بانکی", "personal": "شماره کارت ، شبا و کد ملی",
                "film": "دانلود فیلم و سریال"}
TOP = {"weblink": "لینک وب", "hyperlink": "هایپرلینک"}


def num(key, label, low, high, store="m", note=""):
    return {"key": key, "label": label, "type": "num", "min": low, "max": high, "store": store, "note": note}


def choice(key, label, options, store="m"):
    return {"key": key, "label": label, "type": "choice", "options": options, "store": store}


def flag(key, label, store="m", note=""):
    return {"key": key, "label": label, "type": "bool", "store": store, "note": note}


def text(key, label, store="x"):
    return {"key": key, "label": label, "type": "text", "store": store}


# the "full panel" tab: everything the bot's own buttons can set
FULL = [
    ("ضد تبچی", [flag("captcha", "وضعیت تبچی"), flag("biolink", "آنتی بیولینک"),
                 choice("tab_mode", "حالت تبچی", CHOICES["tab_mode"]),
                 num("tab_clean", "پاک شدن گزارش (ثانیه)", *LIMITS["tab_clean"])]),
    ("ضد خیانت", [flag("betray", "قفل خیانت"), num("betray_window", "زمان بررسی (ثانیه)", *LIMITS["betray_window"]),
                  num("betray_count", "تعداد بررسی", *LIMITS["betray_count"]),
                  choice("betray_mode", "واکنش", CHOICES["betray_mode"]),
                  choice("betray_cases", "موارد خیانت", CHOICES["betray_cases"])]),
    ("پنل ممنوعیت", [flag("ban_on", "وضعیت ممنوعیت"), choice("ban_mode", "حالت", CHOICES["ban_mode"]),
                     num("ban_clean", "پاک شدن گزارش (ثانیه)", *LIMITS["ban_clean"])]),
    ("قفل خودکار", [flag("night_on", "وضعیت", "v"), num("night_start", "ساعت شروع", 0, 23, "v"),
                    num("night_end", "ساعت پایان", 0, 23, "v")]),
    ("جوین و اد اجباری", [text("channel", "کانال عضویت اجباری ( @channel ، خالی = خاموش )"),
                          text("jointext", "متن عضویت"), num("add", "تعداد اد اجباری", 0, 100, "x")]),
    ("زمان‌ها", [num("temp", "رسانه موقت (دقیقه)", 0, 1440), num("temptext", "متن موقت (دقیقه)", 0, 1440),
                 num("limit", "لیمیت پیام روزانه", 0, 100000), num("welcome_del", "پاک شدن خوشامد (ثانیه)", 0, 3600, "x"),
                 num("selfdel", "پاک شدن پیام ربات (ثانیه)", 0, 3600),
                 num("autoclean", "پاکسازی خودکار (هر چند ساعت)", 0, 24)]),
    ("اخطار و مجازات", [num("warn_limit", "تعداد اخطار", *LIMITS["warn_limit"]),
                        choice("warn_mode", "حالت اخطار", CHOICES["warn_mode"]),
                        choice("mute_for", "مدت سکوت", CHOICES["mute_for"]),
                        choice("ban_for", "مدت مسدود", CHOICES["ban_for"]),
                        choice("floodmode", "واکنش فلود", MODES, "x"), choice("longmode", "واکنش پیام طولانی", MODES, "x"),
                        num("long", "حداکثر طول پیام (۰ = خاموش)", 0, 100000, "x")]),
    ("سایر", [flag("thief", "ضد ممبر دزد"), flag("sender", "ضد سندر"), flag("sms", "سامانه پیامکی"),
              flag("games", "بازی"), flag("dellog", "گزارش حذف"), flag("actlog", "گزارش مالک"),
              flag("panelreport", "گزارش پنل به پیوی"), flag("leftlog", "گزارش لفت ممبر"), flag("nrip", "نریپ"),
              text("name_text", "متن تایمر نام", "m"), text("bio_text", "متن تایمر بیو", "m")]),
]
FIELDS = {f["key"]: f for _, fields in FULL for f in fields}
for f in (flag("chain", "زنجیره‌ی تبلیغ"), flag("susp", "کپچا مشکوک‌ها"), flag("trial", "دوره آزمایشی"),
          num("captcha_min", "مهلت کپچا", *LIMITS["captcha_min"]), num("trial_h", "طول دوره", *LIMITS["trial_h"]),
          num("flood", "حداکثر پیام در ۱۰ ثانیه", 0, 100, "x"), choice("ar_mode", "واکنش", REPORT_MODES),
          text("welcome", "متن خوشامد"), text("bye", "متن لفت بک"), text("rules", "قوانین گروه")):
    FIELDS[f["key"]] = f
DEFAULTS = DEF | {"games": True, "panelreport": True, "floodmode": "mute", "longmode": "delete", "ar_mode": "delete"}
# key -> (group, label, note) for the on/off switches
SWITCHES = {
    "group": ("قفل‌های کلی گروه", "قفل کل گروه", "هیچ پیامی از کاربران عادی پذیرفته نمی‌شود"),
    "media": ("قفل‌های کلی گروه", "قفل همه‌ی رسانه‌ها", "عکس ، فیلم ، گیف ، ویس ، موزیک و استیکر"),
    "ads": ("قفل‌های کلی گروه", "قفل تبلیغات", "لینک ، فوروارد ، هشتگ ، یوزرنیم و پست کانال"),
    "invite": ("قفل‌های کلی گروه", "قفل عضوگیری", "هیچ کاربری عضو جدید اضافه نکند"),
    "joinlock": ("قفل‌های کلی گروه", "قفل ورود", "هر کسی وارد شود مسدود می‌شود"),
    "flood": ("قفل‌های کلی گروه", "پیام رگباری (فلود)", ""),
    "cmdlock": ("قفل‌های کلی گروه", "قفل دستورات", "کاربران عادی دستورهای فان را اجرا نکنند"),
    **{f"svc:{k}": ("پیام‌های سرویس", f"حذف سرویس {v}", "") for k, v in SERVICES.items()},
    "panel_all": ("مدیریت", "پنل برای همه‌ی مدیران", "خاموش = فقط مالک"),
    "limit_vip": ("مدیریت", "اعمال محدودیت روی ویژه‌ها", ""),
    "welcome": ("امکانات دیگر", "خوش‌آمدگویی", ""),
    "welcome_link": ("امکانات دیگر", "دکمه‌ی لینک زیر پیام خوش‌آمد", ""),
    "bye": ("امکانات دیگر", "لفت بک", "پیام هنگام خروج عضو"),
    "pvwarn": ("امکانات دیگر", "هشدار خصوصی", "پیام «حذف شد» فقط برای خود فرد"),
    "name_timer": ("امکانات دیگر", "تایمر ساعت روی نام گروه", ""),
    "bio_timer": ("امکانات دیگر", "تایمر ساعت روی بیوی گروه", ""),
    "swearvoice": ("امکانات دیگر", "تشخیص فحش در ویس", "نیاز به سرویس تشخیص گفتار"),
}


def user_of(init_data, token, max_age=86400):
    """The Telegram user who opened the app, or None if the signature is wrong or old."""
    fields = dict(parse_qsl(init_data or "", keep_blank_values=True))
    received = fields.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    try:
        if not hmac.compare_digest(expected, received) or time.time() - int(fields["auth_date"]) > max_age:
            return None
        return json.loads(fields["user"])
    except (KeyError, ValueError):
        return None


def setup(core):
    router, names = Router(), {}

    @router.callback_query(F.data == "w:open")
    async def open_app(c: CallbackQuery, bot: Bot):
        chat = c.message.chat
        if not await core.is_admin(bot, chat.id, c.from_user.id) or not await core.is_owner(bot, chat.id, c.from_user.id):
            return await c.answer("این پنل فقط برای مالک همین گروه باز می‌شود .", show_alert=True)
        if not core.BASE_URL:
            return await c.answer("مینی‌اپ فقط وقتی ربات روی سرور (Render) اجرا شود کار می‌کند.", show_alert=True)
        try:
            await bot.send_message(
                c.from_user.id,
                f"🎛 <b>پنل مدیریت مینی اپ</b>\n\n• گروه : {html.escape(chat.title or '')}\n• آیدی : <code>{chat.id}</code>\n\n"
                "با دکمه‌ی زیر وارد پنل شوید ؛ قفل‌ها ، تنظیمات ، فیلترها ، دسترسی‌های گروه و کاربران همین گروه را "
                "از آنجا مدیریت کنید .\n≑ این پنل فقط برای مالک همین گروه باز می‌شود .",
                reply_markup=kb([[btn("🎛 ورود به پنل مینی اپ", web_app=WebAppInfo(
                    url=f"{core.BASE_URL}/app?c={chat.id}"))]]))
        except TelegramAPIError:
            return await c.answer("اول ربات رو تو پیوی استارت کن.", show_alert=True)
        await c.answer("✓ دکمه‌ی ورود به تنظیمات هوشمند به پیوی شما ارسال شد", show_alert=True)

    async def profile(bot, chat_id, user_id):
        if user_id not in names:
            try:
                u = (await bot.get_chat_member(chat_id, user_id)).user
                names[user_id] = {"name": u.full_name, "username": u.username}
            except TelegramAPIError:
                return {"id": str(user_id), "name": str(user_id), "username": None}
            if len(names) > 3000:
                names.pop(next(iter(names)))
        return {"id": str(user_id), **names[user_id]}

    def value_of(field, x, m):
        key, store = field["key"], field["store"]
        if store == "v":
            night = x["night"] or [23, 7]
            return {"night_on": bool(x["night"]), "night_start": night[0], "night_end": night[1]}[key]
        value = (x if store == "x" else m).get(key, DEFAULTS.get(key))
        if field["type"] == "text":
            return html.unescape(value or "")
        if field["type"] == "choice":
            return str(value or DEFAULTS.get(key))
        return bool(value) if field["type"] == "bool" else value or 0

    def switch_on(key, x, m, locks, perms):
        if key == "group":
            return not perms.can_send_messages
        if key == "invite":
            return not perms.can_invite_users
        if key == "media":
            return core.is_on(locks, "everything")
        if key == "ads":
            return all(k in locks for k in ADS)
        if key == "flood":
            return bool(x["flood"])
        if key.startswith("svc:"):
            return key[4:] in m.get("svc", [])
        if key == "panel_all":
            return "panel" not in m.get("adm_off", DEF["adm_off"])
        if key == "welcome":
            return bool(x["welcome"]) and x.get("welcome_on", True)
        if key == "welcome_link":
            return bool(x.get("welcome_link"))
        if key == "bye":
            return bool(x["bye"])
        return bool(m.get(key, DEFAULTS.get(key)))

    async def state(bot, chat_id):
        chat = await bot.get_chat(chat_id)
        x, m, locks = await core.xget(chat_id), await core.mget(chat_id), await core.get_locks(chat_id)
        admins = await bot.get_chat_administrators(chat_id)
        for a in admins:
            names[a.user.id] = {"name": a.user.full_name, "username": a.user.username}
        lists = {key: list(x.get(key, [])) for key in STAFF}
        lists["mods"] += [a.user.id for a in admins if a.status != "creator" and a.user.id not in lists["mods"]]
        everyone = list(dict.fromkeys(i for ids in lists.values() for i in ids[:40]))
        people = dict(zip(everyone, await asyncio.gather(*(profile(bot, chat_id, i) for i in everyone))))
        perms = chat.permissions or ChatPermissions()
        # what raises the security score, and what to suggest when it is off
        goals = [("lock:link", "قفل لینک", "link" in locks), ("lock:username", "قفل یوزرنیم", "username" in locks),
                 ("lock:forward", "قفل فوروارد", "forward" in locks), ("lock:bot", "قفل ربات", "bot" in locks),
                 ("lock:hyperlink", "قفل هایپرلینک", "hyperlink" in locks), ("lock:attack", "قفل اتک", "attack" in locks),
                 ("set:biolink", "لینک در بیو", bool(m.get("biolink"))), ("set:captcha", "احراز هویت اعضا", bool(m.get("captcha"))),
                 ("set:betray", "ضد خیانت", bool(m.get("betray"))), ("set:porn", "ضد پورن", bool(m.get("porn")))]
        content = [{"key": k, "label": TOP.get(k, label), "mode": locks.get(k),
                    "cat": next((c for c, keys in CATEGORIES.items() if k in keys), "سایر")}
                   for k, (label, _) in core.ALL.items() if k != "allmedia"]
        order = {k: i for i, k in enumerate([k for keys in CATEGORIES.values() for k in keys])}
        content.sort(key=lambda item: order.get(item["key"], 999))
        count = await bot.get_chat_member_count(chat_id)
        return {
            "title": chat.title, "id": str(chat_id), "members": count,
            "credit": max(0, int((x["expire"] - time.time()) / 86400)) if os.getenv("SUBSCRIPTION") else None,
            "link": x.get("invite"),
            "security": round(100 * sum(g[2] for g in goals) / len(goals)),
            "suggest": [{"id": i, "label": label} for i, label, done in goals if not done],
            "locks": content, "modes": core.MODES,
            "switches": [{"key": k, "group": g, "label": label, "note": note,
                          "on": switch_on(k, x, m, locks, perms)} for k, (g, label, note) in SWITCHES.items()],
            "fields": {k: value_of(f, x, m) for k, f in FIELDS.items()},
            "full": [{"title": t, "fields": [{k: v for k, v in f.items() if k != "store"} for f in fields]}
                     for t, fields in FULL],
            "porn": {"ready": bool(os.getenv("SIGHTENGINE_USER") and os.getenv("SIGHTENGINE_SECRET")),
                     "porn": bool(m.get("porn")), "drug": bool(m.get("drug")), "violence": bool(m.get("violence"))},
            "report": [{"key": k, "label": v[0], "note": REPORT_NOTES[k], "on": k in m.get("ar_cats", [])}
                       for k, v in REPORT.items()],
            "reportModes": REPORT_MODES,
            "words": x["words"], "reportWords": m.get("ar_words", []), "banWords": m.get("banwords", []),
            "perms": [{"key": k, "label": label, "on": bool(getattr(perms, k))} for k, label in PERMS.items()],
            "staff": [{"key": k, "label": label, "people": [people[i] for i in lists[k][:40]]} for k, label in STAFF.items()],
            "counts": {"muted": len(x.get("muted", [])), "banned": len(x.get("banned", [])),
                       "staff": len(set(lists["mods"]) | set(lists["deputies"])), "vip": len(lists["vip"])},
            "history": m.get("history", []), "helper": bool(core.helper_ready()),
        }

    async def set_permission(bot, chat_id, keys, allowed):
        perms = (await bot.get_chat(chat_id)).permissions.model_dump()
        for key in keys:
            perms[key] = allowed
        await bot.set_chat_permissions(chat_id, ChatPermissions(**perms), use_independent_chat_permissions=True)

    async def set_switch(bot, chat_id, key, on):
        x, m = await core.xget(chat_id), await core.mget(chat_id)
        if key == "group":
            await set_permission(bot, chat_id, [k for k in PERMS if k.startswith("can_send")]
                                 + ["can_send_video_notes", "can_send_other_messages"], not on)
        elif key == "invite":
            await set_permission(bot, chat_id, ["can_invite_users"], not on)
        elif key in ("media", "ads"):
            locks = dict(await core.get_locks(chat_id))
            if key == "media":
                if core.is_on(locks, "everything") != on:
                    core.toggle_lock(locks, "everything")
            else:
                for k in ADS:
                    if on:
                        locks.setdefault(k, "delete")
                    else:
                        locks.pop(k, None)
            await core.save_locks(chat_id, locks)
        elif key == "flood":
            await core.xput(chat_id, "flood", (x["flood"] or 8) if on else 0)
        elif key.startswith("svc:"):
            kinds = set(m.get("svc", []))
            await core.mput(chat_id, "svc", sorted(kinds | {key[4:]} if on else kinds - {key[4:]}))
        elif key == "panel_all":
            off = set(m.get("adm_off", DEF["adm_off"]))
            await core.mput(chat_id, "adm_off", sorted(off - {"panel"} if on else off | {"panel"}))
        elif key == "welcome":
            if on and not x["welcome"]:
                await core.xput(chat_id, "welcome", "سلام {name} ، به {gpname} خوش آمدی .")
            await core.xput(chat_id, "welcome_on", on)
        elif key == "welcome_link":
            await core.xput(chat_id, "welcome_link", on)
            if on:
                await core.main_link(bot, chat_id)
        elif key == "bye":
            await core.xput(chat_id, "bye", (x["bye"] or "{name} از {gpname} رفت .") if on else "")
        else:
            if key == "swearvoice" and on and not core.stt_ready():
                return "برای این گزینه STT_URL ، STT_KEY و STT_MODEL لازم است"
            await core.mput(chat_id, key, on)
            if key in ("name_timer", "bio_timer"):
                await core.timer_toggle(bot, chat_id, key, on)

    async def set_field(chat_id, key, value):
        field = FIELDS[key]
        kind, store = field["type"], field["store"]
        if kind == "bool":
            value = bool(value)
        elif kind == "num":
            value = min(field["max"], max(field["min"], int(value)))
        elif kind == "choice":
            options = {str(k): k for k in field["options"]}
            if str(value) not in options:
                return "مقدار نامعتبر"
            value = options[str(value)]
        else:
            value = str(value).strip()[:3000]
            if key == "channel" and value and not (value.startswith("@") and value[1:].replace("_", "").isalnum()):
                return "فرمت درست : @channel"
            if store == "x" and key != "channel":
                value = html.escape(value)
        if store == "v":
            night = (await core.xget(chat_id))["night"]
            hours = list(night or (23, 7))
            if key == "night_on":
                night = hours if value else None
            else:
                hours[0 if key == "night_start" else 1] = value
                night = hours if night else None
            return await core.xput(chat_id, "night", night)
        await (core.xput if store == "x" else core.mput)(chat_id, key, value)
        if key == "autoclean":
            await core.mput(chat_id, "autoclean_at", int(time.time()))

    async def change(bot, chat_id, user, action, args):
        """Applies one change; returns a message for the person."""
        message = None
        if action == "lock":
            key, locks = args["key"], dict(await core.get_locks(chat_id))
            if key not in core.ALL:
                return "قفل ناشناخته"
            order = [None, *core.MODES]
            new = order[(order.index(locks.get(key)) + 1) % len(order)]
            if new:
                locks[key] = new
            else:
                locks.pop(key, None)
                locks.pop("allmedia", None)
            await core.save_locks(chat_id, locks)
        elif action == "switch":
            if args["key"] not in SWITCHES:
                return "نامعتبر"
            message = await set_switch(bot, chat_id, args["key"], bool(args["on"]))
        elif action == "set":
            message = await set_field(chat_id, args["key"], args["value"])
        elif action == "fix":
            kind, _, key = str(args["id"]).partition(":")
            if kind == "lock" and key in core.ALL:
                locks = dict(await core.get_locks(chat_id))
                locks.setdefault(key, "delete")
                await core.save_locks(chat_id, locks)
            elif kind == "set" and key in ("biolink", "captcha", "betray", "porn"):
                await core.mput(chat_id, key, True)
            else:
                return "نامعتبر"
        elif action == "guard":
            on = bool(args["on"])
            if args["key"] == "porn":
                for key in ("porn", "drug", "violence"):
                    await core.mput(chat_id, key, on)
            elif args["key"] in ("drug", "violence"):
                await core.mput(chat_id, args["key"], on)
                if on:
                    await core.mput(chat_id, "porn", True)
            else:
                return "نامعتبر"
        elif action == "perm":
            if args["key"] not in PERMS:
                return "نامعتبر"
            await set_permission(bot, chat_id, [args["key"]], bool(args["on"]))
        elif action == "category":
            if args["key"] not in REPORT:
                return "دسته ناشناخته"
            current = set((await core.mget(chat_id)).get("ar_cats", [])) ^ {args["key"]}
            await core.mput(chat_id, "ar_cats", sorted(current))
        elif action == "word":
            word = str(args["word"]).strip().lower()[:64]
            get, put, key = {"report": (core.mget, core.mput, "ar_words"), "ban": (core.mget, core.mput, "banwords"),
                             "filter": (core.xget, core.xput, "words")}[args["list"]]
            words = set((await get(chat_id)).get(key, []))
            words = words - {word} if args.get("remove") else words | ({word} if word else set())
            await put(chat_id, key, sorted(words))
        elif action == "remove":
            key, target = args["list"], int(args["id"])
            if key not in STAFF:
                return "نامعتبر"
            await core.xput(chat_id, key, [i for i in (await core.xget(chat_id)).get(key, []) if i != target])
            if key == "mods" and (await bot.get_chat_member(chat_id, target)).status == "administrator":
                failure, _ = await core.member_apply(bot, chat_id, "demote", target)
                message = failure
        elif action == "user":
            act, target = args["act"], int(str(args["id"]).strip())
            if act not in ("ban", "mute", "unban", "unmute", "vip+"):
                return "نامعتبر"
            if act in ("ban", "mute") and (target == bot.id or await core.is_admin(bot, chat_id, target)):
                return "این کاربر جزو مقام‌داران است"
            failure, _ = await core.member_apply(bot, chat_id, act, target)
            if failure:
                return failure
        elif action == "members":
            kind = args["kind"]
            if kind == "limited":
                return f"{await core.clear_list(bot, chat_id, 'muted')} نفر آزاد شد"
            if kind not in ("deleted", "fake", "week", "month", "bots"):
                return "نامعتبر"
            done, error = await core.clean_members(bot, chat_id, kind)
            return error or f"{done} عضو حذف شد"
        else:
            return "دستور ناشناخته"
        core.admin_cache.pop(chat_id, None)
        label = args.get("key") or args.get("id") or ""
        core.report(bot, await bot.get_chat(chat_id), user, f"تغییر از مینی‌اپ : {action} {label}")
        return message or "ذخیره شد ✓"

    def routes(app, bot):
        async def page(_):
            return web.Response(text=PAGE.read_text(encoding="utf-8"), content_type="text/html",
                                headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

        async def api(request):
            try:
                body = await request.json()
                chat_id = int(body["chat"])
                person = user_of(body.get("initData"), bot.token)
                if not person:
                    return web.json_response({"error": "پنل را از دکمه‌ی داخل ربات باز کنید ."}, status=401)
                if await core.get_locks(chat_id) is None or not await core.is_owner(bot, chat_id, person["id"]):
                    return web.json_response({"error": "فقط مالک همین گروه ."}, status=403)
                message = None
                if body.get("action"):
                    actor = User(id=person["id"], is_bot=False, first_name=person.get("first_name", "-"),
                                 username=person.get("username"))
                    message = await change(bot, chat_id, actor, body["action"], body.get("args") or {})
                return web.json_response({"state": await state(bot, chat_id), "message": message})
            except (KeyError, ValueError, TypeError):
                return web.json_response({"error": "درخواست نامعتبر"}, status=400)
            except TelegramAPIError as e:
                core.log.warning("mini app: %s", e)
                return web.json_response({"error": "تلگرام درخواست را رد کرد ؛ دسترسی‌های ربات را بررسی کنید ."},
                                         status=502)

        app.router.add_get("/app", page)
        app.router.add_post("/app/api", api)

    core.miniapp_routes = routes
    return router
