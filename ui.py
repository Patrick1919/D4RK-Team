"""D4RK Team - the one look shared by every screen.
Buttons in a row are listed LEFT to RIGHT (Telegram does not mirror keyboards)."""
import html
from datetime import datetime

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

RED, GREEN, BLUE = "danger", "success", "primary"
CLOCK_FONT_NAMES = ["فارسی", "بولد", "دوتایی", "کد"]  # the clock font of a group, see the timer section
FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def btn(text, data="z:x", style=RED, **kw):
    if kw:  # url / web_app buttons carry no callback
        return InlineKeyboardButton(text=text, style=style, **kw)
    return InlineKeyboardButton(text=text, callback_data=data, style=style)


def kb(rows):
    return InlineKeyboardMarkup(inline_keyboard=rows)


def onoff(on):
    return "فعال ✓" if on else "غیرفعال ✗"


def fa(value):
    return str(value).translate(FA)


def title(name, note=""):
    return f"• بخش مورد نظر را انتخاب کنید :\n━━━━━━━━━━━━\n<b>{name}</b>\n━━━━━━━━━━━━" + (f"\n\n{note}" if note else "")


def back(data):
    return [btn("بازگشت ⊵", data)]


def switch(label, on, data):
    return [btn(f"• {label} : {onoff(on)}", data, GREEN if on else RED)]


def pager(page, total, prefix):
    """No "previous" on the first page, no "next" on the last one, no wrap-around."""
    row = []
    if page < total - 1:
        row.append(btn("► بخش بعدی", f"{prefix}:{page + 1}"))
    if total > 1:
        row.append(btn(f"{page + 1}/{total}", "noop", GREEN))
    if page > 0:
        row.append(btn("بخش قبلی ◄", f"{prefix}:{page - 1}"))
    return row


# Persian spelling variants and invisible marks: "اب و هوا" and "آب‌وهوا" are the same command
_MARKS = dict.fromkeys(map(ord, "\u200c\u200d\u200e\u200f\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652"), None)
_LETTERS = str.maketrans({"آ": "ا", "أ": "ا", "إ": "ا", "ي": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه", "ؤ": "و", "ئ": "ی"})


def norm(text):
    return " ".join((text or "").translate(_MARKS).translate(_LETTERS).split())


def cmd(*names):
    """A filter for exact commands that ignores spelling variants and spaces: "اب و هوا" = "آب و هوا"."""
    wanted = {norm(n).replace(" ", "") for n in names}
    return lambda m: norm(getattr(m, "text", None)).replace(" ", "") in wanted


TITLES = {}  # user id -> global title (set by sudo, see roles.py)


def who(uid, name=None):
    label = html.escape(name or str(uid))
    if uid in TITLES:
        label = f"{html.escape(TITLES[uid])} {label}"
    return f'<a href="tg://user?id={uid}">{label}</a>'


def notice(icon, title, rows=()):
    """The one format for every bot reply that reports a change."""
    body = "\n".join(f"{label} : {value}" for label, value in rows)
    return f"{icon} <b>{title}</b>\n━━━━━━━━━━━━" + (f"\n{body}" if body else "")


def actor_rows(user, tehran, jalali):
    """Who made the change, and when (Tehran time, Jalali date)."""
    now = datetime.now(tehran)
    y, mo, d = jalali(now)
    by = who(user.id, user.full_name) if user else "ناشناس"
    return [("👤 توسط", by), ("🕒 ساعت", now.strftime("%H:%M")), ("📅 تاریخ", f"{y}/{mo:02}/{d:02}")]
