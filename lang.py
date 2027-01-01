"""D4RK Team - every command in English too.
The English form is rewritten to the Persian one after the guards have seen the original text."""
import re

# things that can follow lock / unlock / clean
NOUNS = {"link": "لینک", "photo": "عکس", "video": "فیلم", "gif": "گیف", "sticker": "استیکر", "voice": "ویس",
         "music": "موزیک", "file": "فایل", "forward": "فوروارد", "videonote": "فیلم سلفی", "poll": "نظرسنجی",
         "location": "لوکیشن", "contact": "مخاطب", "hashtag": "هشتگ", "username": "یوزرنیم", "swear": "فحش",
         "english": "انگلیسی", "media": "رسانه", "all": "همه", "group": "گروه", "porn": "پورن",
         "mention": "منشن", "phone": "شماره", "inline": "ربات اینلاین", "reply": "ریپلای", "persian": "فارسی",
         "text": "متن", "story": "استوری", "dice": "تاس", "videonote": "فیلم سلفی"}
CLEAN_ONLY = {"user": "کاربر", "bot": "ربات", "text": "متن", "service": "پیام سرویس"}
# Persian -> English, for commands that are one fixed phrase
EXACT = {
    "پنل": "panel", "نصب": "install", "راهنما": "help", "لینک": "link", "دریافت لینک": "getlink", "تگ": "tag",
    "اطلاعات گروه": "gpinfo", "قوانین": "rules", "تنظیم قوانین": "setrules", "آمار": "stats", "آمار کل": "fullstats",
    "وضعیت": "status", "پنل کاربر": "userpanel", "پاکسازی": "clean", "لغو پاکسازی": "stopclean", "اعتبار": "credit",
    "نجوا": "whisper", "سنجاق": "pin", "حذف سنجاق": "unpin", "رهایی": "release", "پیکربندی": "config",
    "عملکرد گروه": "gpreport", "عملکرد کاربر": "userreport", "لیست فیلتر": "filterlist", "نریپ": "noreply",
    "بریپ": "allowreply", "لیست نریپ": "noreplylist", "لیست اخطار": "warnlist", "لیست تبچی": "tabchilist",
    "پاکسازی لیست اخطار": "clean warnlist", "تنظیم متن خوشامد": "setwelcome", "راهنمای پیشرفته": "advancedhelp",
    "تاس": "dice", "دارت": "dart", "بولینگ": "bowling", "فوتبال": "football", "بسکتبال": "basketball",
    "اسلات": "slot", "حدس عدد": "guess", "سنگ کاغذ قیچی": "rps", "دوز": "xo",
    # moderation: the English words are understood by members.py itself
    "سکوت": "mute", "حذف سکوت": "unmute", "مسدود": "ban", "حذف مسدود": "unban", "اخطار": "warn",
    "حذف اخطار": "unwarn", "اخراج": "kick", "تبچی": "tabchi", "حذف تبچی": "untabchi", "تبچی کلی": "gtabchi",
    "حذف تبچی کلی": "ungtabchi", "مالک": "setowner", "حذف مالک": "remowner", "ترفیع": "promote", "عزل": "demote",
    "تنظیم معاون": "setnazem", "حذف معاون": "remnazem", "ویژه": "setvip", "حذف ویژه": "demvip",
    "مدیریت": "manage", "حذف مدیریت": "unmanage", "حذف لقب": "delrank", "حذف عنوان متن": "remcustomtitle",
    "لیست سکوت": "mute list", "لیست مسدود": "ban list", "لیست مالکان": "ownerlist", "لیست مدیران": "modlist",
    "لیست معاون ها": "nazemlist", "لیست ویژه": "viplist", "لیست مدیران افتخاری": "modlisttest",
    "پاکسازی لیست سکوت": "clean mutelist", "پاکسازی لیست مسدود": "clean banlist",
    "پاکسازی اعضای ویژه": "clean viplist",
    # tags
    "تگ همه": "tagall", "تگ کاربران": "tagusers", "تگ مدیران": "tagadmins", "تگ ویژه": "tagvip",
    "تگ فعال": "tagactive", "تگ غیرفعال": "tagidle", "توقف تگ": "stoptag",
    # fun and games
    "سرگرمی": "fun", "تقویم": "calendar", "شعبده": "magic", "به عکس": "toimage", "به استیکر": "tosticker",
    "بازی ها": "games", "مافیا": "mafia", "مافیای کامل": "fullmafia", "وردل": "wordle", "وردل فارسی": "wordlefa",
    "اسم فامیل": "familyname", "اسم فامیل کامل": "familyfull", "جرئت حقیقت": "truthdare",
    "تنظیمات جرئت حقیقت": "tdsettings", "پایان بازی": "endgame", "امتیاز امروز": "todayscore",
    "ساعت": "time", "تاریخ": "date", "وضعیت ربات": "botstatus",
}
# Persian -> English, for commands followed by a value
PREFIX = {"شارژ": "charge", "فعالسازی": "activate", "فیلتر": "filter", "حذف فیلتر": "unfilter", "فلود": "flood",
          "طول": "maxlength", "اد اجباری": "forceadd", "خوشامد": "welcome", "خداحافظی": "goodbye",
          "عضویت": "forcejoin", "قفل خودکار": "autolock", "تنظیم لقب": "setrank", "تنظیم عنوان متن": "setcustomtitle",
          "آب و هوا": "weather"}
