"""D4RK Team - the group link section: share, photo, text, timed, one-time, approval, QR, private"""
import html, io, time
from urllib.parse import quote

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile, CallbackQuery, ChatJoinRequest

from ui import GREEN, RED, back, btn, fa, kb, onoff, who

TIMES = {0: "بدون محدودیت", 3600: "۱ ساعت", 21600: "۶ ساعت", 86400: "۱ روز", 604800: "۱ هفته"}
USERS = [1, 5, 10, 50, 100, 0]
APPROVERS = {"all": "مالک ، معاون و ادمین", "owners": "فقط مالک"}


def setup(core):
    router = Router()

    async def link_screen(bot, chat_id):
        link = await core.main_link(bot, chat_id)
        return ("◂ جهت حفاظت از لینک گروه ، به صورت مستقیم نمایش داده نمی شود !\n\n◂ لطفا دکمه موردنظر خود را لمس کنید .",
                kb([[btn("اشتراک گذاری 🔗", url=f"https://t.me/share/url?url={quote(link)}")],
                    [btn("عکسدار", "l:photo", GREEN)], [btn("لینک متنی 💵", "l:text")],
                    [btn("لینک موقت ⏱", "l:temp")], [btn("• لینک یک‌بارمصرف", "l:once")],
                    [btn("لینک تاییدی 👮", "l:approve", GREEN)], [btn("کیوار کد 🖼", "l:qr", GREEN)],
                    [btn("ارسال پیوی PV", "l:pv")], back("z:s:manage")]))

    core.link_screen = link_screen

    async def temp_screen(chat_id):
        c = await core.mget(chat_id)
        seconds, users = c.get("lk_time", 0), c.get("lk_users", 1)
        return ("━━ لینک موقت ━━\n\n• ابتدا ، زمان لینک موقت و تعداد کاربر را تعیین کنید .\n"
                "• سپس یکی از دکمه های ارسال را لمس کنید .", kb([
                    [btn(f"• زمان لینک موقت : {TIMES.get(seconds, TIMES[0])}", "l:time", GREEN)],
                    [btn(f"• تعداد لینک موقت : {f'{fa(users)} کاربر' if users else 'نامحدود'}", "l:users", GREEN)],
                    [btn("• ارسال در گروه", "l:send:group")], [btn("• ارسال در پیوی", "l:send:pv")], back("z:s:link")]))

    async def approve_screen(chat_id):
        c = await core.mget(chat_id)
        auto, panel = c.get("jr_auto", False), c.get("jr_panel", True)
        return ("━━ لینک تاییدی ━━\n\n• تایید کننده : " + APPROVERS[c.get("jr_who", "all")] + "\n"
                "• هر درخواست عضویت ( دکمه‌ی تایید / رد ) داخل خود گروه ارسال می‌شود .", kb([
                    [btn(f"• وضعیت تایید : | {'خودکار' if auto else 'دستی'} |", "l:jr:jr_auto", GREEN if auto else RED)],
                    [btn(f"• پنل تایید / رد : | {onoff(panel)} |", "l:jr:jr_panel", GREEN if panel else RED)],
                    [btn(f"• تایید کننده : | {APPROVERS[c.get('jr_who', 'all')]} |", "l:jr:jr_who", GREEN)],
                    [btn("• ارسال به پیوی", "l:jrsend:pv")], [btn("• ارسال به گروه", "l:jrsend:group")],
                    back("z:s:link")]))

    async def deliver(c, bot, where, text):
        """Sends a link to the group or to the person who asked; answers the button."""
        if where == "group":
            await bot.send_message(c.message.chat.id, text)
            return await c.answer("• لینک در گروه ارسال شد .")
        try:
            await bot.send_message(c.from_user.id, text)
        except TelegramAPIError:
            return await c.answer("اول ربات رو تو پیوی استارت کن.", show_alert=True)
        await c.answer("• لینک به پیوی شما ارسال شد !", show_alert=True)

    async def show(c, screen):
        text, markup = screen
        try:
            await c.message.edit_text(text, reply_markup=markup)
        except TelegramAPIError:
            pass

    @router.callback_query(F.data.startswith("l:"))
    async def click(c: CallbackQuery, bot: Bot):
        chat_id, uid = c.message.chat.id, c.from_user.id
        if not await core.is_admin(bot, chat_id, uid) or await core.get_locks(chat_id) is None:
            return await c.answer("کاربر عزیز اشتباه میزنی :(", show_alert=True)
        if not (await core.allowed(bot, chat_id, uid, "link")
                and (not c.data.startswith("l:jr:") or await core.allowed(bot, chat_id, uid, "panel"))):
            return await c.answer("دسترسی دریافت لینک نداری.", show_alert=True)
        _, kind, *arg = c.data.split(":")
        name = html.escape(c.message.chat.title or "")
        try:
            if kind == "temp":
                await show(c, await temp_screen(chat_id))
            elif kind in ("time", "users"):
                key, order = ("lk_time", list(TIMES)) if kind == "time" else ("lk_users", USERS)
                current = (await core.mget(chat_id)).get(key, order[0])
                await core.mput(chat_id, key, order[(order.index(current) + 1) % len(order)])
                await show(c, await temp_screen(chat_id))
            elif kind == "send":
                cfg = await core.mget(chat_id)
                seconds, users = cfg.get("lk_time", 0), cfg.get("lk_users", 1)
                options = {}
                if seconds:
                    options["expire_date"] = int(time.time()) + seconds
                if users:
                    options["member_limit"] = users
                link = (await bot.create_chat_invite_link(chat_id, **options)).invite_link
                return await deliver(c, bot, arg[0], f"⏱ لینک موقت :\n{link}\n\n• زمان : {TIMES[seconds]}\n"
                                     f"• تعداد : {fa(users) if users else 'نامحدود'}")
            elif kind == "once":
                link = (await bot.create_chat_invite_link(chat_id, member_limit=1)).invite_link
                try:
                    await bot.send_message(uid, f"• لینک یک‌بارمصرف گروه {name} :\n{link}")
                except TelegramAPIError:
                    return await c.answer("اول ربات رو تو پیوی استارت کن.", show_alert=True)
                return await c.answer("• لینک یک‌بارمصرف ساخته شد و به پیوی شما ارسال شد !", show_alert=True)
            elif kind == "approve":
                await show(c, await approve_screen(chat_id))
            elif kind == "jr":
                key, cfg = arg[0], await core.mget(chat_id)
                value = ("owners" if cfg.get(key, "all") == "all" else "all") if key == "jr_who" \
                    else not cfg.get(key, key == "jr_panel")
                await core.mput(chat_id, key, value)
                await show(c, await approve_screen(chat_id))
            elif kind == "jrsend":
                link = (await bot.create_chat_invite_link(chat_id, creates_join_request=True)).invite_link
                return await deliver(c, bot, arg[0], f"👮 لینک تاییدی گروه {name} :\n{link}")
            elif kind == "text":
                link = await core.main_link(bot, chat_id)
                await show(c, (f"━┅ نمایش لینک ┅━\n\n◂ نام گروه : {name}\n"
                               f'≑ <a href="{link}">جهت عضویت در گروه کلیک کنید</a> .\n'
                               f'≑ <a href="https://t.me/share/url?url={quote(link)}">جهت اشتراک لینک کلیک کنید</a> .',
                               kb([back("z:s:link")])))
            elif kind == "pv":
                link = await core.main_link(bot, chat_id)
                return await deliver(c, bot, "pv", f"🔗 لینک گروه {name} :\n{link}")
            elif kind == "photo":
                photo = (await bot.get_chat(chat_id)).photo
                if not photo:
                    return await c.answer("در گروه شما هیچ عکسی تنظیم نشده است!", show_alert=True)
                data = await bot.download(photo.big_file_id)
                link = await core.main_link(bot, chat_id)
                await bot.send_photo(chat_id, BufferedInputFile(data.read(), "group.jpg"),
                                     caption=f"• نام گروه : {name}\n\n• لینک گروه :\n{link}")
            elif kind == "qr":
                import qrcode
                link = await core.main_link(bot, chat_id)
                buf = io.BytesIO()
                qrcode.make(link).save(buf, "PNG")
                count = await bot.get_chat_member_count(chat_id)
                await bot.send_photo(chat_id, BufferedInputFile(buf.getvalue(), "qr.png"),
                                     caption=f"• نام گروه : {name}\n\n• تعداد ممبر: {fa(count)}\n\n━━ ✦ ━━\n"
                                             f"• لینک گروه :\n{link}\n\n━━ D4RK ━━")
                await show(c, ("• لینک QR Code با موفقیت ارسال شد .", kb([back("z:s:link")])))
            await c.answer()
        except TelegramAPIError as e:
            core.log.warning("link %s: %s", kind, e)
            await c.answer("انجام نشد. ربات دسترسی «دعوت با لینک» لازم داره.", show_alert=True)

    @router.chat_join_request()
    async def join_request(r: ChatJoinRequest, bot: Bot):
        if await core.get_locks(r.chat.id) is None:
            return
        cfg = await core.mget(r.chat.id)
        if cfg.get("jr_auto"):
            return await r.approve()
        if cfg.get("jr_panel", True):
            await bot.send_message(r.chat.id, f"👮 درخواست عضویت : {who(r.from_user.id, r.from_user.full_name)}",
                                   reply_markup=kb([[btn("✓ تایید", f"j:ok:{r.from_user.id}", GREEN),
                                                     btn("✗ رد", f"j:no:{r.from_user.id}")]]))

    @router.callback_query(F.data.startswith("j:"))
    async def decide(c: CallbackQuery, bot: Bot):
        chat_id = c.message.chat.id
        allowed = await core.is_admin(bot, chat_id, c.from_user.id)
        if allowed and (await core.mget(chat_id)).get("jr_who") == "owners":
            allowed = await core.is_owner(bot, chat_id, c.from_user.id)
        if not allowed:
            return await c.answer("کاربر عزیز اشتباه میزنی :(", show_alert=True)
        _, verdict, user_id = c.data.split(":")
        try:
            if verdict == "ok":
                await bot.approve_chat_join_request(chat_id, int(user_id))
            else:
                await bot.decline_chat_join_request(chat_id, int(user_id))
            await c.message.edit_text(f"{'✓ تایید شد' if verdict == 'ok' else '✗ رد شد'} توسط "
                                      f"{who(c.from_user.id, c.from_user.first_name)}")
        except TelegramAPIError:
            return await c.answer("این درخواست دیگر معتبر نیست.", show_alert=True)
        await c.answer()

    return router
