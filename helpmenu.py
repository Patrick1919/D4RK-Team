"""D4RK Team - the help menu and the support screen"""
import os

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, Message

from lang import english
from ui import GREEN, RED, back, btn, kb, title

OWNER_ID = int(os.getenv("OWNER_ID", "0"))


def commands(intro, fa, en=()):
    """Every screen lists both languages; the English column follows the Persian one when not given."""
    en = en or [e for e in map(english, fa) if e]
    text = intro + "\n\n• دستورات فارسی :\n\n" + "\n".join(f"🅵 <code>{c}</code>" for c in fa)
    return text + ("\n\n━━━━━━━━━━━━\n\n• دستورات انگلیسی :\n\n" + "\n".join(f"🅴 <code>{c}</code>" for c in en)
                   if en else "")


# page -> (title, text, parent)
PAGES = {
    "owner": ("مالک گروه", commands("• مالک ربات دسترسی کامل به تنظیمات گروه دارد .",
                                    ["مالک", "حذف مالک", "لیست مالکان"], ["SetOwner", "RemOwner", "OwnerList"]), "rank"),
    "mod": ("ادمین ربات", commands("• «ترفیع» کاربر را ادمین واقعی گروه می‌کند .",
                                   ["ترفیع", "عزل", "ادمین", "عزل مدیر", "لیست مدیران"],
                                   ["Promote", "Demote", "Modlist"]), "rank"),
    "deputy": ("معاون ربات", commands("• معاون به تنظیمات و دستورهای مدیریتی دسترسی دارد .",
                                      ["تنظیم معاون", "حذف معاون", "لیست معاون ها"],
                                      ["setnazem", "remnazem", "nazemlist"]), "rank"),
    "vip": ("عضو ویژه", commands("• عضو ویژه از قفل‌ها معاف است .",
                                 ["ویژه", "حذف ویژه", "لیست ویژه", "پاکسازی اعضای ویژه", "ویژه 1 ساعت"],
                                 ["SetVip", "DemVip", "VipList", "Clean VipList"]), "rank"),
    "honor": ("عضو افتخاری", commands("• مدیر افتخاری فقط عنوان دارد ؛ از قفل‌ها معاف نیست و نمی‌تواند اخراج یا محدود کند .",
                                      ["مدیریت", "حذف مدیریت", "لیست مدیران افتخاری"], ["manage", "modlisttest"]), "rank"),
    "ban": ("مسدود", commands("• روی پیام کاربر ریپلای کنید ( یا آیدی عددی بنویسید ) .",
                              ["مسدود", "حذف مسدود", "لیست مسدود", "پاکسازی لیست مسدود", "اخراج"],
                              ["ban", "unban", "ban list", "clean banlist", "kick"]), "limit"),
    "mute": ("سکوت", commands("• «سکوت 10» یعنی ده دقیقه سکوت .",
                              ["سکوت", "حذف سکوت", "لیست سکوت", "پاکسازی لیست سکوت"],
                              ["mute", "unmute", "mute list", "clean mutelist"]), "limit"),
    "warn": ("اخطار", commands("• با رسیدن اخطارها به حد نصاب ، مجازات اعمال می‌شود .",
                               ["اخطار", "حذف اخطار", "لیست اخطار", "پاکسازی لیست اخطار"], ["warn", "unwarn"]), "limit"),
    "tabchi": ("تبچی", commands("• تبچی مسدود می‌شود و اگر دوباره وارد شود بیرون می‌رود . «تبچی کلی» مخصوص رئیس ربات است .",
                                ["تبچی", "حذف تبچی", "لیست تبچی", "پاکسازی لیست تبچی", "تبچی کلی", "حذف تبچی کلی"]),
               "limit"),
    "title": ("لقب دادن", commands("• لقب داخل ربات ثبت می‌شود . «عنوان» فقط برای ادمینی که خود ربات ادمین کرده .",
                                   ["تنظیم لقب متن", "حذف لقب", "تنظیم عنوان متن", "حذف عنوان متن"],
                                   ["setrank متن", "delrank", "setCustomTitle متن", "remCustomTitle"]), "manage"),
    "users": ("پنل کاربر", commands("• روی پیام کاربر ریپلای کنید .", ["پنل کاربر"]), "manage"),
    "locks": ("قفل اصلی و رسانه", commands("• قفل‌ها از «تنظیمات» یا با دستور فعال می‌شوند .",
                                           ["قفل لینک", "باز کردن لینک", "قفل رسانه", "قفل گروه", "باز کردن گروه",
                                            "قفل خودکار 23 7", "قفل پورن"], ["Lock لینک", "Unlock لینک"]), "set"),
    "clean": ("پاکسازی", commands("• فقط پیام‌های ۴۸ ساعت اخیر قابل حذف هستند ( محدودیت تلگرام ) .",
                                  ["پاکسازی", "پاکسازی 100", "پاکسازی همه", "پاکسازی رسانه", "پاکسازی عکس",
                                   "پاکسازی کاربر", "لغو پاکسازی"]), "set"),
    "tag": ("تگ", commands("• با «تگ» پنل تگ باز می‌شود . دستورهای مستقیم را هم می‌توانی بنویسی :",
                            ["تگ", "تگ همه", "تگ کاربران", "تگ مدیران", "تگ ویژه", "تگ فعال", "تگ غیرفعال", "توقف تگ"]), "manage"),
    "other": ("سایر", commands("• دستورهای کاربردی .",
                               ["پنل", "نصب", "لینک", "تگ", "اطلاعات گروه", "قوانین", "تنظیم قوانین", "آمار", "وضعیت",
                                "فیلتر کلمه", "حذف فیلتر کلمه", "لیست فیلتر", "نریپ", "بریپ", "راهنمای پیشرفته"]), "set"),
}
MENUS = {
    "main": ("راهنما", [[("• عزل و ارتقا 🎖", "rank", GREEN)],
                        [("• تنظیمات", "set", GREEN), ("• مدیریت 👮", "manage", GREEN)],
                        [("• آمار گروه 📊", "stats", RED), ("• سرگرمی ها", "fun", RED)],
                        [("• بازی‌های گروهی 🎲", "games", RED), ("• سرگرمی 🎨", "funzone", RED)]], None),
    "rank": ("عزل و ارتقا", [[("مالک گروه", "owner", RED), ("ادمین ربات", "mod", RED)],
                             [("معاون ربات", "deputy", RED), ("عضو ویژه", "vip", RED)],
                             [("عضو افتخاری", "honor", RED)]], "main"),
    "manage": ("مدیریت", [[("• مدیریتی", "admin", RED), ("• محدودیتی", "limit", RED)],
                           [("• لقب دادن", "title", GREEN), ("• تگ 🏷", "tag", GREEN)]],
               "main"),
    "admin": ("مدیریتی", [[("پنل کاربر", "users", RED), ("سایر دستورها", "other", RED)]], "manage"),
    "limit": ("محدودیتی", [[("مسدود", "ban", RED), ("سکوت", "mute", RED)], [("اخطار", "warn", RED), ("تبچی", "tabchi", RED)]],
              "manage"),
    "set": ("راهنمای تنظیمات", [[("قفل اصلی و رسانه", "locks", GREEN)], [("پاکسازی", "clean", GREEN)],
                                [("سایر دستورها", "other", RED)]], "main"),
}
SIMPLE = {"stats": ("آمار گروه", commands("• آمار پیام‌های گروه .", ["آمار", "عملکرد گروه", "عملکرد کاربر"])),
          "fun": ("سرگرمی ها", commands("• بازی‌ها و سرگرمی .", ["تاس", "دارت", "بولینگ", "فوتبال", "بسکتبال", "اسلات",
                                                                "حدس عدد", "سنگ کاغذ قیچی", "دوز", "ربات سوال"])),
          "games": ("بازی‌های گروهی", commands("• بازی‌های چندنفره و متنی . «پایان بازی» بازی را تمام می‌کند .",
                                               ["جرئت حقیقت", "تنظیمات جرئت حقیقت", "اسم فامیل", "اسم فامیل کامل",
                                                "مافیا", "مافیای کامل", "وردل", "وردل فارسی", "امتیاز امروز", "پایان بازی"])),
          "funzone": ("سرگرمی", commands("• ابزارهای سرگرمی و تصویر .",
                                         ["سرگرمی", "به عکس", "به استیکر", "تقویم", "شعبده", "آب و هوا", "ساعت", "تاریخ"]))}