# members.py already reads these in English
NATIVE = {"mute", "unmute", "ban", "unban", "warn", "unwarn", "kick", "setowner", "remowner", "promote", "demote",
          "setnazem", "remnazem", "setvip", "demvip", "manage", "delrank", "remcustomtitle", "mute list",
          "ban list", "ownerlist", "modlist", "nazemlist", "viplist", "modlisttest", "clean mutelist",
          "clean banlist", "clean viplist"}
TAG_WORDS = {"all": "تگ همه", "users": "تگ کاربران", "admins": "تگ مدیران", "vip": "تگ ویژه",
             "active": "تگ فعال", "idle": "تگ غیرفعال"}
BACK = {en: fa for fa, en in EXACT.items() if en not in NATIVE}
PRE = sorted(((en, fa) for fa, en in PREFIX.items()), key=lambda x: -len(x[0]))


def translate(text):
    """The Persian form of an English command, or None."""
    raw = text.strip().lstrip("/")
    low = " ".join(raw.lower().split())
    if low in BACK:
        return BACK[low]
    words = low.split()
    if not words:
        return None
    verb, rest = words[0], " ".join(words[1:])
    if verb in ("lock", "unlock") and rest in NOUNS:
        noun = NOUNS[rest]
        return f"{'قفل' if verb == 'lock' else 'باز کردن'} {noun}"
    if verb == "clean" and rest:
        if rest.isdigit():
            return f"پاکسازی {rest}"
        noun = (NOUNS | CLEAN_ONLY).get(rest)
        return f"پاکسازی {noun}" if noun else None
    if match := re.fullmatch(r"(whisper|games) (on|off)", low):
        return f"{'نجوا گروه' if match[1] == 'whisper' else 'بازی'} {'فعال' if match[2] == 'on' else 'غیرفعال'}"
    if verb == "tag" and rest in TAG_WORDS:
        return TAG_WORDS[rest]
    if verb in ("tabchi", "untabchi", "gtabchi", "ungtabchi", "unmanage", "tabchilist"):
        fa = next(k for k, v in EXACT.items() if v == verb)
        return f"{fa} {rest}".strip() if not rest or rest.isdigit() else None
    for en, fa in PRE:
        # only values that look like one, so ordinary English chat is left alone
        if low.startswith(en + " ") and en not in ("setrank", "setcustomtitle"):
            value = raw.split(None, 1)[1]
            numeric = en in ("charge", "flood", "maxlength", "forceadd")
            if numeric and not re.fullmatch(r"\d{1,4}", value):
                return None
            return f"{fa} {value}"
    return None


def english(persian):
    """The English spelling shown in the help screens."""
    if persian in EXACT:
        return EXACT[persian]
    for fa, en in sorted(PREFIX.items(), key=lambda x: -len(x[0])):
        if persian == fa or persian.startswith(fa + " "):
            return en + persian[len(fa):].replace("متن", "text")
    verb, _, rest = persian.partition(" ")
    nouns = {v: k for k, v in (NOUNS | CLEAN_ONLY).items()}
    if persian.startswith("باز کردن ") and persian[9:] in nouns:
        return f"unlock {nouns[persian[9:]]}"
    if verb == "قفل" and rest in nouns:
        return f"lock {nouns[rest]}"
    if verb == "پاکسازی" and (rest in nouns or rest.isdigit()):
        return f"clean {nouns.get(rest, rest)}"
    return None


async def middleware(handler, m, data):
    if m.text and m.chat.type in ("group", "supergroup") and (persian := translate(m.text)):
        m = m.model_copy(update={"text": persian, "entities": None}).as_(data["bot"])
    return await handler(m, data)
