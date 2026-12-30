"""D4RK Team - install menu and sub menus in the same order as the reference"""
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, ChatPermissions, InlineKeyboardButton as B, InlineKeyboardMarkup as K, Message

MODES = {"delete": "حذف", "warn": "اخطار", "mute": "سکوت", "ban": "مسدود"}
SERVICES = {"join": "جوین و اد", "left": "اخراج و لفت", "info": "اطلاعات گروه", "call": "ویس کال", "pin": "سنجاق"}
PERMS = {"can_send_messages": "ارسال پیام", "can_send_photos": "ارسال عکس", "can_send_videos": "ارسال فیلم",
         "can_send_documents": "ارسال فایل", "can_send_audios": "ارسال موزیک", "can_send_voice_notes": "ارسال ویس",
         "can_send_polls": "نظرسنجی", "can_invite_users": "افزودن عضو", "can_pin_messages": "سنجاق"}
PORN = {"photo": "عکس", "video": "فیلم", "animation": "گیف", "sticker": "استیکر", "document": "فایل",
        "video_note": "سلفی"}

# kinds: s=switch, m=punish mode, n=number(step)
SUB = {
    "porn": ("ضد پورن", [("s", "m", "porn", "وضعیت")]),
    "betray": ("ضد خیانت", [("s", "m", "betray", "وضعیت")]),
    "captcha": ("ضد تبچی", [("s", "m", "captcha", "وضعیت")]),
    "thief": ("ضد ممبر دزد", [("s", "m", "thief", "ضد ممبر دزد"), ("m", "m", "thiefmode", "حالت محدودیت")]),
    "sms": ("سامانه پیامکی", [("s", "m", "sms", "سامانه پیامکی")]),
    "sender": ("ضد سندر", [("s", "m", "sender", "وضعیت")]),
    "welcome": ("خوشامدگویی", [("s", "x", "welcome_on", "وضعیت"), ("n", "x", "welcome_del", "پاک‌شدن خودکار (ثانیه)", 10)]),
    "add": ("افزودن اجباری", [("n", "x", "add", "تعداد اد اجباری", 1)]),
    "flood": ("پیام رگباری (فلود)", [("n", "x", "flood", "تعداد در ۱۰ ثانیه", 1), ("m", "x", "floodmode", "حالت واکنش")]),
    "long": ("پیام طولانی (اسپم)", [("n", "x", "long", "تعداد کاراکتر", 50), ("m", "x", "longmode", "حالت واکنش")]),
    "temp": ("رسانه موقت", [("n", "m", "temp", "زمان پاکسازی (دقیقه)", 1)]),
    "temptext": ("متن موقت", [("n", "m", "temptext", "زمان پاکسازی (دقیقه)", 1)]),
    "limit": ("لیمیت پیام", [("n", "m", "limit", "پیام در روز", 10)]),
    "dellog": ("گزارش حذف", [("s", "m", "dellog", "وضعیت")]),
    "actlog": ("گزارش فعالیت", [("s", "m", "actlog", "وضعیت")]),
}
TEXT = {"clean": ("پاکسازی", "پاکسازی 100\nپاکسازی کامل 500"), "auto": ("قفل خودکار", "قفل خودکار 23 7"),
        "join": ("عضویت اجباری", "عضویت @channel\nعضویت off"), "words": ("فیلتر کلمات", "فیلتر کلمه\nحذف فیلتر کلمه\nلیست فیلتر"),
        "vip": ("حالت ویژه گروه", "روی کاربر ریپلای کن: ویژه"), "up": ("ترفیع خودکار", "روی کاربر ریپلای کن: ترفیع / عزل"),
        "wtext": ("تنظیم متن خوشامد", "خوشامد متن {name}\nخداحافظی متن {name}")}
PAGE1 = [["porn"], ["betray", "captcha"], ["clean", "auto"], ["thief"], ["sms"], ["sender", "report"], ["welcome"],
         ["add", "join"], ["flood", "long"], ["vip"]]
PAGE2 = [["temp", "temptext"], ["cmd", "limit"], ["up", "words"], ["service"], ["vipaccess"],
         ["perms", "admins"], ["dellog", "actlog"]]
