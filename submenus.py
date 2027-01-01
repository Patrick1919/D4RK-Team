"""D4RK Team - install menu and every sub screen of the settings, all with one layout"""
import roles
import html, os, re, time

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, ChatPermissions, Message

from ui import GREEN, RED, back, btn, fa, kb, onoff, switch, title, who

MODES = {"delete": "حذف", "warn": "اخطار", "mute": "سکوت", "ban": "مسدود"}
SERVICES = {"join": "جوین و اد", "left": "اخراج و لفت", "info": "اطلاعات گروه", "call": "ویس کال", "pin": "سنجاق"}
PERMS = {"can_send_messages": "ارسال پیام", "can_send_photos": "ارسال عکس", "can_send_videos": "ارسال فیلم",
         "can_send_documents": "ارسال فایل", "can_send_audios": "ارسال موزیک", "can_send_voice_notes": "ارسال ویس",
         "can_send_polls": "نظرسنجی", "can_invite_users": "افزودن عضو", "can_pin_messages": "سنجاق"}
PORN = {"photo": "عکس", "video": "فیلم", "animation": "گیف", "sticker": "استیکر", "document": "فایل",
        "video_note": "سلفی"}
LEVELS = {"users": "کاربران", "vip": "ویژه+کاربران", "strict": "سختگیرانه"}
# anti report: content that gets groups reported. Keyword based; more words can be added per group.
REPORT = {
    "scam": ("کلاهبرداری و فیشینگ", r"درآمد تضمینی|سود تضمینی|برنده شدی|شماره کارت.{0,20}رمز|رمز دوم|کد تایید.{0,15}بفرست|airdrop|ایردراپ"),
    "adult": ("محتوای بزرگسال", r"پورن|سکسی|فیلم سوپر|porn|sex ?chat|\bxxx\b"),
    "goods": ("کالای غیرقانونی", r"فروش (مواد|اسلحه|سلاح|مدرک|کارت بانکی)|خرید و فروش (مواد|اسلحه)|تریاک|کوکائین"),
    "personal": ("اطلاعات شخصی", r"کد ?ملی\D{0,6}\d{10}|\b(?:\d[ -]?){16}\b|IR\d{24}"),
    "film": ("فیلم و سریال", r"دانلود (فیلم|سریال)|قسمت \d+ سریال"),
}
REPORT_MODES = {"delete": "فقط حذف", "mute": "حذف + سکوت", "ban": "حذف + مسدود"}


def report_hit(text, enabled, words=()):
    low = text.lower()
    for key in enabled:
        if key in REPORT and re.search(REPORT[key][1], low, re.I):
            return REPORT[key][0]
    return "کلمه سفارشی" if any(w in low for w in words) else None


