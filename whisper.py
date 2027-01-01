"""D4RK Team - whispers. The sender writes the text in private with the bot; the group only gets a card
that the target can open. The sender can resend, delete or see who peeked; the target can reply."""
import asyncio, html, re, secrets, time
from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, Message

from ui import BLUE, GREEN, RED, btn, fa, kb, who

LIMIT, TTL = 190, 600
COLS = "id, chat_id, sender, sender_name, target, target_name, body, msg_id, ts, reply_of"
PENDING = {}  # private chat user id -> what they are about to write


def setup(core):
    router, db = Router(), core.db
    group = F.chat.type.in_({"group", "supergroup"})
    private = F.chat.type == "private"

    async def init():
        await db.run("CREATE TABLE IF NOT EXISTS wh(id TEXT PRIMARY KEY, chat_id INTEGER, sender INTEGER, "
                     "sender_name TEXT, target INTEGER, target_name TEXT, body TEXT, msg_id INTEGER, ts INTEGER, "
                     "reply_of TEXT)")
        await db.run("CREATE TABLE IF NOT EXISTS wh_peek(id TEXT, uid INTEGER, name TEXT, ts INTEGER, "
                     "PRIMARY KEY(id, uid))")
        await db.run("CREATE TABLE IF NOT EXISTS wh_seen(id TEXT PRIMARY KEY, uid INTEGER, name TEXT, ts INTEGER)")

    async def enabled(chat_id):
        return (await core.mget(chat_id)).get("whisper", True)

    async def load(wid):
        rows = await db.run(f"SELECT {COLS} FROM wh WHERE id=?", wid)
        return dict(zip(COLS.split(", "), rows[0])) if rows else None

    async def seen(wid):
        rows = await db.run("SELECT name, ts FROM wh_seen WHERE id=?", wid)
        return rows[0] if rows else None

    async def peeks(wid):
        return await db.run("SELECT name, ts FROM wh_peek WHERE id=? ORDER BY ts", wid)

    async def name_in(bot, chat_id, uid):
        try:
            return (await bot.get_chat_member(chat_id, uid)).user.full_name
        except TelegramAPIError:
            return str(uid)

    def card_text(w, seen_row):
        if seen_row:
            status = f"✓ دیده شد توسط {who(w['target'], w['target_name'])} ( {datetime.fromtimestamp(seen_row[1], core.TEHRAN):%H:%M} )"
        else:
            status = "👁 هنوز دیده نشده"
        return ("🤫 <b>نجوا</b>\n"
                f"• از : {who(w['sender'], w['sender_name'])}\n"
                f"• برای : {who(w['target'], w['target_name'])}\n"
                f"• وضعیت : {status}\n\n"
                "• گیرنده فقط یک بار می‌تواند متن را ببیند .")

    def card_markup(w, username, seen_row):
        wid = w["id"]
        view = (btn("✓ دیده شد", f"nj:x:{wid}", GREEN) if seen_row
                else btn("• مشاهده نجوا 👁 ( یک بار )", f"nj:v:{wid}", BLUE))
        return kb([
            [view],
            [btn("↩️ پاسخ به نجوا", style=GREEN, url=f"https://t.me/{username}?start=wr_{wid}")],
            [btn("🔁 ارسال مجدد", f"nj:s:{wid}"), btn("🗑 حذف", f"nj:d:{wid}", RED),
             btn("🕵 فضول‌ها", f"nj:p:{wid}")]])

    async def post(bot, w):
        username = (await bot.me()).username
        seen_row = await seen(w["id"])
        return await bot.send_message(w["chat_id"], card_text(w, seen_row),
                                      reply_markup=card_markup(w, username, seen_row))

    async def refresh(bot, w):
        username = (await bot.me()).username
        seen_row = await seen(w["id"])
        try:
            await bot.edit_message_text(card_text(w, seen_row), chat_id=w["chat_id"], message_id=w["msg_id"],
                                        reply_markup=card_markup(w, username, seen_row))
        except TelegramAPIError:
            pass

    def tidy_later(msg, seconds=20):
        async def run():
            await asyncio.sleep(seconds)
            try:
                await msg.delete()
            except TelegramAPIError:
                pass
        asyncio.create_task(run())

    # ---------- group: «نجوا» on a reply or with @username ----------
    @router.message(group, F.text.regexp(r"^نجوا(?: (@\w{4,}))?$").as_("match"))
    async def start(m: Message, bot: Bot, match: re.Match):
        if await core.get_locks(m.chat.id) is None or not m.from_user or not await enabled(m.chat.id):
            return
        reply = m.reply_to_message
        if reply and reply.from_user and not reply.from_user.is_bot:
            target, name = reply.from_user.id, reply.from_user.full_name
        elif match[1]:
            try:
                chat = await bot.get_chat(match[1])
                target, name = chat.id, chat.full_name
            except TelegramAPIError:
                return await m.reply("این یوزرنیم پیدا نشد . روی پیام کاربر ریپلای کن .")
        else:
            return await m.reply("روی پیام کاربر ریپلای کن یا بنویس «نجوا @یوزرنیم» .")
        if target == m.from_user.id:
            return await m.reply("برای خودت نمی‌توانی نجوا بفرستی .")
        me = (await bot.me()).username
        await m.reply(f"✉️ نجوا برای {who(target, name)}\nبرای نوشتن روی دکمه بزن ( در پیوی ربات ) .",
                      reply_markup=kb([[btn("• نوشتن نجوا ✉️", style=GREEN,
                                            url=f"https://t.me/{me}?start=wh_{m.chat.id}_{target}")]]))

    # ---------- private: the text is written here ----------
    @router.message(private, F.text.regexp(r"^/start wh_(-?\d+)_(\d+)$").as_("match"))
    async def begin(m: Message, bot: Bot, match: re.Match):
        chat_id, target = int(match[1]), int(match[2])
        if not m.from_user or target == m.from_user.id:
            return await m.answer("برای خودت نمی‌توانی نجوا بفرستی .")
        if await core.get_locks(chat_id) is None or not await enabled(chat_id):
            return await m.answer("نجوا در این گروه فعال نیست .")
        PENDING[m.from_user.id] = {"chat": chat_id, "target": target, "reply_of": None,
                                   "name": await name_in(bot, chat_id, target), "until": time.time() + TTL}
        await m.answer(f"✍️ متن نجوا برای <b>{html.escape(PENDING[m.from_user.id]['name'])}</b> را بفرست .\n"
                       f"• حداکثر {fa(LIMIT)} کاراکتر\n• لغو : /cancel")

    @router.message(private, F.text.regexp(r"^/start wr_([\w-]{6,12})$").as_("match"))
    async def begin_reply(m: Message, match: re.Match):
        w = await load(match[1])
        if not w or not w["msg_id"]:
            return await m.answer("این نجوا پیدا نشد یا حذف شده .")
        if m.from_user.id != w["target"]:
            return await m.answer("فقط گیرنده‌ی این نجوا می‌تواند پاسخ دهد .")
        PENDING[m.from_user.id] = {"chat": w["chat_id"], "target": w["sender"], "reply_of": w["id"],
                                   "name": w["sender_name"], "until": time.time() + TTL}
        await m.answer(f"✍️ پاسخ نجوا به <b>{html.escape(w['sender_name'])}</b> را بفرست .\n• لغو : /cancel")

    @router.message(private, F.text, lambda m: m.from_user is not None and m.from_user.id in PENDING)
    async def write(m: Message, bot: Bot):
        uid = m.from_user.id
        state = PENDING.pop(uid)
        if m.text.strip() == "/cancel":
            return await m.answer("لغو شد .")
        if time.time() > state["until"]:
            return await m.answer("مهلت تمام شد . دوباره از گروه شروع کن .")
        body = m.text.strip()
        if len(body) > LIMIT:
            PENDING[uid] = state
            return await m.answer(f"متن خیلی طولانی است ( {fa(len(body))} کاراکتر ) . حداکثر {fa(LIMIT)} کاراکتر .")
        if await core.get_locks(state["chat"]) is None or not await enabled(state["chat"]):
            return await m.answer("نجوا در این گروه فعال نیست .")
        w = {"id": secrets.token_urlsafe(6), "chat_id": state["chat"], "sender": uid,
             "sender_name": m.from_user.full_name, "target": state["target"], "target_name": state["name"],
             "body": body, "reply_of": state["reply_of"]}
        try:
            sent = await post(bot, w)
        except TelegramAPIError as e:
            core.log.warning("whisper post failed: %s", e)
            return await m.answer("نجوا ارسال نشد . ربات باید در گروه فرستادن پیام داشته باشد .")
        await db.run("INSERT INTO wh VALUES(?,?,?,?,?,?,?,?,?,?)", w["id"], w["chat_id"], uid, w["sender_name"],
                     w["target"], w["target_name"], body, sent.message_id, int(time.time()), w["reply_of"])
        await m.answer("✓ نجوا ارسال شد .")

    # ---------- the card buttons ----------
    @router.callback_query(F.data.startswith("nj:"))
    async def click(c: CallbackQuery, bot: Bot):
        _, act, wid = c.data.split(":", 2)
        w, uid = await load(wid), c.from_user.id
        if not w or not w["msg_id"]:
            return await c.answer("این نجوا حذف شده .", show_alert=True)
        if act == "x":  # the « seen » button does nothing but say so
            return await c.answer("این نجوا قبلاً توسط گیرنده دیده شده .", show_alert=True)
        if act == "v":
            if uid == w["sender"]:
                return await c.answer(w["body"], show_alert=True)
            if uid == w["target"]:
                if await seen(wid):
                    return await c.answer("این نجوا یک بار دیده شده و دیگر قابل مشاهده نیست .", show_alert=True)
                await db.run("INSERT INTO wh_seen VALUES(?,?,?,?)", wid, uid, c.from_user.full_name,
                             int(time.time()))
                await refresh(bot, w)
                return await c.answer(w["body"], show_alert=True)
            await db.run("INSERT OR REPLACE INTO wh_peek VALUES(?,?,?,?)", wid, uid, c.from_user.full_name,
                         int(time.time()))
            return await c.answer("این نجوا برای تو نیست 🙂", show_alert=True)
        if uid != w["sender"]:
            return await c.answer("فقط فرستنده‌ی نجوا این کار را می‌کند .", show_alert=True)
        if act == "s":
            try:
                await bot.delete_message(w["chat_id"], w["msg_id"])
            except TelegramAPIError:
                pass
            sent = await post(bot, w)
            await db.run("UPDATE wh SET msg_id=? WHERE id=?", sent.message_id, wid)
            return await c.answer("دوباره ارسال شد .")
        if act == "d":
            try:
                await bot.delete_message(w["chat_id"], w["msg_id"])
            except TelegramAPIError:
                pass
            await db.run("UPDATE wh SET body='', msg_id=0 WHERE id=?", wid)
            notice = await bot.send_message(
                w["chat_id"], f"🗑 نجوای {who(w['sender'], w['sender_name'])} برای "
                              f"{who(w['target'], w['target_name'])} حذف شد .\n• دلیل : حذف توسط فرستنده")
            tidy_later(notice)
            return await c.answer("حذف شد .")
        if act == "p":
            rows = await peeks(wid)
            if not rows:
                return await c.answer("هنوز کسی فضولی نکرده 🙂", show_alert=True)
            lines = [f"• {html.escape(name)} — {datetime.fromtimestamp(ts, core.TEHRAN):%H:%M}"
                     for name, ts in rows[:60]]
            try:
                await bot.send_message(uid, f"🕵 فضول‌های نجوا ( {fa(len(rows))} نفر ) :\n" + "\n".join(lines))
            except TelegramAPIError:
                return await c.answer("اول ربات را در پیوی استارت کن .", show_alert=True)
            return await c.answer("لیست در پیوی‌ات ارسال شد .")

    async def stats(chat_id):
        """For the statistics menu: whispers sent today and peeks so far."""
        start = datetime.now(core.TEHRAN).replace(hour=0, minute=0, second=0).timestamp()
        sent = (await db.run("SELECT COUNT(*) FROM wh WHERE chat_id=? AND ts>=?", chat_id, int(start)))[0][0]
        peeks_n = (await db.run("SELECT COUNT(*) FROM wh_peek p JOIN wh w ON w.id=p.id WHERE w.chat_id=?",
                                chat_id))[0][0]
        return sent, peeks_n

    core.whisper_stats = stats
    return router, init
