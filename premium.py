"""D4RK Team - premium (custom) emoji on every message and inline button.
The bot owner sends in private: «پریمیوم 🛡🔗✅» using premium emoji; «حذف پریمیوم» resets."""
import re

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup, Message

VS = "\ufe0f"
WORD = "word:"  # keys like «word:پاکسازی» give every button naming that section this icon


def setup(core):
    router = Router()
    emoji: dict[str, str] = {}  # emoji without VS16 -> custom emoji id

    def pattern():
        keys = sorted((k for k in emoji if not k.startswith(WORD)), key=len, reverse=True) or ["(?!)"]
        keys = [k if k == "(?!)" else re.escape(k) for k in keys]
        return re.compile("(" + "|".join(keys) + ")" + VS + "?")

    def decorate(text):
        rx = pattern()
        # leave html tags, existing custom emoji and code blocks untouched
        parts = re.split(r"(<(tg-emoji|code|pre)\b.*?</\2>|<[^>]+>)", text, flags=re.S)
        out = []
        for i in range(0, len(parts), 3):
            out.append(rx.sub(lambda m: f'<tg-emoji emoji-id="{emoji[m[1]]}">{m[0]}</tg-emoji>', parts[i]))
            if i + 1 < len(parts):
                out.append(parts[i + 1])
        return "".join(out)

    def strip_plain(text):
        """Removes the plain emoji that a premium icon replaces, so the button shows only one of them."""
        cleaned = re.sub(r"\s{2,}", " ", pattern().sub("", text)).strip()
        return cleaned or text

    def button(b):
        if b.icon_custom_emoji_id:
            return b
        # the most specific section name wins («پاکسازی کاربر» over «پاکسازی»)
        words = [(len(k), k) for k in emoji if k.startswith(WORD) and k[len(WORD):] in b.text]
        if words:
            key = max(words)[1]
            return b.model_copy(update={"text": strip_plain(b.text), "icon_custom_emoji_id": emoji[key]})
        match = pattern().search(b.text)
        if not match:
            return b
        rest = (b.text[:match.start()] + b.text[match.end():]).strip()
        if not rest:
            return b
        return b.model_copy(update={"text": rest, "icon_custom_emoji_id": emoji[match[1]]})

    def upgrade(method):
        if not type(method).__name__.startswith(("Send", "Edit", "Copy")):
            return method  # alerts (answerCallbackQuery) cannot show custom emoji
        update = {}
        body = getattr(method, "rich_message", None)
        if body and body.html:
            update["rich_message"] = body.model_copy(update={"html": decorate(body.html)})
        if getattr(method, "parse_mode", None) is not None:
            for field, entities in (("text", "entities"), ("caption", "caption_entities")):
                value = getattr(method, field, None)
                if isinstance(value, str) and not getattr(method, entities, None):
                    update[field] = decorate(value)
        markup = getattr(method, "reply_markup", None)
        if isinstance(markup, InlineKeyboardMarkup):
            update["reply_markup"] = InlineKeyboardMarkup(
                inline_keyboard=[[button(b) for b in row] for row in markup.inline_keyboard])
        return method.model_copy(update=update) if update else method

    async def send(make_request, bot, method):
        if not emoji:
            return await make_request(bot, method)
        new = upgrade(method)
        try:
            return await make_request(bot, new)
        except TelegramBadRequest as e:
            if new is method or "not modified" in str(e):
                raise
            core.log.warning("premium emoji rejected: %s", e)
            return await make_request(bot, method)

    async def store(found):
        for key, value in found.items():
            await core.db.run("INSERT INTO premium VALUES(?,?) ON CONFLICT(emoji) DO UPDATE SET id=excluded.id",
                              key, value)
        emoji.update(found)

    async def wipe():
        await core.db.run("DELETE FROM premium")
        emoji.clear()

    core.premium, core.premium_add, core.premium_clear = emoji, store, wipe

    owner = (F.chat.type == "private") & (F.from_user.id == core.OWNER_ID)

    @router.message(owner, F.text.startswith("پریمیوم"))
    async def add(m: Message):
        found = {e.extract_from(m.text).replace(VS, ""): e.custom_emoji_id
                 for e in m.entities or [] if e.type == "custom_emoji"}
        if not found:
            return await m.answer("بنویس «پریمیوم» و بعدش ایموجی‌های پریمیوم رو بفرست.")
        await store(found)
        await m.answer(f"✅ {len(found)} ایموجی پریمیوم ثبت شد.")

    @router.message(owner, lambda m: "addemoji/" in (m.text or ""))
    async def pack(m: Message, bot: Bot):
        """A whole premium emoji pack at once: every emoji in it becomes premium wherever its plain form shows."""
        found_name = re.search(r"addemoji/([A-Za-z0-9_]{3,64})", m.text or "")
        if not found_name:
            return await m.answer("لینک ست ایموجی درست نیست . مثل : t.me/addemoji/NAME")
        try:
            sticker_set = await bot.get_sticker_set(found_name[1])
        except TelegramAPIError:
            return await m.answer("این ست پیدا نشد . لینک ست ایموجی را دوباره بفرست .")
        if getattr(sticker_set, "sticker_type", "") != "custom_emoji":
            return await m.answer("این یک ست ایموجی پریمیوم نیست .")
        found = {st.emoji.replace(VS, ""): st.custom_emoji_id for st in sticker_set.stickers
                 if st.custom_emoji_id and st.emoji}
        if not found:
            return await m.answer("ایموجی قابل ثبتی در این ست نبود .")
        await store(found)
        await m.answer(f"✅ {len(found)} ایموجی از ست «{sticker_set.title}» ثبت شد .\n"
                       "هر جا همان ایموجی ساده باشد ( در متن و دکمه‌ها ) پریمیوم می‌شود .")

    @router.message(owner, F.text == "حذف پریمیوم")
    async def clear(m: Message):
        await wipe()
        await m.answer("✅ حذف شد.")

    async def init(bot):
        await core.db.run("CREATE TABLE IF NOT EXISTS premium(emoji TEXT PRIMARY KEY, id TEXT)")
        emoji.update(await core.db.run("SELECT emoji, id FROM premium"))
        bot.session.middleware(send)

    return router, init
