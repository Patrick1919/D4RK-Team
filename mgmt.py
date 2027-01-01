"""D4RK Team - panel screens copied button by button from the reference videos, and their behaviour.
Buttons in a row are listed LEFT to RIGHT (Telegram does not mirror keyboards)."""
import asyncio, html, re, time
from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramAPIError
from aiogram.methods import BanChatMember, RestrictChatMember, UnbanChatMember
from aiogram.types import CallbackQuery, ChatPermissions, Message

from ui import BLUE, CLOCK_FONT_NAMES, FA, GREEN, RED, btn, kb, onoff, title, who
AUTO_CLOSE = 180  # seconds without a click
WRONG = "کاربر عزیز اشتباه میزنی :("
LINK = re.compile(r"(https?://|www\.|t\.me/|telegram\.me/|tg://)", re.I)

DEF = {"betray": False, "betray_window": 2, "betray_count": 5, "betray_mode": "demote", "betray_cases": 1,
       "biolink": False, "captcha": False, "tab_mode": "kick", "tab_clean": 0, "chain": True, "susp": True,
       "captcha_min": 3, "trial": False, "trial_h": 24, "ban_on": False, "ban_mode": "global", "ban_clean": 0,
       "cmdlock": False, "joinlock": False, "actlog": True, "report_to": "owners", "leftlog": True,
       "pvwarn": True, "warn_mode": "mute", "warn_limit": 3, "mute_for": 0, "ban_for": 0,
       "name_timer": False, "bio_timer": False, "name_text": "", "bio_text": "", "swearvoice": False,
       "nrip": False, "nrip_mode": "staff", "nrip_report": False, "nrip_clean": False, "nrip_list": {},
       "limit_vip": False, "adm_off": ["panel", "pv", "info"], "banwords": []}

# value -> label, in the order the button cycles through them
CHOICES = {
    "betray_mode": {"demote": "عزل", "kick": "اخراج", "ban": "مسدود"},
    "betray_cases": {1: "۱ مورد", 2: "۲ مورد"},  # 1: removals, 2: removals + mutes
    "tab_mode": {"kick": "اخراج", "ban": "مسدود", "mute": "سکوت"},
    "ban_mode": {"global": "تبچی کلی", "kick": "اخراج", "mute": "سکوت"},
    "report_to": {"owners": "مالکین", "seniors": "مالکین و ارشدها"},
    "warn_mode": {"mute": "سکوت", "ban": "مسدود", "kick": "اخراج"},
    "mute_for": {0: "دائمی", 3600: "۱ ساعت", 86400: "۱ روز", 604800: "۱ هفته"},
    "ban_for": {0: "دائمی", 86400: "۱ روز", 604800: "۱ هفته", 2592000: "۱ ماه"},
    "nrip_mode": {"staff": "مقامات گروه", "all": "همه کاربران"},
}
LIMITS = {"betray_window": (1, 600), "betray_count": (1, 100), "tab_clean": (0, 300), "ban_clean": (0, 300),
          "captcha_min": (1, 30), "trial_h": (1, 168), "warn_limit": (1, 20)}

ADMIN_PERMS = [("panel", "پنل مدیریتی"), ("vip", "ویژه کردن"), ("locks", "قفل های گروه"),
               ("purge", "پاکسازی گروه"), ("unpurge", "لغو پاکسازی"), ("glock", "قفل گروه"),
               ("link", "دریافت لینک"), ("tag", "تگ کاربران"), ("filter", "فیلتر کلمات"),
               ("exempt", "معاف اد/جوین"), ("ban", "مسدود"), ("warn", "اخطار"), ("mute", "سکوت"),
               ("pin", "سنجاق"), ("free", "رهایی"), ("pv", "پنل پیوی"), ("info", "اطلاعات گروه"),
               ("config", "پیکربندی")]
# which permission a text command needs (first match wins)
NEEDS = [(r"^(ارتقا به (عضو )?ویژه|حذف از (عضو )?ویژه|ویژه|حذف ویژه|(?i:setvip|demvip))($| \d)", "vip"),
         (r"^(قفل|باز ?کردن) گروه$", "glock"), (r"^(قفل|باز ?کردن|Lock|Unlock) ", "locks"),
         (r"^پاکسازی($| (?!لیست|اعضای))", "purge"), (r"^لغو پاکسازی$", "unpurge"), (r"^(لینک|دریافت لینک)$", "link"),
         (r"^تگ($| )", "tag"), (r"^(فیلتر|حذف فیلتر|لیست فیلتر)", "filter"), (r"^(معاف|حذف معاف) ", "exempt"),
         (r"^(بن|مسدود|اخراج|تبچی|(?i:ban|kick))($|\s)", "ban"), (r"^(اخطار|حذف اخطار|(?i:warn|unwarn))$", "warn"),
         (r"^(سکوت|(?i:mute))($|\s(?!list))", "mute"),
         (r"^(سنجاق|حذف سنجاق)$", "pin"), (r"^(رفع سکوت|حذف سکوت|رفع مسدود|حذف مسدود|رهایی|(?i:unban|unmute))$", "free"),
         (r"^پنل$", None), (r"^اطلاعات گروه$", "info"), (r"^پیکربندی$", "config")]

RANKS = [("owners", "مالکان گروه"), ("seniors", "ارشد گروه"), ("deputies", "معاونین گروه"),
         ("mods", "مدیران گروه"), ("vip", "اعضای ویژه")]
STATES = [("muted", "کاربران سکوت"), ("banned", "کاربران مسدود"), ("warned", "کاربران اخطاری"),
          ("free_join", "کاربران معاف جوین"), ("free_add", "کاربران معاف اد")]


def jalali(d):
    """Gregorian date -> (year, month, day) in the Iranian calendar."""
    g = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    y2 = d.year + 1 if d.month > 2 else d.year
    days = (355666 + 365 * d.year + (y2 + 3) // 4 - (y2 + 99) // 100 + (y2 + 399) // 400
            + d.day + g[d.month - 1])
    y = -1595 + 33 * (days // 12053)
    days %= 12053
    y += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        y += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return y, 1 + days // 31, 1 + days % 31
    return y, 7 + (days - 186) // 30, 1 + (days - 186) % 30


WEEKDAYS = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]


