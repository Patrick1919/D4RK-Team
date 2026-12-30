"""D4RK Team - lock pages laid out button by button like the reference video"""
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, InlineKeyboardButton as B, InlineKeyboardMarkup as K

# "-" = shown in the video but not implemented yet
L = lambda s: [tuple(x.split(":")) for x in s.split()]
MAIN = [L("link:لینک username:یوزرنیم hashtag:هشتگ bot:ربات mention:منشن phone:شماره"),
        L("text:متن font:فونت foreign:زبان‌ها persian:فارسی english:انگلیسی reply:ریپلای"),
        L("edittext:ویرایش_متن editmedia:ویرایش_رسانه caption:کپشن location:لوکیشن contact:مخاطب -:فورجی"),
        L("game:بازی -:فیک inline:اینلاین swear:فحش -:پیوی poll:نظرسنجی"),
        L("-:مخفی -:هویت_مخفی -:عنوان_گروه story:استوری spoiler:اسپویلر premium:پرمیوم"),
        L("attack:اتک service:سرویس_تلگرام pinservice:سرویس_سنجاق pin:سنجاق channelpin:سنجاق_پیام_کانال"),
        L("forward:فوروارد_همه fwdchannel:فوروارد_کانال fwdhidden:فوروارد_مخفی fwduser:فوروارد_کاربر command:کامند buttons:تعاملی"),
        L("livephoto:لایو_فوتو rich:پیام_غنی -:ری‌اکشن botmsg:پیام_ربات -:متادیتا")]
MEDIA = [L("allmedia:رسانه_(همه) photo:عکس gif:گیف video:فیلم music:موزیک voice:صدا file:فایل"),
         L("sticker:استیکر animsticker:استیکر_متحرک videonote:فیلم_سلفی premium:پرمیوم story:استوری paid:رسانه_پولی dice:تاس")]
MODE_PAGES = MAIN[:2] + [MAIN[2], MAIN[3], MAIN[4], MAIN[6]] + [MEDIA[0][1:], MEDIA[1], MAIN[7]]
NUM = ["اول", "دوم", "سوم", "چهارم", "پنجم", "ششم", "هفتم", "هشتم", "نهم"]


def setup(core):
    router = Router()
    core.ALL.update({
        "bot": ("ربات", lambda m: any(u.is_bot for u in m.new_chat_members or [])),
        "botmsg": ("پیام ربات", lambda m: m.from_user and m.from_user.is_bot and not m.sender_chat),
        "service": ("سرویس تلگرام", lambda m: m.new_chat_members or m.left_chat_member or m.new_chat_title),
        "pinservice": ("سرویس سنجاق", lambda m: m.pinned_message),
        "pin": ("سنجاق", lambda m: m.pinned_message),
        "channelpin": ("سنجاق کانال", lambda m: m.pinned_message
                       and getattr(m.pinned_message, "is_automatic_forward", False)),
        "allmedia": ("رسانه", lambda m: m.photo or m.video or m.animation or m.sticker or m.voice
                     or m.audio or m.document or m.video_note),
    })
    PAGES = {"main": MAIN, "media": MEDIA, "mode": MODE_PAGES}

    def lock_page(locks, group, page):
        pages, rows = PAGES[group], []
        for key, label in pages[page]:
            label, on = label.replace("_", " "), key in locks
            if group == "mode":
                text = f"◂ حالت {label} : {core.MODES[locks[key]] if on else 'غیرفعال'}"
                data = f"r:m:{group}:{page}:{key}"
            else:
                text = f"• قفل {label} : {'فعال ✓' if on else 'غیرفعال ✗'}"
                data = f"r:t:{group}:{page}:{key}"
            rows.append([B(text=text, callback_data=data, style="success" if on else "danger")])
        prev, nxt = f"r:p:{group}:{(page - 1) % len(pages)}", f"r:p:{group}:{(page + 1) % len(pages)}"
        nav = [B(text="► بعدی" if group == "mode" else "► بخش بعدی", callback_data=nxt, style="danger")]
        if group == "mode":
            nav.append(B(text=f"{len(pages)} / {page + 1}", callback_data="noop", style="success"))
        nav.append(B(text="قبلی ◄" if group == "mode" else "بخش قبلی ◄", callback_data=prev, style="danger"))
        rows.append(nav)
        rows.append([B(text="◀ بازگشت به تنظیمات", callback_data="q:set", style="danger")])
        return K(inline_keyboard=rows)

    def caption(group, page):
        return (f"• جهت تنظیم بخش دکمه مورد نظر را انتخاب کنید :\n━━━ بخش {NUM[page]} ━━━\n"
                + ("✵ در این بخش می توانید با توجه به آپشن های نمایش داده <b>حذف،اخطار،مسدود،سکوت</b> کنید ."
                   if group == "mode" else
                   "✵ در این بخش می توانید با توجه به آپشن های نمایش داده <b>فعال</b> یا <b>غیرفعال</b> کنید ."))

    core.lock_page = lock_page

    @router.callback_query(F.data.startswith("r:") | F.data.startswith("p:"))
    async def click(c: CallbackQuery, bot: Bot):
        chat_id = c.message.chat.id
        if not await core.is_admin(bot, chat_id, c.from_user.id) or await core.get_locks(chat_id) is None:
            return await c.answer("فقط مدیرها", show_alert=True)
        parts = c.data.split(":")
        if parts[0] == "p":  # entry buttons from the settings menu
            parts = ["r", "p", parts[1], parts[2]]
        _, act, group, page, *key = parts
        page, locks = int(page), dict(await core.get_locks(chat_id))
        if key:
            key = key[0]
            if key not in core.ALL:
                return await c.answer("این گزینه هنوز ساخته نشده", show_alert=True)
            if act == "t":
                if locks.pop(key, None) is None:
                    locks[key] = "delete"
            else:
                order = list(core.MODES)
                if key not in locks:
                    locks[key] = order[0]
                elif locks[key] == order[-1]:
                    del locks[key]
                else:
                    locks[key] = order[order.index(locks[key]) + 1]
            await core.save_locks(chat_id, locks)
        try:
            await c.message.edit_text(caption(group, page), reply_markup=lock_page(locks, group, page))
        except TelegramAPIError:
            pass
        await c.answer()

    return router