EXTRA_LABEL = {"cmd": "واکنش دستور", "service": "تنظیمات سرویس تلگرام", "vipaccess": "دسترسی ویژه",
               "perms": "دسترسی گروه", "admins": "دسترسی مدیران", "report": "ضد ریپورت"}


def btn(text, data, style="danger"):
    return B(text=text, callback_data=data, style=style)


def setup(core):
    router = Router()

    def group_page(n):
        rows = []
        for line in (PAGE1 if n == 1 else PAGE2):
            row = []
            for k in line:
                label = SUB[k][0] if k in SUB else TEXT[k][0] if k in TEXT else EXTRA_LABEL[k]
                row.append(btn(f"• {label} •", f"v:o:{k}:0", "success" if len(line) == 1 else "danger"))
            rows.append(row)
        rows.append([btn("▷ بخش بعدی" if n == 1 else "◁ بخش قبلی", f"v:g:{3 - n}:0")])
        rows.append([btn("← بازگشت", "q:set")])
        return K(inline_keyboard=rows)

    async def view(bot, chat_id, k, page=0):
        x, m = await core.xget(chat_id), await core.mget(chat_id)
        cfg, rows = {"x": x, "m": m}, []

        def flag(text, data, on):
            rows.append([btn(f"{text} : {'فعال ✓' if on else 'غیرفعال ✗'}", data, "success" if on else "danger")])

        if k in SUB:
            for i, (kind, store, key, label, *step) in enumerate(SUB[k][1]):
                value = cfg[store].get(key, True if key == "welcome_on" else 0)
                if kind == "s":
                    flag(label, f"v:t:{k}:{i}", value)
                elif kind == "m":
                    rows.append([btn(f"{label} : {MODES[value or 'mute']}", f"v:c:{k}:{i}", "primary")])
                else:
                    rows.append([btn(f"{label} : {value}", "noop", "success")])
                    rows.append([btn("‹", f"v:d:{k}:{i}"), btn("›", f"v:u:{k}:{i}", "success")])
            if k == "porn":
                for key, label in PORN.items():
                    flag(label, f"v:p:porn:{key}", key not in m.get("porn_skip", []))
            if k == "welcome":
                rows.append([btn("تنظیم متن", "v:h:wtext:0", "success")])
        elif k == "service":
            for key, label in SERVICES.items():
                flag(f"حذف سرویس {label}", f"v:s:service:{key}", key in m.get("svc", []))
        elif k == "cmd":
            flag("قفل دستورات", "v:l:cmd:command", "command" in await core.get_locks(chat_id))
            flag("قفل ورود", "v:j:cmd:0", m.get("joinlock"))
        elif k == "vipaccess":
            keys = list(core.ALL)
            for key in keys[page * 8:page * 8 + 8]:
                allowed = key not in x.get("vipdeny", [])
                rows.append([btn(f"ارسال {core.ALL[key][0]} : {'مجاز ✓' if allowed else 'غیرمجاز ✗'}",
                                 f"v:v:vipaccess:{key}:{page}", "success" if allowed else "danger")])
            total = (len(keys) + 7) // 8
            rows.append([btn("◄", f"v:o:vipaccess:{(page - 1) % total}"), btn(f"{page + 1}/{total}", "noop"),
                         btn("►", f"v:o:vipaccess:{(page + 1) % total}")])
        elif k == "perms":
            perms = (await bot.get_chat(chat_id)).permissions
            for key, label in PERMS.items():
                flag(label, f"v:r:perms:{key}", getattr(perms, key))
        rows.append([btn("← بازگشت", "v:g:1:0" if any(k in line for line in PAGE1) else "v:g:2:0")])
        return K(inline_keyboard=rows)

    def install_menu():
        return K(inline_keyboard=[
            [btn("• تنظیم اعتبار", "v:i:credit:0"), btn("• نصب خودکار", "v:i:auto:0")],
            [btn("• افزودن هلپر", "v:i:helper:0"), btn("• پیکربندی", "v:i:config:0")],
            [btn("• قابلیت ویژه", "v:g:1:0", "success")], [btn("• ورود به پنل", "home", "success")],
            [btn("• بستن ✗", "close")]])

    @router.message(F.chat.type.in_({"group", "supergroup"}), F.text == "نصب")
    async def install(msg: Message, bot: Bot):
        if not await core.sender_is_admin(msg, bot):
            return
        if await core.get_locks(msg.chat.id) is None:
            await core.save_locks(msg.chat.id, {})
        await msg.reply("• به بخش نصب ربات خوش آمدید :", reply_markup=install_menu())

    @router.callback_query(F.data.startswith("v:"))
    async def click(c: CallbackQuery, bot: Bot):
        chat_id = c.message.chat.id
        if not await core.is_admin(bot, chat_id, c.from_user.id) or await core.get_locks(chat_id) is None:
            return await c.answer("فقط مدیرها", show_alert=True)
        _, act, k, arg, *rest = c.data.split(":")
        page = 0
        try:
            if act == "i":
                if k == "credit":
                    x = await core.xget(chat_id)
                    import time
                    days = max(0, int((x["expire"] - time.time()) / 86400))
                    return await c.answer(f"اعتبار: {days} روز. شارژ توسط مالک ربات: شارژ 30", show_alert=True)
                if k == "helper":
                    return await c.answer("هلپر با متغیر HELPER_SESSION تنظیم می‌شه (README)", show_alert=True)
                me = await bot.get_chat_member(chat_id, bot.id)
                ok = getattr(me, "can_delete_messages", False) and getattr(me, "can_restrict_members", False)
                core.admin_cache.pop(chat_id, None)
                admins = await bot.get_chat_administrators(chat_id)
                return await c.answer(f"{'✅ دسترسی‌ها کامله' if ok else '❌ دسترسی حذف و محدودسازی بده'}\n"
                                      f"تعداد مدیران: {len(admins)}", show_alert=True)
            if k == "report":
                return await c.answer("این گزینه هنوز ساخته نشده", show_alert=True)
            if act == "h":
                return await c.answer(TEXT[k][1], show_alert=True)
            if act == "g":
                markup = group_page(int(k))
            elif act == "o" and k in TEXT:
                return await c.answer(TEXT[k][1], show_alert=True)
            elif act == "o" and k == "admins":
                admins = await bot.get_chat_administrators(chat_id)
                text = "\n".join(f"{a.user.first_name}: " + ("مالک" if a.status == "creator" else
                                 f"حذف{'✓' if a.can_delete_messages else '✗'} بن{'✓' if a.can_restrict_members else '✗'}")
                                 for a in admins)
                return await c.answer(text[:200], show_alert=True)
            else:
                if act == "o":
                    page = int(arg)
                elif act in "tcud":
                    kind, store, key, label, *step = SUB[k][1][int(arg)]
                    get, put = (core.xget, core.xput) if store == "x" else (core.mget, core.mput)
                    old = (await get(chat_id)).get(key, True if key == "welcome_on" else 0)
                    if act == "t":
                        new = not old
                    elif act == "c":
                        order = list(MODES)
                        new = order[(order.index(old or "mute") + 1) % 4]
                    else:
                        new = max(0, old + (step[0] if act == "u" else -step[0]))
                    if new == old:
                        return await c.answer()
                    await put(chat_id, key, new)
                elif act in "psv":
                    get, put, key = {"p": (core.mget, core.mput, "porn_skip"), "s": (core.mget, core.mput, "svc"),
                                     "v": (core.xget, core.xput, "vipdeny")}[act]
                    await put(chat_id, key, list(set((await get(chat_id)).get(key, [])) ^ {arg}))
                    page = int(rest[0]) if rest else 0
                elif act == "l":
                    locks = dict(await core.get_locks(chat_id))
                    if locks.pop(arg, None) is None:
                        locks[arg] = "delete"
                    await core.save_locks(chat_id, locks)
                elif act == "j":
                    await core.mput(chat_id, "joinlock", not (await core.mget(chat_id)).get("joinlock"))
                elif act == "r":
                    perms = (await bot.get_chat(chat_id)).permissions.model_dump()
                    perms[arg] = not perms[arg]
                    await bot.set_chat_permissions(chat_id, ChatPermissions(**perms),
                                                   use_independent_chat_permissions=True)
                markup = await view(bot, chat_id, k, page)
            await c.message.edit_reply_markup(reply_markup=markup)
        except TelegramAPIError as e:
            core.log.warning("submenu: %s", e)
        await c.answer()

    return router