def setup(core):
    router, db = Router(), core.db
    tasks, closers, pending, ads, bios, bot_ref = set(), {}, {}, {}, {}, []

    # ---------- helpers ----------
    async def cfg(chat_id):
        return DEF | await core.mget(chat_id)

    async def put(chat_id, key, value):
        await core.mput(chat_id, key, value)

    def spawn(coro):
        task = asyncio.create_task(coro)
        tasks.add(task)
        task.add_done_callback(tasks.discard)
        return task

    def later(seconds, fn):
        async def job():
            await asyncio.sleep(seconds)
            try:
                await fn()
            except TelegramAPIError:
                pass
        return spawn(job())

    async def is_owner(bot, chat_id, user_id):
        if core.OWNER_ID and user_id == core.OWNER_ID:
            return True
        if user_id in (await core.xget(chat_id)).get("owners", []):
            return True
        return (await bot.get_chat_member(chat_id, user_id)).status == "creator"

    async def allowed(bot, chat_id, user_id, perm):
        if perm is None:
            return True
        off = (await core.xget(chat_id)).get("useradm", {}).get(str(user_id), [])
        if perm not in off and perm not in (await cfg(chat_id))["adm_off"]:
            return True
        return await is_owner(bot, chat_id, user_id)

    def ask(chat_id, user_id, kind):
        pending[chat_id, user_id] = (kind, time.time() + 120)

    def report(bot, chat, user, line):
        """#پنلی report of a panel action, sent to the owners in private."""
        async def send():
            stamp_ = datetime.now(core.TEHRAN).strftime("%H:%M")
            history = [f"{stamp_} · {user.full_name} : {line}", *(await cfg(chat.id)).get("history", [])][:30]
            await put(chat.id, "history", history)
            if not (await cfg(chat.id)).get("panelreport", True):
                return
            now = datetime.now(core.TEHRAN)
            y, mo, day = jalali(now)
            link = (await core.xget(chat.id)).get("invite")
            text = (f"#پنلی\n• {line}\n━━ • ʀᴇᴘᴏʀᴛ • ━━\n• نام گروه : {html.escape(chat.title or '')}\n"
                    f"• آیدی گروه : <code>{chat.id}</code>\n"
                    + (f'• لینک گروه : <a href="{link}">ورود به گروه</a>\n' if link else "")
                    + f"• دستور دهنده : {who(user.id, user.full_name)}\n• ایدی عددی : <code>{user.id}</code>\n"
                    + (f"• نام کاربری : @{user.username}\n" if user.username else "")
                    + f"• ساعت : {now:%H:%M:%S}".translate(FA)
                    + "\n" + f"• تاریخ : {y}/{mo:02}/{day:02}".translate(FA))
            await core.creator_dm(bot, chat.id, text)
        spawn(send())

    core.is_owner, core.allowed, core.ask, core.report, core.spawn = is_owner, allowed, ask, report, spawn
    core.jalali = jalali

    async def notice(m, text, seconds=0):
        sent = await m.answer(text)
        if seconds:
            later(seconds, sent.delete)

    async def act(bot, chat_id, user_id, mode):
        if mode == "mute":
            await bot.restrict_chat_member(chat_id, user_id, ChatPermissions(can_send_messages=False))
        else:
            await bot.ban_chat_member(chat_id, user_id)
            if mode == "kick":
                await bot.unban_chat_member(chat_id, user_id)

    # ---------- remember who is muted / banned, apply the chosen durations ----------
    class Track(BaseRequestMiddleware):
        async def __call__(self, make, bot, method):
            kind = None
            if isinstance(method, RestrictChatMember):
                kind = "muted" if method.permissions.can_send_messages is False else "unmuted"
                seconds = (await cfg(method.chat_id))["mute_for"]
                if kind == "muted" and seconds and not method.until_date:
                    method = method.model_copy(update={"until_date": int(time.time()) + seconds})
            elif isinstance(method, BanChatMember):
                kind = "banned"
                seconds = (await cfg(method.chat_id))["ban_for"]
                if seconds and not method.until_date:
                    method = method.model_copy(update={"until_date": int(time.time()) + seconds})
            elif isinstance(method, UnbanChatMember):
                kind = "unbanned"
            result = await make(bot, method)
            if kind:
                key = "muted" if "mute" in kind else "banned"
                ids = set((await core.xget(method.chat_id)).get(key, []))
                ids = ids - {method.user_id} if kind.startswith("un") else ids | {method.user_id}
                await core.xput(method.chat_id, key, list(ids))
            return result

    # ---------- screens ----------
    def main_screen():
        return ("• به بخش تنظیمات پنلی ربات خوش آمدید :\n━━•── پنل ربات ──•━━", kb([
            [btn("مدیریت 👨‍💻", "z:s:manage", GREEN), btn("تنظیمات ⚙️", "z:s:set", GREEN)],
            [btn("پشتیبانی 👮", "h:support"), btn("راهنما 🗒", "h:main")],
            [btn("تنظیمات هوشمند ⚙️", "w:open", GREEN)],
            [btn("بستن پنل", "close")]]))

    back_main = lambda: btn("بازگشت ⊵", "z:s:main")
    back_manage = lambda: btn("بازگشت ⊵", "z:s:manage")
    back = lambda screen: btn("بازگشت ⊵", f"z:s:{screen}")

    def grid_page(n):
        one = lambda t, d, s=RED: [btn(t, d, s)]
        sub = lambda k: f"v:o:{k}:0"
        if n == "p1":
            rows = [one("آمار و پاکسازی 📊", "a:menu", GREEN),
                    one("• ضد پورن •", sub("porn")),
                    [btn("• ضدتبچی •", "z:s:tab"), btn("• ضدخیانت •", "z:s:betray")],
                    one("• قفل خودکار •", sub("auto")),
                    one("• ضد ممبر دزد •", sub("thief"), GREEN), one("• سامانه پیامکی •", sub("sms"), GREEN),
                    [btn("• ضد ریپورت •", sub("report"), GREEN), btn("• ضد سندر", sub("sender"))],
                    one("• خوشامدگویی •", sub("welcome"), GREEN),
                    [btn("عضویت اجباری •", sub("join")), btn("• افزودن اجباری", sub("add"))],
                    [btn("پیام طولانی(اسپم)", sub("long")), btn("• پیام رگباری(فلود)", sub("flood"))],
                    one("حالت ویژه گروه", sub("vip"), GREEN), one("► بخش بعدی", "z:s:p2"), [back("set")]]
            number = "اول"
        else:
            rows = [[btn("متن موقت • 📵", sub("temptext")), btn("• رسانه موقت", sub("temp"))],
                    [btn("لیمیت پیام • 📝", sub("limit")), btn("• واکنش دستور 💻", "z:s:cmd")],
                    [btn("فیلتر کلمات • 🤺", sub("words")), btn("• ترفیع خودکار 🎖", sub("up"))],
                    one("• تنظیمات سرویس تلگرام •", sub("service"), GREEN),
                    one("• دسترسی ویژه • 🎫", sub("vipaccess"), GREEN),
                    [btn("دسترسی مدیران • 🪪", "z:s:admins"), btn("• دسترسی گروه 🛡", sub("perms"))],
                    [btn("• گزارش فعالیت 📊", sub("actlog")), btn("گزارش حذف • 🗑", sub("dellog"))],
                    one("بخش قبلی ◄", "z:s:p1"), [back("set")]]
            number = "دوم"
        return title(f"بخش {number}"), kb(rows)

    async def screen(bot, chat_id, name, user_id):
        c = await cfg(chat_id)
        fa = lambda n: str(n).translate(FA)
        switch = lambda text, key, to, s=None: btn(f"{text} : {onoff(c[key])}", f"z:t:{key}:{to}",
                                                   s or (GREEN if c[key] else RED))
        cycle = lambda text, key, to, s=RED: btn(f"{text} : {CHOICES[key][c[key]]}", f"z:c:{key}:{to}", s)
        arrows = lambda key, to, label, step=1: [btn("❰", f"z:n:{key}:-{step}:{to}"), btn(label, "z:x", GREEN),
                                                 btn("❱", f"z:n:{key}:{step}:{to}")]
        four = lambda key, to: [btn(t, f"z:n:{key}:{d}:{to}") for t, d in (("«", -10), ("‹", -1), ("›", 1), ("»", 10))]

        def clean(key, to):
            text = f"{c[key]} ثانیه" if c[key] else "غیرفعال ✗"
            return [[btn(f"زمان پاکسازی گزارش : {text}", "z:x", GREEN)], arrows(key, to, f"| {c[key]} |", 5)]

        if name == "main":
            return main_screen()
        if name == "set":
            return (title("تنظیمات") + "\n✵ در این بخش می توانید با کلیک کردن یکی از دکمه ها تنظیمات ربات قابل اجرا می باشد .",
                    kb([[btn("قفل های اصلی 🛡", "p:main:0")], [btn("قفل های رسانه 🗓", "p:media:0")],
                        [btn("حالت های قفل 🔒", "p:mode:0", GREEN)], [btn("حالت های گروه ⚙️", "z:s:p1", GREEN)],
                        [back_main()]]))
        if name in ("p1", "p2"):
            return grid_page(name)
        if name == "manage":
            items = [("وضعیت اعتبار", "credit"), ("لیست های مدیریتی", "lists1"), ("لینک گروه", "link"),
                     ("تایمر گروه", "timer"), ("بخش ویسی", "voice"), ("بخش نریپ", "nrip"),
                     ("تنظیمات اختصاصی", "special"), ("ریست اطلاعات", "reset")]
            return title("بخش مدیریت"), kb([[btn(f"• {t} •", f"z:s:{k}")] for t, k in items] + [[back_main()]])
        if name == "credit":
            x, chat = await core.xget(chat_id), await bot.get_chat(chat_id)
            owner = next((a.user for a in await bot.get_chat_administrators(chat_id) if a.status == "creator"), None)
            left = int(x["expire"] - time.time())
            if left > 0:
                d, rest = divmod(left, 86400)
                h, rest = divmod(rest, 3600)
                credit = f"{fa(d)} روز و {fa(h)} ساعت و {fa(rest // 60)} دقیقه و {fa(rest % 60)} ثانیه"
                end = datetime.fromtimestamp(x["expire"], core.TEHRAN)
                y, mo, day = jalali(end)
                finish = fa(f"{y}/{mo:02}/{day:02}") + f" - {WEEKDAYS[end.weekday()]}"
            else:
                credit, finish = "تنظیم نشده", "-"
            owner_name = html.escape(owner.username or owner.full_name) if owner else "-"
            porn_left = int(c.get("porn_expire", 0) - time.time())
            porn_state = ("غیرفعال" if not c.get("porn") else
                          f"فعال ( {fa(porn_left // 86400)} روز مانده )" if porn_left > 0 else "بدون شارژ")
            text = ("┄┅━ اطلاعات گروه ━┅┄\n\n"
                    f"• مالک گروه : {owner_name}\n\n• نام گروه : {html.escape(chat.title or '')}\n\n"
                    f"• آیدی عددی : <code>{chat_id}</code>\n\n• اعتبار گروه : {credit}\n\n"
                    f"• پایان اعتبار : {finish}\n\n┄┅━ ضدپورن گروه ━┅┄\n\n"
                    f"• وضعیت ضدپورن : {porn_state}\n\n━━ • اعتبار گروه • ━━")
            return text, kb([[back_manage()]])
        if name in ("lists1", "lists2"):
            first = name == "lists1"
            rows = [[btn(f"• {t} •", f"z:a:list:{k}")] for k, t in (RANKS if first else STATES)]
            rows.append([btn("► بخش بعدی", "z:s:lists2") if first else btn("بخش قبلی ◄", "z:s:lists1")])
            rows.append([back_manage()])
            return title("صفحه اول" if first else "صفحه دوم"), kb(rows)
        if name == "link":
            return await core.link_screen(bot, chat_id)
        if name == "timer":
            row = lambda text, key: [btn(f"• {text} : {onoff(c[key])} •", f"z:t:{key}:timer", GREEN if c[key] else RED)]
            return title("تایمر گروه"), kb([
                row("تایمر نام", "name_timer"), [btn("• تنظیم نام •", "z:a:ask:name_text")],
                row("تایمر بیو", "bio_timer"), [btn("• تنظیم بیو •", "z:a:ask:bio_text")],
                [btn(f"• فونت ساعت : {CLOCK_FONT_NAMES[c.get('clock_font', 0)]} •", "noop", BLUE)],
                [btn(f"{'✓ ' if i == c.get('clock_font', 0) else ''}{name}", f"tmr:font:{i}",
                     GREEN if i == c.get("clock_font", 0) else RED) for i, name in enumerate(CLOCK_FONT_NAMES)],
                [back_manage()]])
        if name == "voice":
            return (title("بخش ویسی") + "\n\n✵ با فعال بودن «فحش ویس» ، پیام‌های صوتی گروه بررسی و در صورت داشتن فحش "
                    "(فارسی/انگلیسی/عربی) حذف می‌شوند .\n( تشخیص گفتار تجربی است )",
                    kb([[btn(f"• فحش ویس : {onoff(c['swearvoice'])} •", "z:t:swearvoice:voice",
                             GREEN if c["swearvoice"] else RED)], [back_manage()]]))
        if name == "nrip":
            row = lambda text, key: [btn(f"• {text} : {onoff(c[key])} •", f"z:t:{key}:nrip", GREEN if c[key] else RED)]
            return (title("بخش نریپ") + "\n\n✵ افراد داخل لیست نریپ نمی‌توانند روی پیام‌های کسی که آن‌ها را ثبت کرده ریپلای بزنند "
                    "( پیامشان حذف می‌شود ) .\n✵ حالت نریپ : چه کسانی بتوانند از دستورها ( نریپ / بریپ / لیست نریپ ) استفاده کنند .\n"
                    "✵ ارسال گزارش : اعلام حذف ریپلای در گروه ؛ پاکسازی گزارش : حذف خودکار آن گزارش بعد از چند ثانیه .",
                    kb([row("وضعیت", "nrip"), [btn(f"• حالت نریپ : {CHOICES['nrip_mode'][c['nrip_mode']]} •",
                                                   "z:c:nrip_mode:nrip", GREEN)],
                        row("ارسال گزارش", "nrip_report"), row("پاکسازی گزارش", "nrip_clean"),
                        [btn("• پاکسازی لیست افراد •", "z:a:nripclear", GREEN)], [back_manage()]]))
        if name == "special":
            who_limit = "ویژه، کاربران" if c["limit_vip"] else "کاربران"
            return (title("تنظیمات اختصاصی"),
                    kb([[btn(f"• اعمال محدودیت : | {who_limit} |", "z:t:limit_vip:special", GREEN)],
                        [back_manage()]]))
        if name == "reset":
            return (title("ریست اطلاعات") + "\n\n✵ همه قفل‌ها و تنظیمات این گروه پاک می‌شود (اعتبار می‌ماند).",
                    kb([[btn("بله، ریست کن", "z:a:reset")], [back_manage()]]))
        if name == "betray":
            return ("• جهت تنظیم بخش دکمه مورد نظر را انتخاب کنید :\n━━•── ضد خیانت ──•━━\n"
                    "✵ در این بخش می توانید ادمین خیانتکار که الکی ممبرهای گروه را حذف می کند را در گروه توسط ربات شناسایی کنید .",
                    kb([[switch("• قفل خیانت", "betray", "betray")],
                        [btn(f"• زمان بررسی : {fa(c['betray_window'])} ثانیه")],
                        [cycle("• حالت ضد خیانت", "betray_mode", "betray")],
                        [cycle("• موارد خیانت", "betray_cases", "betray", GREEN)],
                        four("betray_window", "betray"),
                        [btn(f"• تعداد بررسی : {fa(c['betray_count'])} کاربر")],
                        four("betray_count", "betray"), [btn("بازگشت ⊵", "z:s:p1")]]))
        if name == "tab":
            return title("ضد تبچی"), kb([
                [switch("آنتی بیولینک", "biolink", "tab")], [switch("وضعیت تبچی", "captcha", "tab")],
                [cycle("حالت تبچی", "tab_mode", "tab")], *clean("tab_clean", "tab"),
                [btn("ضد تبچی هوشمند", "z:s:smart")], [btn("پنل ممنوعیت", "z:s:ban", GREEN)], [back("p1")]])
        if name == "smart":
            return (title("ضد تبچی هوشمند") + "\n\n• زنجیره تبلیغ : تبلیغ یکسان از چند حساب یا در چند گروه ← تبچی کلی\n"
                    "• کپچا : فقط برای کاربران مشکوک ، پاسخ ندهند ← اخراج\n"
                    "• دوره آزمایشی : لینک و فوروارد تازه‌واردها حذف می‌شود\n\n"
                    "• مدیران ، ویژه‌ها و اعضای فعال معاف هستند .", kb([
                        [switch("زنجیره‌ی تبلیغ بین گروه‌ها", "chain", "smart")],
                        [switch("کپچا برای مشکوک‌ها", "susp", "smart")],
                        arrows("captcha_min", "smart", f"کپچا : {c['captcha_min']} دقیقه"),
                        [switch("دوره‌ی آزمایشی تازه‌واردها", "trial", "smart")],
                        arrows("trial_h", "smart", f"دوره : {c['trial_h']} ساعت"), [back("tab")]]))
        if name == "ban":
            return title("پنل ممنوعیت"), kb([
                [switch("وضعیت ممنوعیت", "ban_on", "ban")], [cycle("حالت تبچی", "ban_mode", "ban")],
                *clean("ban_clean", "ban"), [btn("مدیریت کلمات ممنوعه", "z:s:words", GREEN)], [back("tab")]])
        if name == "words":
            return title("لیست کلمات ممنوعه"), kb([
                [btn("افزودن کلمه", "z:a:ask:addword", GREEN)], [btn("حذف کلمه", "z:a:ask:delword")],
                [btn("لیست ممنوعیت", "z:s:wordlist", GREEN)], [back("ban")]])
        if name == "wordlist":
            words = c["banwords"]
            text = ("✵ لیست کلمات ممنوعه :\n" + html.escape("\n".join(words))[:3500]) if words \
                else "✵ لیست کلمات ممنوعه خالی است !"
            return text, kb([[btn("بازگشت ⊵", "z:s:words")]])
        if name == "cmd":
            text = (title("واکنش دستور") + "\n\n✵ قفل دستورات : کاربر عادی و ویژه نمی‌توانند دستورات فان و کاربردی را اجرا کنند ( ادمین و مالک معافند ).\n"
                    "✵ قفل ورود : هر کسی وارد گروه شود بلافاصله مسدود می‌شود.\n"
                    "✵ گزارش مالک : فعالیت‌های ادمین‌ها (بن/سکوت/اخراج/رفع مسدودی) به صورت خصوصی گزارش می‌شود.\n"
                    "✵ هشدار خصوصی : پیام «حذف شد / اخطار» فقط برای خودِ فرد نمایش داده می‌شود و بقیه‌ی گروه نمی‌بینند.\n"
                    "✵ حالت/تعداد اخطار : وقتی شمارنده‌ی اخطار یک کاربر به این عدد برسد ، طبق «حالت اخطار» مجازات می‌شود.")
            return text, kb([
                [switch("قفل دستورات", "cmdlock", "cmd")], [switch("قفل ورود", "joinlock", "cmd")],
                [switch("گزارش مالک", "actlog", "cmd")], [cycle("حالت گزارش", "report_to", "cmd")],
                [switch("گزارش لفت ممبر", "leftlog", "cmd")], [switch("هشدار خصوصی", "pvwarn", "cmd")],
                [cycle("حالت اخطار", "warn_mode", "cmd")],
                [btn("‹", "z:n:warn_limit:-1:cmd", GREEN), btn(f"تعداد اخطار : {c['warn_limit']}", "z:x", GREEN),
                 btn("›", "z:n:warn_limit:1:cmd", GREEN)],
                [cycle("حالت سکوت", "mute_for", "cmd")], [cycle("حالت مسدود", "ban_for", "cmd")], [back("p2")]])
        if name == "admins":
            rows = [[btn(f"{t} : {onoff(k not in c['adm_off'])}", f"z:a:perm:{k}",
                         GREEN if k not in c["adm_off"] else RED)] for k, t in ADMIN_PERMS]
            rows += [[btn("◆ محدودیت مالکین و معاونین", "z:a:soon")], [back("p2")]]
            return (title("دسترسی مدیران") + "\n\n✵ در این قسمت مشخص کنید مدیران گروه به کدام بخش از ربات دسترسی داشته باشند .\n\n"
                    "✓ سبز : فعال ( مدیران دسترسی دارند )\n✗ قرمز : غیرفعال ( صرفا مالک گروه دسترسی دارد )\n\n"
                    "◆ صرفا مالک گروه به این پنل دسترسی دارد !", kb(rows))
        return main_screen()

    async def main_link(bot, chat_id):
        link = (await core.xget(chat_id)).get("invite")
        if not link:
            link = (await bot.create_chat_invite_link(chat_id, name="D4RK")).invite_link
            await core.xput(chat_id, "invite", link)
        return link

    # ---------- panel auto close ----------
    def keep_open(m):
        key = (m.chat.id, m.message_id)
        if old := closers.pop(key, None):
            old.cancel()

        async def close():
            closers.pop(key, None)
            await m.edit_text("• پنل مدیریتی به صورت خودکار بسته شد !")
            if seconds := (await cfg(m.chat.id)).get("selfdel"):
                later(seconds, m.delete)
        closers[key] = later(AUTO_CLOSE, close)

    async def touch(handler, c: CallbackQuery, data):
        if c.message and c.data:
            if c.data == "close":
                if old := closers.pop((c.message.chat.id, c.message.message_id), None):
                    old.cancel()
            elif (c.message.chat.id, c.message.message_id) in closers:
                keep_open(c.message)
        return await handler(c, data)

    core.keep_open = keep_open

    async def show(c, bot, name):
        text, markup = await screen(bot, c.message.chat.id, name, c.from_user.id)
        try:
            await c.message.edit_text(text, reply_markup=markup)
        except TelegramAPIError as e:
            if "not modified" not in str(e):
                core.log.warning("panel %s: %s", name, e)

    group = F.chat.type.in_({"group", "supergroup"})

    @router.message(group, F.text == "پنل")
    async def open_panel(m: Message, bot: Bot):
        if await core.sender_is_admin(m, bot) and await core.get_locks(m.chat.id) is not None:
            text, markup = main_screen()
            keep_open(await m.reply(text, reply_markup=markup))
            if m.from_user and not m.sender_chat:
                report(bot, m.chat, m.from_user, "پنل در گروه باز شد .")

    # old entry points of the previous menus lead to the new screens
    OLD = {"home": "main", "q:set": "set", "v:g:1:0": "p1", "v:g:2:0": "p2",
           "v:o:betray:0": "betray", "v:o:captcha:0": "tab", "v:o:cmd:0": "cmd", "v:o:admins:0": "admins"}
    MANAGE = {"manage", "credit", "lists1", "lists2", "link", "timer", "voice", "nrip", "special", "reset"}

    @router.callback_query(F.data.startswith("z:") | F.data.in_(set(OLD)))
    async def click(c: CallbackQuery, bot: Bot):
        chat_id, uid = c.message.chat.id, c.from_user.id
        if not await core.is_admin(bot, chat_id, uid) or await core.get_locks(chat_id) is None:
            return await c.answer(WRONG, show_alert=True)
        parts = ["z", "s", OLD[c.data]] if c.data in OLD else c.data.split(":")
        kind = parts[1]
        if kind == "x":
            return await c.answer(WRONG, show_alert=True)
        target = parts[-1]
        if kind == "a":
            target = "admins" if parts[2] == "perm" else None
        # management section needs "پنل مدیریتی"; the permissions page is owner only
        if target == "admins" and not await is_owner(bot, chat_id, uid):
            return await c.answer("◆ صرفا مالک گروه به این پنل دسترسی دارد !", show_alert=True)
        if (target in MANAGE - {"link"} or (kind == "a" and parts[2] in ("list", "reset", "nripclear"))) \
                and not await allowed(bot, chat_id, uid, "panel"):
            return await c.answer("پنل مدیریتی فقط برای مالک گروه فعاله.", show_alert=True)
        if target == "link":
            if not await allowed(bot, chat_id, uid, "link"):
                return await c.answer("دسترسی دریافت لینک نداری.", show_alert=True)
        try:
            if kind == "s":
                await show(c, bot, target)
                return await c.answer()
            c_ = await cfg(chat_id)
            toast = alert = None
            if kind == "t":
                key = parts[2]
                value = not c_[key]
                if key == "swearvoice" and value and not core.stt_ready():
                    return await c.answer("برای فحش ویس باید STT_URL و STT_KEY و STT_MODEL تنظیم بشه (README).",
                                          show_alert=True)
                await put(chat_id, key, value)
                if key == "biolink":
                    alert = ("🚫 آنتی بیولینک فعال شد !\nکاربرانی که در بیوگرافی‌شان لینک باشد بن می‌شوند."
                             if value else "آنتی بیولینک غیرفعال شد !")
                elif key == "betray":
                    alert = f"قفل خیانت ادمین ها {'فعال' if value else 'غیرفعال'} شد!"
                elif key in ("name_timer", "bio_timer"):
                    alert = f"✵ وضعیت تایمر {'نام' if key == 'name_timer' else 'بیو'} تغییر کرد ."
                    await timer_toggle(bot, chat_id, key, value)
            elif kind == "c":
                key = parts[2]
                order = list(CHOICES[key])
                await put(chat_id, key, order[(order.index(c_[key]) + 1) % len(order)])
            elif kind == "n":
                key, (low, high) = parts[2], LIMITS[parts[2]]
                value = min(high, max(low, c_[key] + int(parts[3])))
                if value == c_[key]:
                    return await c.answer()
                await put(chat_id, key, value)
                if key == "betray_window":
                    toast = f"• حساسیت قفل خیانت {value} ثانیه تنظیم شد !"
                elif key == "betray_count":
                    toast = f"• تعداد بررسی خیانت {value} عدد تنظیم شد !"
            else:
                return await action(c, bot, parts[2], parts[3] if len(parts) > 3 else None)
            label = {"t": "تغییر وضعیت", "c": "تغییر حالت", "n": "تغییر مقدار"}[kind]
            report(bot, c.message.chat, c.from_user, f"{label} « {parts[2]} » : {(await cfg(chat_id))[parts[2]]}")
            await show(c, bot, target)
            await c.answer(alert or toast, show_alert=bool(alert))
        except TelegramAPIError as e:
            core.log.warning("panel action %s: %s", c.data, e)
            await c.answer("انجام نشد. دسترسی‌های ربات رو چک کن.", show_alert=True)

    async def action(c, bot, what, arg):
        chat_id, uid = c.message.chat.id, c.from_user.id
        if what == "soon":
            return await c.answer("روی پیام مدیر ریپلای کن : «پنل کاربر» ← تنظیم ادمین", show_alert=True)
        if what == "perm":
            off = set((await cfg(chat_id))["adm_off"]) ^ {arg}
            await put(chat_id, "adm_off", sorted(off))
            await show(c, bot, "admins")
        elif what == "list":
            names = dict(RANKS + STATES)
            if arg == "warned":
                ids = [r[0] for r in await db.run("SELECT user_id FROM warns WHERE chat_id=?", chat_id)]
            else:
                ids = (await core.xget(chat_id)).get(arg, [])
            text = f"• {names[arg]} :\n\n" + ("\n".join(who(i) for i in ids[:80]) if ids else "✵ لیست خالی است !")
            back_to = "lists1" if arg in dict(RANKS) else "lists2"
            await c.message.edit_text(text, reply_markup=kb([[btn("بازگشت ⊵", f"z:s:{back_to}")]]))
        elif what == "ask":
            pending[chat_id, uid] = (arg, time.time() + 120)
            label = {"name_text": "متن نام", "bio_text": "متن بیو", "addword": "کلمه", "delword": "کلمه"}[arg]
            return await c.answer(f"✵ لطفا ظرف 2 دقیقه ، {label} موردنظر خود را در گروه ارسال کنید .", show_alert=True)
        elif what == "nripclear":
            await put(chat_id, "nrip_list", {})
            return await c.answer("✵ لیست نریپ پاکسازی شد .", show_alert=True)
        elif what == "reset":
            if not await is_owner(bot, chat_id, uid):
                return await c.answer("فقط مالک گروه", show_alert=True)
            expire = (await core.xget(chat_id))["expire"]
            await db.run("DELETE FROM cfg WHERE chat_id=?", chat_id)
            await db.run("DELETE FROM cfg2 WHERE chat_id=?", chat_id)
            await db.run("DELETE FROM warns WHERE chat_id=?", chat_id)
            core.drop_cache(chat_id)
            await core.xput(chat_id, "expire", expire)
            await core.save_locks(chat_id, {})
            await show(c, bot, "manage")
            return await c.answer("✵ اطلاعات گروه ریست شد .", show_alert=True)
        await c.answer()

    core.main_link = main_link

    # ---------- name / bio timer ----------
    async def stamp(bot, chat_id, c):
        now = datetime.now(core.TEHRAN).strftime("%H:%M")
        if c["name_timer"]:
            await bot.set_chat_title(chat_id, f"{c['name_text']} ◷ {now}"[:128])
        if c["bio_timer"]:
            await bot.set_chat_description(chat_id, f"{c['bio_text']} ◷ {now}".strip()[:255])

    async def timer_toggle(bot, chat_id, key, on):
        chat = await bot.get_chat(chat_id)
        text_key = "name_text" if key == "name_timer" else "bio_text"
        c = await cfg(chat_id)
        if on:
            if not c[text_key]:
                current = chat.title if key == "name_timer" else chat.description
                await put(chat_id, text_key, re.sub(r"\s*◷.*$", "", current or ""))
            await stamp(bot, chat_id, await cfg(chat_id))
        elif key == "name_timer" and c["name_text"]:
            await bot.set_chat_title(chat_id, c["name_text"][:128])
        elif key == "bio_timer":
            await bot.set_chat_description(chat_id, c["bio_text"][:255])

    core.timer_toggle = timer_toggle

    async def clock(bot):
        while True:
            await asyncio.sleep(60 - time.time() % 60)
            try:
                for (chat_id,) in await db.run("SELECT chat_id FROM groups"):
                    try:
                        await stamp(bot, chat_id, await cfg(chat_id))
                    except TelegramAPIError as e:
                        core.log.warning("timer %s: %s", chat_id, e)
            except Exception:  # keep the clock alive through database hiccups
                core.log.exception("timer loop")

    async def init(bot):
        bot.session.middleware(Track())
        bot_ref.append(spawn(clock(bot)))

    # ---------- per message behaviour ----------
    async def has_bio_link(bot, user_id):
        stamp_, bad = bios.get(user_id, (0, False))
        if time.time() - stamp_ > 3600:
            try:
                bio = (await bot.get_chat(user_id)).bio or ""
            except TelegramAPIError:
                bio = ""
            bad = bool(LINK.search(bio) or re.search(r"@\w{4,}", bio))
            bios[user_id] = (time.time(), bad)
        return bad

    async def answer_pending(m, c):
        key = (m.chat.id, m.from_user.id)
        kind, deadline = pending.get(key, (None, 0))
        if not kind or not m.text or time.time() > deadline:
            pending.pop(key, None)
            return False
        del pending[key]
        value = m.text.strip()
        if handler := getattr(core, "answers", {}).get(kind):
            await m.reply(await handler(m, kind, value) or "✅ ذخیره شد.")
            return True
        if kind in ("addword", "delword"):
            words = set(c["banwords"])
            words = words | {value.lower()} if kind == "addword" else words - {value.lower()}
            await put(m.chat.id, "banwords", sorted(words))
        else:
            await put(m.chat.id, kind, value)
        await m.reply("✅ ذخیره شد.")
        return True

    async def guard(bot, m, c):
        """True when the message was consumed here."""
        chat_id, user, text = m.chat.id, m.from_user, core.text_of(m)
        if m.new_chat_members:
            for u in m.new_chat_members:
                if u.is_bot:
                    continue
                joined = dict((await core.xget(chat_id)).get("joined", {}))
                joined = {k: v for k, v in joined.items() if time.time() - v < 7 * 86400}
                joined[str(u.id)] = int(time.time())
                await core.xput(chat_id, "joined", joined)
                if c["biolink"] and await has_bio_link(bot, u.id):
                    await bot.ban_chat_member(chat_id, u.id)
            return False
        if m.left_chat_member:
            if c["leftlog"]:
                u = m.left_chat_member
                await core.creator_dm(bot, chat_id, f"🚪 {who(u.id, u.full_name)} از گروه خارج شد.")
            return False
        if m.sender_chat or m.is_automatic_forward:
            return False

        # no-reply list
        target = m.reply_to_message.from_user if m.reply_to_message else None
        if c["nrip"] and target and user.id in c["nrip_list"].get(str(target.id), []):
            await core.removed(m, bot, "ریپلای روی کاربری که برایش نریپ شده")
            await m.delete()
            if c["nrip_report"]:
                await notice(m, f"🚫 {who(user.id, user.full_name)} اجازه ریپلای روی این کاربر رو نداری.",
                             10 if c["nrip_clean"] else 0)
            return True

        if await core.sender_is_admin(m, bot):
            return False
        x = await core.xget(chat_id)
        if user.id in x["vip"] and not c["limit_vip"]:
            return False
        if c["cmdlock"] and core.is_fun(text):
            await core.removed(m, bot, "قفل دستورهای سرگرمی")
            await m.delete()
            return True
        if c["biolink"] and await has_bio_link(bot, user.id):
            await core.removed(m, bot, "لینک در بیو ( کاربر مسدود شد )")
            await m.delete()
            await bot.ban_chat_member(chat_id, user.id)
            return True
        if c["swearvoice"] and m.voice and await core.voice_swears(bot, m):
            await core.removed(m, bot, "فحش در پیام صوتی")
            await m.delete()
            return True
        fresh = time.time() - x.get("joined", {}).get(str(user.id), 0) < c["trial_h"] * 3600
        entity_types = {e.type for e in (m.entities or m.caption_entities or [])}
        linked = bool(LINK.search(text) or entity_types & {"url", "text_link"})
        if c["trial"] and fresh and (linked or m.forward_origin):
            await core.removed(m, bot, "لینک یا فوروارد در دوره‌ی آزمایشی عضویت")
            await m.delete()
            return True
        if c["ban_on"] and any(w in text.lower() for w in c["banwords"]):
            await m.delete()
            await act(bot, chat_id, user.id, "ban" if c["ban_mode"] == "global" else c["ban_mode"])
            await notice(m, f"⛔️ {who(user.id, user.full_name)} به خاطر کلمه ممنوعه حذف شد.", c["ban_clean"])
            return True
        if c["captcha"] and c["chain"] and linked and len(text) > 15:
            key, now = re.sub(r"\W+", "", text.lower())[:200], time.time()
            seen = {k: v for k, v in ads.get(key, {}).items() if now - v < 600}
            seen[chat_id, user.id] = now
            ads[key] = seen
            if len(ads) > 2000:
                ads.pop(next(iter(ads)))
            if len(seen) > 1:  # same ad from several accounts, or in several groups
                await m.delete()
                for other_chat, other in seen:
                    try:
                        await act(bot, other_chat, other, c["tab_mode"])
                    except TelegramAPIError:
                        pass
                await core.count(m.chat.id, "tabchi", user.id)
                await notice(m, f"🤖 تبچی شناسایی شد: {who(user.id, user.full_name)}", c["tab_clean"])
                return True
        return False

    async def command(bot, m, c):
        """The text commands added by this module. True when handled."""
        text, reply, chat_id = m.text or "", m.reply_to_message, m.chat.id
        target = reply.from_user if reply else None
        if text in ("نریپ", "بریپ", "لیست نریپ"):
            if c["nrip_mode"] == "staff" and not await core.sender_is_admin(m, bot):
                return False
            data = dict(c["nrip_list"])
            mine = set(data.get(str(m.from_user.id), []))
            if text == "لیست نریپ":
                await m.reply("\n".join(who(i) for i in mine) or "✵ لیست نریپ خالی است !")
            elif not target:
                await m.reply("روی پیام کاربر ریپلای کن.")
            else:
                mine = mine | {target.id} if text == "نریپ" else mine - {target.id}
                data[str(m.from_user.id)] = sorted(mine)
                await put(chat_id, "nrip_list", data)
                await m.reply("✅ انجام شد.")
            return True
        match = re.match(r"^(تنظیم ارشد|عزل ارشد|معاف جوین|حذف معاف جوین|معاف اد|حذف معاف اد|"
                         r"سنجاق|حذف سنجاق|رهایی|لینک|دریافت لینک|تگ|اطلاعات گروه|پیکربندی|لغو پاکسازی)$", text)
        if not match or not await core.sender_is_admin(m, bot):
            return False
        action_ = match[1]
        if "ارشد" in action_ or "معاون" in action_:
            if not await is_owner(bot, chat_id, m.from_user.id):
                await m.reply("فقط مالک گروه")
                return True
            key = "seniors" if "ارشد" in action_ else "deputies"
        elif "معاف" in action_:
            key = "free_join" if "جوین" in action_ else "free_add"
        else:
            key = None
        if key or action_ in ("سنجاق", "رهایی"):
            if not target:
                await m.reply("روی پیام کاربر ریپلای کن.")
                return True
        if key:
            ids = set((await core.xget(chat_id)).get(key, []))
            ids = ids - {target.id} if action_.startswith(("عزل", "حذف")) else ids | {target.id}
            await core.xput(chat_id, key, sorted(ids))
        elif action_ == "سنجاق":
            await bot.pin_chat_message(chat_id, reply.message_id)
        elif action_ == "حذف سنجاق":
            await bot.unpin_chat_message(chat_id, message_id=reply.message_id if reply else None)
        elif action_ == "رهایی":
            await bot.restrict_chat_member(chat_id, target.id, (await bot.get_chat(chat_id)).permissions)
            await bot.unban_chat_member(chat_id, target.id, only_if_banned=True)
        elif action_ in ("لینک", "دریافت لینک"):
            try:
                text_, markup = await core.link_screen(bot, chat_id)
                await m.reply(text_, reply_markup=markup)
            except TelegramAPIError:
                await m.reply("انجام نشد. ربات دسترسی «دعوت با لینک» لازم داره.")
            return True
        elif action_ == "تگ":
            rows = await db.run("SELECT user_id, name FROM stats WHERE chat_id=? GROUP BY user_id LIMIT 50", chat_id)
            for i in range(0, len(rows), 5):
                await m.answer(" ".join(who(u, n) for u, n in rows[i:i + 5]))
            return True
        elif action_ == "اطلاعات گروه":
            count = await bot.get_chat_member_count(chat_id)
            await m.reply(f"• نام گروه : {html.escape(m.chat.title or '')}\n• آیدی : <code>{chat_id}</code>\n• اعضا : {count}")
            return True
        elif action_ == "پیکربندی":
            core.admin_cache.pop(chat_id, None)
        elif action_ == "لغو پاکسازی":
            await m.reply("پاکسازی متوقف شد ." if core.cancel_purge(chat_id) else "پاکسازی در حال اجرایی وجود ندارد .")
            return True
        await m.reply("✅ انجام شد.")
        return True

    async def middleware(handler, m: Message, data):
        if m.chat.type not in ("group", "supergroup") or await core.get_locks(m.chat.id) is None \
                or await core.expired(m.chat.id):
            return await handler(m, data)
        bot, c = data["bot"], await cfg(m.chat.id)
        try:
            if m.from_user and m.from_user.id == bot.id and (m.new_chat_title or m.new_chat_photo):
                return await m.delete()
            if m.from_user and await core.sender_is_admin(m, bot):
                if await answer_pending(m, c):
                    return
                if m.text and not m.sender_chat:
                    perm = next((p for rx, p in NEEDS if re.search(rx, m.text)), None)
                    if not await allowed(bot, m.chat.id, m.from_user.id, perm):
                        return await m.reply("دسترسی این دستور فقط برای مالک گروه فعاله.")
            if m.from_user and await guard(bot, m, c):
                return
            if m.from_user and m.text and await command(bot, m, c):
                return
        except TelegramAPIError as e:
            core.log.warning("mgmt %s: %s", m.chat.id, e)
        return await handler(m, data)

    return router, middleware, touch, init
