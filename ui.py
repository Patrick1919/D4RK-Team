"""D4RK Team - the one look shared by every screen.
Buttons in a row are listed LEFT to RIGHT (Telegram does not mirror keyboards)."""
import html

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

RED, GREEN, BLUE = "danger", "success", "primary"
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
    return f"• بخش مورد نظر را انتخاب کنید :\n━━•── {name} ──•━━" + (f"\n\n{note}" if note else "")


def back(data):
    return [btn("بازگشت ⊵", data)]


def switch(label, on, data):
    return [btn(f"• {label} : {onoff(on)}", data, GREEN if on else RED)]


def pager(page, total, prefix):
    """No "previous" on the first page, no "next" on the last one, no wrap-around."""
    row = []
    if page < total - 1:
        row.append(btn("► بخش بعدی", f"{prefix}:{page + 1}"))
    if page > 0:
        row.append(btn("بخش قبلی ◄", f"{prefix}:{page - 1}"))
    return row


def who(uid, name=None):
    return f'<a href="tg://user?id={uid}">{html.escape(name or str(uid))}</a>'