def page(name):
    if name in MENUS:
        head, grid, parent = MENUS[name]
        rows = [[btn(t, f"h:{k}", style) for t, k, style in line] for line in grid]
        return title(head), kb(rows + [back(f"h:{parent}" if parent else "z:s:main")])
    if name in PAGES:
        head, text, parent = PAGES[name]
    else:
        (head, text), parent = SIMPLE[name], "main"
    return f"━━━━━━━━━━━━\n<b>{head}</b>\n━━━━━━━━━━━━\n\n{text}", kb([back(f"h:{parent}")])


def setup(core):
    router = Router()

    def support_screen():
        owner = f"tg://user?id={OWNER_ID}" if OWNER_ID else None
        links = [("• نصب کننده 👨‍💻", os.getenv("INSTALLER_URL") or os.getenv("SUPPORT_URL")),
                 ("• مالک ربات 👤", os.getenv("OWNER_URL") or owner), ("• کانال ربات 📢", os.getenv("CHANNEL_URL"))]
        rows = [[btn(t, url=url)] for t, url in links if url]
        note = "" if rows else "• هنوز لینک پشتیبانی تنظیم نشده ( SUPPORT_URL , CHANNEL_URL ) ."
        return title("پشتیبانی", note), kb(rows + [back("z:s:main")])

    @router.message(F.chat.type.in_({"group", "supergroup"}), F.text == "راهنما")
    async def open_help(m: Message, bot: Bot):
        if await core.sender_is_admin(m, bot) and await core.get_locks(m.chat.id) is not None:
            text, markup = page("main")
            core.keep_open(await m.reply(text, reply_markup=markup))

    @router.callback_query(F.data.startswith("h:") | (F.data == "help") | (F.data == "q:support"))
    async def click(c: CallbackQuery, bot: Bot):
        chat_id = c.message.chat.id
        if not await core.is_admin(bot, chat_id, c.from_user.id) or await core.get_locks(chat_id) is None:
            return await c.answer("کاربر عزیز اشتباه میزنی :(", show_alert=True)
        name = {"help": "h:main", "q:support": "h:support"}.get(c.data, c.data)[2:]
        text, markup = support_screen() if name == "support" else page(name)
        try:
            await c.message.edit_text(text, reply_markup=markup)
        except TelegramAPIError as e:
            if name == "support" and "PRIVACY" in str(e).upper():  # owner hides tg://user links
                await c.message.edit_text(text, reply_markup=kb([back("z:s:main")]))
        await c.answer()

    return router
