"""D4RK Team - the fun section: sticker ↔ photo, the Jalali calendar and a card trick."""
import io
import random
from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from PIL import Image

from ui import BLUE, GREEN, btn, cmd, fa, kb, who


def frame(title, body):
    return f"━━━━━━━━━━━━\n<b>{title}</b>\n━━━━━━━━━━━━\n{body}"

MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
          "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
MAGIC = {}  # message id of a running trick -> its state


def deal(deck):
    """Three piles: every third card goes to each pile in turn."""
    return [deck[0::3], deck[1::3], deck[2::3]]


def gather(piles, chosen):
    """The chosen pile goes to the middle. That is the whole trick."""
    others = [p for i, p in enumerate(piles) if i != chosen]
    return others[0] + piles[chosen] + others[1]


def setup(core):
    router = Router()
    group = F.chat.type.in_({"group", "supergroup"})

    def menu_text():
        return frame("🎉 سرگرمی", "\n".join([
            "• به عکس : روی استیکر ریپلای کن و بنویس «به عکس» .",
            "• به استیکر : روی عکس ریپلای کن و بنویس «به استیکر» .",
            "• تقویم : بنویس «تقویم» تا ماه شمسی این ماه را ببینی .",
            "• شعبده : بنویس «شعبده» و ببین عددت را پیدا می‌کنم !"]))

    @router.message(group, cmd("به عکس"), lambda m: not (m.reply_to_message and m.reply_to_message.sticker))
    async def sticker_hint(m: Message):
        await m.reply(frame("🖼 به عکس", "• روی یک استیکر ریپلای کن و دوباره «به عکس» بنویس ."))

    @router.message(group, cmd("به استیکر"), lambda m: not (m.reply_to_message and m.reply_to_message.photo))
    async def photo_hint(m: Message):
        await m.reply(frame("🧩 به استیکر", "• روی یک عکس ریپلای کن و دوباره «به استیکر» بنویس ."))

    @router.message(group, cmd("سرگرمی"))
    async def menu(m: Message):
        await m.reply(menu_text(), reply_markup=kb([[btn("📅 تقویم", "fz:cal", GREEN), btn("🎩 شعبده", "fz:magic", BLUE)]]))

    @router.message(group, cmd("به عکس"), lambda m: m.reply_to_message and m.reply_to_message.sticker)
    async def sticker_to_photo(m: Message, bot):
        st = m.reply_to_message.sticker
        if st.is_animated or st.is_video:
            return await m.reply("فقط استیکرهای ساده ( تصویری ) به عکس تبدیل می‌شوند .")
        raw = (await bot.download(st)).getvalue()
        png = io.BytesIO()
        Image.open(io.BytesIO(raw)).convert("RGBA").save(png, "PNG")
        await m.reply_photo(BufferedInputFile(png.getvalue(), "sticker.png"))

    @router.message(group, cmd("به استیکر"), lambda m: m.reply_to_message and m.reply_to_message.photo)
    async def photo_to_sticker(m: Message, bot):
        raw = (await bot.download(m.reply_to_message.photo[-1])).getvalue()
        img = Image.open(io.BytesIO(raw)).convert("RGBA")
        img.thumbnail((512, 512))  # Telegram static stickers: 512px at most
        webp = io.BytesIO()
        img.save(webp, "WEBP")
        await m.reply_sticker(BufferedInputFile(webp.getvalue(), "sticker.webp"))

    # ---------- calendar ----------
    def calendar_text():
        now = datetime.now(core.TEHRAN)
        y, mo, d = core.jalali(now)
        first = now - timedelta(days=d - 1)
        cells = [None] * ((first.weekday() - 5) % 7)  # the week starts on Saturday
        day = first
        while core.jalali(day)[1] == mo:
            cells.append(core.jalali(day)[2])
            day += timedelta(days=1)
        rows = [cells[i:i + 7] for i in range(0, len(cells), 7)]
        lines = ["ش  ی  د  س  چ  پ  ج"]
        for row in rows:
            lines.append("  ".join("  " if c is None else ("◆ " if c == d else f"{fa(c)} ").rjust(2)
                                   for c in row).rstrip())
        return f"📅 <b>{MONTHS[mo - 1]} {fa(y)}</b>\n<pre>" + "\n".join(lines) + "</pre>"

    @router.message(group, cmd("تقویم"))
    async def calendar(m: Message):
        await m.reply(calendar_text())

    @router.callback_query(F.data == "fz:cal")
    async def calendar_btn(c: CallbackQuery):
        await c.answer()
        await c.message.answer(calendar_text())

    # ---------- card trick ----------
    def trick_text(state):
        piles = "\n".join(f"ستون {fa(i + 1)} : " + "  ".join(fa(n) for n in p) for i, p in enumerate(state["piles"]))
        return (f"🎩 یک عدد بین ۱ تا ۹ در ذهنت انتخاب کن .\n{piles}\n"
                f"ستونی که عددت در آن است را بزن ( مرحله {fa(state['round'])} از ۲ ) .")

    def trick_markup():
        return kb([[btn(f"ستون {fa(i + 1)}", f"fz:m:{i}", BLUE) for i in range(3)]])

    async def start_trick(m_or_c, user):
        deck = random.sample(range(1, 10), 9)
        state = {"uid": user.id, "name": user.full_name, "deck": deck, "piles": deal(deck), "round": 1}
        msg = await (m_or_c.reply if isinstance(m_or_c, Message) else m_or_c.message.answer)(
            trick_text(state), reply_markup=trick_markup())
        MAGIC[msg.message_id] = state

    @router.message(group, cmd("شعبده"))
    async def magic(m: Message):
        await start_trick(m, m.from_user)

    @router.callback_query(F.data == "fz:magic")
    async def magic_btn(c: CallbackQuery):
        await c.answer()
        await start_trick(c, c.from_user)

    @router.callback_query(F.data.startswith("fz:m:"))
    async def magic_pick(c: CallbackQuery):
        state = MAGIC.get(c.message.message_id)
        if not state:
            return await c.answer("این شعبده تمام شده است .", show_alert=True)
        if c.from_user.id != state["uid"]:
            return await c.answer("این شعبده مال کس دیگری است .", show_alert=True)
        k = int(c.data.rsplit(":", 1)[1])
        state["deck"] = gather(state["piles"], k)
        if state["round"] == 1:
            state["round"] = 2
            state["piles"] = deal(state["deck"])
            await c.answer()
            return await c.message.edit_text(trick_text(state), reply_markup=trick_markup())
        MAGIC.pop(c.message.message_id, None)
        await c.answer()
        card = state["deck"][4]  # after two gathers the chosen card is always in the middle
        await c.message.edit_text(f"✨ {who(state['uid'], state['name'])} ، عددی که در ذهنت بود "
                                  f"<b>{fa(card)}</b> است !", reply_markup=None)

    return router