def setup(core):
    router = Router()

    async def state(chat_id):
        return await core.xget(chat_id), await core.mget(chat_id)

    def arrows(store, key, step=1):
        steps = (("«««", -100), ("««", -10), ("‹", -1), ("›", 1), ("»»", 10), ("»»»", 100))
        return [btn(t, f"v:n:{store}:{key}:{d * step}") for t, d in steps]

    def mode(label, store, key, current, modes=MODES):
        return [btn(f"• {label} : {modes[current]}", f"v:c:{store}:{key}", GREEN)]

    def timer(k, c, key, label, note):
        value = c.get(key, 0)
        return title(k, note), [[btn(f"• {label} : {f'{fa(value)} دقیقه' if value else 'غیرفعال ✗'}", "noop",
                                     GREEN if value else RED)], arrows("m", key)]

    async def screen(bot, chat_id, k, page=0):
        """Returns (text, rows); the back button is added by the caller."""
        x, c = await state(chat_id)
        if k == "porn":
            from datetime import datetime
            ready = os.getenv("SIGHTENGINE_USER") and os.getenv("SIGHTENGINE_SECRET")
            note = ("• ضد پورن روی عکس ، فیلم ، گیف ، استیکر و سلفی کار می‌کند ."
                    if ready else "⚠️ برای تشخیص تصویر باید SIGHTENGINE_USER و SIGHTENGINE_SECRET تنظیم شود .")
            today = datetime.now(core.TEHRAN).strftime("%Y-%m-%d")
            blocked = (await core.db.run("SELECT COALESCE(SUM(n),0) FROM daystats WHERE chat_id=? AND key='porn' "
                                         "AND day=?", chat_id, today))[0][0]
            strength = 100 - c.get("threshold", 60)
            level = c.get("porn_level", "users")
            rows = [switch("وضعیت ضد پورن", c.get("porn"), "v:t:m:porn"),
                    [btn(f"• قدرت تشخیص : {fa(strength)}٪", "noop", GREEN)],
                    [btn("‹ ۱۰-", "v:s:-10"), btn("‹ ۵-", "v:s:-5"), btn("۵+ ›", "v:s:5"), btn("۱۰+ ›", "v:s:10")],
                    [btn(f"{'✓ ' if key == level else ''}{label}", f"v:lv:{key}", GREEN if key == level else RED)
                     for key, label in LEVELS.items()],
                    [btn(f"• امروز حذف شده : {fa(blocked)}", "noop", GREEN if blocked else RED)],
                    switch("مواد مخدر", c.get("drug"), "v:t:m:drug"),
                    switch("خشونت", c.get("violence"), "v:t:m:violence"),
                    switch("سلاح", c.get("weapon"), "v:t:m:weapon"),
                    switch("خون‌ریزی", c.get("gore"), "v:t:m:gore")]
            rows += [switch(f"بررسی {label}", key not in c.get("porn_skip", []), f"v:p:m:porn_skip:{key}")
                     for key, label in PORN.items()]
            return title("ضد پورن", note + "\n• بالاتر = سخت‌گیرتر . کاربران : همه ، ویژه : ویژه‌ها هم ، سختگیرانه : مدیران هم .") , rows
        if k in ("thief", "sender", "sms", "dellog", "actlog"):
            names = {"thief": ("ضد ممبر دزد", "لینک دعوت گروه‌های دیگر حذف می‌شود ."),
                     "sender": ("ضد سندر", "پیام از طرف کانال‌ها حذف می‌شود ."),
                     "sms": ("سامانه پیامکی", "هشدار خیانت ادمین با پیامک ( KAVENEGAR_KEY و SMS_TO لازم است ) ."),
                     "dellog": ("گزارش حذف", "متن پیام‌های حذف‌شده به پیوی مالک ارسال می‌شود ."),
                     "actlog": ("گزارش فعالیت", "فعالیت ادمین‌ها به پیوی مالک گزارش می‌شود .")}
            name, note = names[k]
            rows = [switch("وضعیت", c.get(k, k == "actlog"), f"v:t:m:{k}")]
            if k == "thief":
                rows.append(mode("حالت واکنش", "m", "thiefmode", c.get("thiefmode") or "mute"))
            return title(name, f"• {note}"), rows
        if k == "welcome":
            return title("خوشامدگویی", "• در متن می‌توانید از {name} و {gpname} استفاده کنید ."), [
                switch("وضعیت خوشامد", x.get("welcome_on", True) and bool(x["welcome"]), "v:w:0:0"),
                [btn("• تنظیم متن خوشامد", "v:q:welcome", GREEN), btn("• متن خداحافظی", "v:q:bye", GREEN)],
                [btn("• نمایش متن فعلی", "v:show:welcome")],
                [btn(f"• پاک شدن خودکار : {fa(x.get('welcome_del', 0))} ثانیه", "noop", GREEN)], arrows("x", "welcome_del")]
        if k == "join":
            return title("عضویت اجباری", "• ربات باید در کانال ادمین باشد ."), [
                [btn(f"• کانال : {x['channel'] or 'تنظیم نشده'}", "noop", GREEN if x["channel"] else RED)],
                [btn("• تنظیم کانال", "v:q:channel", GREEN), btn("• خاموش کردن", "v:off:channel")],
                [btn("• تنظیم متن عضویت", "v:q:jointext", GREEN)]]
        if k == "add":
            return title("افزودن اجباری", "• هر کاربر باید این تعداد عضو اضافه کند تا بتواند پیام بدهد ( ۰ = خاموش ) ."), [
                [btn(f"• تعداد اد اجباری : {fa(x['add'])} نفر", "noop", GREEN if x["add"] else RED)], arrows("x", "add")]
        if k in ("flood", "long"):
            name = "پیام رگباری" if k == "flood" else "پیام طولانی"
            value = x[k]
            current = x.get(f"{k}mode") or ("mute" if k == "flood" else "delete")
            label = f"تعداد پیام در ۱۰ ثانیه : {value}" if k == "flood" else f"تعداد کاراکتر : {value or 400} کاراکتر"
            about = ("• در این بخش می توانید ارسال پشت سر هم پیام را در گروه محدود کنید ." if k == "flood" else
                     "• در این بخش می توانید پیام هایی با تعداد کاراکتر بیش از حد مجاز را در گروه محدود کنید .")
            row = arrows("x", k)
            for i in (1, 4):
                row[i] = btn(row[i].text, row[i].callback_data, GREEN)
            return (f"• جهت تنظیم بخش دکمه مورد نظر را انتخاب کنید :\n━━•── <b>{name}</b> ──•━━\n{about}", [
                [btn(f"| {onoff(value)} |", f"v:on:x:{k}", GREEN if value else RED),
                 btn(f"وضعیت {name}", f"v:on:x:{k}")],
                [btn(f"| {MODES[current]} پیام |" if current == "delete" else f"| {MODES[current]} |", f"v:c:x:{k}mode"),
                 btn("حالت واکنش", f"v:c:x:{k}mode")],
                [btn(label, "noop", GREEN)], row])
        if k in ("temp", "temptext"):
            name = "رسانه موقت" if k == "temp" else "متن موقت"
            text, rows = timer(name, c, k, "زمان پاکسازی", "• بعد از این زمان خودکار پاک می‌شود ( ۰ = خاموش ) .")
            return text, rows
        if k == "limit":
            return title("لیمیت پیام", "• حداکثر پیام هر عضو در روز ( ۰ = نامحدود ) ."), [
                [btn(f"• پیام در روز : {fa(c.get('limit', 0))}", "noop", GREEN if c.get("limit") else RED)],
                arrows("m", "limit")]
        if k == "auto":
            night = x["night"]
            start, end = night or (23, 7)
            return title("قفل خودکار", "• گروه در این ساعت‌ها ( به وقت تهران ) قفل می‌شود ."), [
                switch("وضعیت قفل خودکار", night, "v:night:t:0"),
                [btn("‹", "v:night:s:-1"), btn(f"شروع : {fa(start)}", "noop", GREEN), btn("›", "v:night:s:1")],
                [btn("‹", "v:night:e:-1"), btn(f"پایان : {fa(end)}", "noop", GREEN), btn("›", "v:night:e:1")]]
        if k == "words":
            words = x["words"]
            shown = "\n".join(html.escape(w) for w in words[:60]) or "لیست خالی است !"
            return title("فیلتر کلمات", f"• کلمات فیلتر ({fa(len(words))}) :\n{shown}"), [
                [btn("• افزودن کلمه", "v:q:addfilter", GREEN), btn("• حذف کلمه", "v:q:delfilter")],
                [btn("• پاکسازی لیست", "c:ask:l.words")]]
        if k in ("vip", "up"):
            ids = x.get("vip" if k == "vip" else "mods", [])
            listed = "\n".join(who(i) for i in ids[:40]) or "لیست خالی است !"
            if k == "vip":
                return title("حالت ویژه گروه", f"• اعضای ویژه ({fa(len(ids))}) :\n{listed}\n\nروی کاربر ریپلای کن : ویژه / حذف ویژه"), [
                    switch("اعمال قفل‌ها روی ویژه‌ها", c.get("limit_vip"), "v:t:m:limit_vip"),
                    [btn("• دسترسی ویژه‌ها", "v:o:vipaccess:0", GREEN), btn("• پاکسازی ویژه‌ها", "c:ask:l.vip")]]
            return title("ترفیع خودکار", f"• مدیران ربات ({fa(len(ids))}) :\n{listed}\n\nروی کاربر ریپلای کن : ترفیع / عزل"), [
                [btn("• دسترسی مدیران", "z:s:admins", GREEN), btn("• پاکسازی مدیران", "c:ask:l.mods")]]
        if k == "report":
            on = c.get("ar_cats", [])
            rows = [switch(label, key in on, f"v:p:m:ar_cats:{key}") for key, (label, _) in REPORT.items()]
            rows.append(mode("واکنش", "m", "ar_mode", c.get("ar_mode") or "delete", REPORT_MODES))
            rows.append([btn("• افزودن عبارت", "v:q:addreport", GREEN), btn("• پاک کردن عبارت‌ها", "v:off:ar_words")])
            return title("ضد ریپورت", "• محتوایی که باعث ریپورت شدن گروه می‌شود حذف می‌شود "
                         f"( تشخیص بر اساس عبارت است ) .\nعبارت‌های سفارشی : {fa(len(c.get('ar_words', [])))}"), rows
        if k == "service":
            return title("سرویس تلگرام", "• پیام‌های سرویس انتخاب‌شده حذف می‌شوند ."), [
                switch(f"حذف سرویس {label}", key in c.get("svc", []), f"v:p:m:svc:{key}") for key, label in SERVICES.items()]
        if k == "vipaccess":
            keys = [key for key in core.ALL if key != "allmedia"]
            total = (len(keys) + 7) // 8
            page = min(max(page, 0), total - 1)
            rows = [[btn(f"ارسال {core.ALL[key][0]} : {'مجاز ✓' if key not in x.get('vipdeny', []) else 'غیرمجاز ✗'}",
                         f"v:v:{key}:{page}", GREEN if key not in x.get("vipdeny", []) else RED)]
                    for key in keys[page * 8:page * 8 + 8]]
            nav = []
            if page > 0:
                nav.append(btn("◄ قبلی", f"v:o:vipaccess:{page - 1}"))
            nav.append(btn(f"{page + 1}/{total}", "noop", GREEN))
            if page < total - 1:
                nav.append(btn("بعدی ►", f"v:o:vipaccess:{page + 1}"))
            return title("دسترسی ویژه"), rows + [nav]
        if k == "perms":
            perms = (await bot.get_chat(chat_id)).permissions
            return title("دسترسی گروه", "• دسترسی همه‌ی اعضای عادی گروه ."), [
                switch(label, getattr(perms, key), f"v:r:{key}:0") for key, label in PERMS.items()]
        return title("تنظیمات"), []

    # which screen each stored setting belongs to
    HOME = {"porn": "porn", "drug": "porn", "violence": "porn", "weapon": "porn", "gore": "porn",
            "porn_skip": "porn", "thief": "thief",
            "thiefmode": "thief", "sender": "sender", "sms": "sms", "dellog": "dellog", "actlog": "actlog",
            "limit_vip": "vip", "welcome_del": "welcome", "add": "add", "flood": "flood", "floodmode": "flood",
            "long": "long", "longmode": "long", "temp": "temp", "temptext": "temptext", "limit": "limit",
            "ar_cats": "report", "ar_mode": "report", "ar_words": "report", "svc": "service", "channel": "join"}
    PARENT = {**{k: "z:s:p1" for k in ("porn", "thief", "sms", "report", "sender", "welcome", "add", "join",
                                       "flood", "long", "vip", "auto")},
              **{k: "z:s:p2" for k in ("temp", "temptext", "limit", "up", "words", "service", "vipaccess", "perms",
                                       "dellog", "actlog")}}

    async def render(bot, chat_id, k, page=0):
        if k == "clean":
            return await core.cleanup_screen(chat_id, "main")
        text, rows = await screen(bot, chat_id, k, page)
        return text, kb(rows + [back(PARENT.get(k, "z:s:set"))])

    # ---------- answers to "send me the value" ----------
    async def save_text(m, kind, value):
        chat_id = m.chat.id
        if kind in ("welcome", "bye", "jointext"):
            await core.xput(chat_id, kind, "" if value == "off" else html.escape(value))
            if kind == "welcome":
                await core.xput(chat_id, "welcome_on", True)
        elif kind == "channel":
            if not re.fullmatch(r"@\w{4,}", value):
                return "فرمت درست : @channel"
            await core.xput(chat_id, "channel", value)
        elif kind in ("addfilter", "delfilter"):
            words = set((await core.xget(chat_id))["words"])
            words = words | {value.lower()} if kind == "addfilter" else words - {value.lower()}
            await core.xput(chat_id, "words", sorted(words))
        elif kind == "addreport":
            words = set((await core.mget(chat_id)).get("ar_words", [])) | {value.lower()}
            await core.mput(chat_id, "ar_words", sorted(words))

    core.answers = {k: save_text for k in ("welcome", "bye", "jointext", "channel", "addfilter", "delfilter",
                                           "addreport")}

    MENU_TEXT = "• به بخش نصب ربات خوش آمدید :"
    FEAT_TEXT = "• قابلیت‌های ویژه ( با زدن هر کدام فعال یا غیرفعال می‌شود ) :"
    # label, store, key, default when the group never set it
    FEATURES = [("نجوا", "m", "whisper", True), ("بازی", "m", "games", True),
                ("هوش مصنوعی", "m", "ai", False)]
    AUTO_ON = ("whisper", "games", "betray", "captcha", "thief", "sender")  # what «نصب خودکار» switches on
    AUTO_LOCKS = ("link", "username", "mention", "forward", "inline", "phone")  # main locks «نصب خودکار» turns on

    def feat_markup(cfg):
        rows = [[btn(f"{label} : {'فعال ✓' if cfg.get(key, default) else 'غیرفعال ✗'}", f"v:i:ft:{i}",
                     GREEN if cfg.get(key, default) else RED)]
                for i, (label, _, key, default) in enumerate(FEATURES)]
        return kb(rows + [[btn("• نصب خودکار 🚀", "v:i:auto", GREEN)], [btn("→ بازگشت", "v:i:menu", None)]])

    def install_menu():
        return kb([
            [btn("• تنظیم اعتبار", "v:i:credit"), btn("• نصب خودکار", "v:i:auto")],
            [btn("• افزودن هلپر", "v:i:helper"), btn("• پیکربندی", "v:i:config")],
            [btn("• قابلیت ویژه", "v:i:feat", GREEN)], [btn("• ورود به پنل", "home", GREEN)],
            [btn("• بستن ✗", "close")]])

    async def add_helper(chat_id, bot):
        """Bot makes an invite link, the helper account joins with it, then the bot makes the helper admin."""
        if not core.helper_ready():
            return "هلپر تنظیم نشده . HELPER_SESSION و API_ID و API_HASH را در Render بگذار ."
        try:
            from telethon.tl.functions.messages import ImportChatInviteRequest
            link = (await core.xget(chat_id)).get("invite")
            if not link or "/+" not in link:
                link = (await bot.create_chat_invite_link(chat_id, name="helper")).invite_link
            client = await core.get_helper()
            await client(ImportChatInviteRequest(link.rsplit("+", 1)[-1]))
            hid = (await client.get_me()).id
            await bot.promote_chat_member(chat_id, hid, can_manage_chat=True, can_delete_messages=True,
                                          can_restrict_members=True, can_invite_users=True,
                                          can_pin_messages=True, can_manage_video_chats=True)
            core.admin_cache.pop(chat_id, None)
            return "✅ هلپر وارد گروه شد و ادمین شد ."
        except Exception as e:  # noqa: BLE001 - say what failed
            core.log.info("add helper failed in %s: %s", chat_id, e)
            return "❌ نشد : ربات باید دسترسی «افزودن عضو» و «افزودن ادمین» داشته باشد ."

    @router.message(F.chat.type.in_({"group", "supergroup"}), F.text == "نصب")
    async def install(msg: Message, bot: Bot):
        if not await core.can_setup(msg, bot):
            return
        me = await bot.get_chat_member(msg.chat.id, bot.id)
        if not (getattr(me, "can_delete_messages", False) and getattr(me, "can_restrict_members", False)):
            return await msg.reply("• ابتدا ربات را با دسترسی «حذف پیام» و «محدود کردن کاربر» ادمین کنید .")
        first = await core.get_locks(msg.chat.id) is None
        if first:
            await core.save_locks(msg.chat.id, {})
        period = (await core.mget(msg.chat.id)).get("statreset", 7)
        await msg.reply(f"• آمار کل گروه بروزرسانی شد !\n• مدت زمان ریست : {period or 'هرگز'}"
                        f"{' روز' if period else ''}\n{await core.on_install(msg, bot)}")
        await msg.reply("• برای ورود به بخش نصب دکمه‌ی «نصب» را بزن :",
                        reply_markup=kb([[btn("• نصب 🚀", "v:i:menu", GREEN)]]))

    @router.callback_query(F.data.startswith("v:"))
    async def click(c: CallbackQuery, bot: Bot):
        chat_id, uid = c.message.chat.id, c.from_user.id
        if not (await core.is_admin(bot, chat_id, uid) or roles.is_seller(uid)) or await core.get_locks(chat_id) is None:
            return await c.answer("فقط مدیرها", show_alert=True)
        _, act, *a = c.data.split(":")
        page, toast, alert = 0, None, False
        try:
            if act == "i" and a[0] in ("menu", "feat", "ft", "auto"):
                if a[0] == "menu":
                    await c.answer()
                    return await c.message.edit_text(MENU_TEXT, reply_markup=install_menu())
                if not await core.allowed(bot, chat_id, uid, "panel"):
                    return await c.answer("تغییر تنظیمات فقط برای مالک گروه فعاله.", show_alert=True)
                if a[0] == "ft":
                    _, _, key, default = FEATURES[int(a[1])]
                    cfg = await core.mget(chat_id)
                    await core.mput(chat_id, key, not cfg.get(key, default))
                if a[0] == "auto":
                    locks = dict(await core.get_locks(chat_id) or {})
                    for key in AUTO_LOCKS:
                        locks.setdefault(key, "delete")  # a mode the group already chose stays
                    await core.save_locks(chat_id, locks)
                    for key in AUTO_ON:
                        await core.mput(chat_id, key, True)
                    return await c.answer("✅ انجام شد . قفل‌ها و قابلیت‌های لازم فعال شدند .", show_alert=True)
                else:
                    await c.answer()
                return await c.message.edit_text(FEAT_TEXT, reply_markup=feat_markup(await core.mget(chat_id)))
            if act == "i":
                if a[0] == "credit":
                    days = max(0, int(((await core.xget(chat_id))["expire"] - time.time()) / 86400))
                    return await c.answer(f"اعتبار : {days} روز . برای تمدید در گروه بنویس «اعتبار» ." if core.subscription()
                                          else "اعتبار : نامحدود", show_alert=True)
                if a[0] == "helper":
                    return await c.answer(await add_helper(chat_id, bot), show_alert=True)
                me = await bot.get_chat_member(chat_id, bot.id)
                ok = getattr(me, "can_delete_messages", False) and getattr(me, "can_restrict_members", False)
                core.admin_cache.pop(chat_id, None)
                admins = await bot.get_chat_administrators(chat_id)
                return await c.answer(f"{'✅ دسترسی‌ها کامله' if ok else '❌ دسترسی حذف و محدودسازی بده'}\n"
                                      f"تعداد مدیران : {len(admins)}", show_alert=True)
            if act == "show":
                text = (await core.xget(chat_id))["welcome"] or "متنی تنظیم نشده است ."
                return await c.answer(html.unescape(text)[:200], show_alert=True)
            if act == "q":
                core.ask(chat_id, uid, a[0])
                return await c.answer("• لطفا ظرف 2 دقیقه متن موردنظر را در گروه ارسال کنید .", show_alert=True)
            if act == "o":
                k, page = a[0], int(a[1])
                if k == "porn" and (await core.xget(chat_id)).get("porn_expire", 0) < time.time():
                    return await c.answer("ضد پورن هنوز شارژ نشده است . مالک ربات باید آن را شارژ کند .",
                                          show_alert=True)
            else:
                if not await core.allowed(bot, chat_id, uid, "panel"):
                    return await c.answer("تغییر تنظیمات فقط برای مالک گروه فعاله.", show_alert=True)
                x, cfg = await state(chat_id)
                stores = {"m": (cfg, core.mput), "x": (x, core.xput)}
                if act in ("t", "on", "c", "n", "p"):
                    store, key = a[0], a[1]
                    data, put = stores[store]
                    k = HOME[key]
                    old = data.get(key)
                    if act == "t":
                        await put(chat_id, key, not (old if old is not None else key == "actlog"))
                    elif act == "on":
                        await put(chat_id, key, 0 if old else (8 if key == "flood" else 400))
                    elif act == "c":
                        order = list(REPORT_MODES if key == "ar_mode" else MODES)
                        current = old or ("mute" if key in ("floodmode", "thiefmode") else "delete")
                        new = order[(order.index(current) + 1) % len(order)]
                        await put(chat_id, key, new)
                        what = {"floodmode": " پیام رگباری", "longmode": " پیام طولانی"}.get(key, "")
                        toast = f"حالت واکنش{what} روی « {(REPORT_MODES if key == 'ar_mode' else MODES)[new]} » تنظیم شد !"
                        alert = True
                    elif act == "n":
                        base = (old or 0) if key != "long" else (old or 400)
                        new = min(100000, max(0, base + int(a[2])))
                        if new == old:
                            return await c.answer()
                        await put(chat_id, key, new)
                    else:
                        await put(chat_id, key, sorted(set(old or []) ^ {a[2]}))
                elif act == "s":
                    k = "porn"
                    strength = 100 - cfg.get("threshold", 60) + int(a[0])
                    await core.mput(chat_id, "threshold", 100 - min(95, max(5, strength)))
                elif act == "lv":
                    k = "porn"
                    await core.mput(chat_id, "porn_level", a[0])
                elif act == "off":
                    key = a[0]
                    k = HOME[key]
                    await (core.xput(chat_id, key, "") if key == "channel" else core.mput(chat_id, key, []))
                elif act == "w":
                    k = "welcome"
                    if not x["welcome"]:
                        await core.xput(chat_id, "welcome", "سلام {name} ، به {gpname} خوش آمدی .")
                        await core.xput(chat_id, "welcome_on", True)
                    else:
                        await core.xput(chat_id, "welcome_on", not x.get("welcome_on", True))
                elif act == "night":
                    k, what, start_end = "auto", a[0], list(x["night"] or (23, 7))
                    if what == "t":
                        await core.xput(chat_id, "night", None if x["night"] else start_end)
                    else:
                        i = 0 if what == "s" else 1
                        start_end[i] = (start_end[i] + int(a[1])) % 24
                        await core.xput(chat_id, "night", start_end)
                elif act == "v":
                    k, page = "vipaccess", int(a[1])
                    await core.xput(chat_id, "vipdeny", sorted(set(x.get("vipdeny", [])) ^ {a[0]}))
                elif act == "r":
                    k = "perms"
                    perms = (await bot.get_chat(chat_id)).permissions.model_dump()
                    perms[a[0]] = not perms[a[0]]
                    await bot.set_chat_permissions(chat_id, ChatPermissions(**perms),
                                                   use_independent_chat_permissions=True)
                else:
                    return await c.answer()
                core.report(bot, c.message.chat, c.from_user, f"تنظیمات بخش « {k} » تغییر کرد .")
            text, markup = await render(bot, chat_id, k, page)
            await c.message.edit_text(text, reply_markup=markup)
        except TelegramAPIError as e:
            if "not modified" not in str(e):
                core.log.warning("submenu: %s", e)
        await c.answer(toast, show_alert=alert)

    return router
