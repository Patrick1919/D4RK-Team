"""D4RK Team - rich messages (tables and collapsible blocks), with a plain-text fallback."""
import html, re

from aiogram.exceptions import TelegramAPIError
from aiogram.methods import EditMessageText, SendRichMessage
from aiogram.types import InputRichMessage, ReplyParameters


def p(*lines):
    return "".join(f"<p>{line}</p>" for line in lines if line)


def table(head, rows):
    body = "".join("<tr>" + "".join(f'<td align="center">{c}</td>' for c in row) + "</tr>" for row in rows)
    top = "<tr>" + "".join(f'<th align="center">{c}</th>' for c in head) + "</tr>"
    return f"<table bordered striped>{top}{body}</table>"


def details(summary, body, open=False):
    return f"<details{' open' if open else ''}><summary>{summary}</summary>{body}</details>"


def plain(markup):
    """What a client or server without rich messages gets instead."""
    text = re.sub(r"</(td|th)>", " | ", markup)
    text = re.sub(r"</(p|tr|summary|details|table|h\d|footer)>|<br\s*/?>", "\n", text)
    text = re.sub(r"<(?!/?(b|i|u|s|code|a|tg-emoji)[ >/])[^>]*>", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()[:4000]


async def send(bot, chat_id, body, markup=None, reply_to=None):
    reply = ReplyParameters(message_id=reply_to, allow_sending_without_reply=True) if reply_to else None
    try:
        return await bot(SendRichMessage(chat_id=chat_id, rich_message=InputRichMessage(html=body, is_rtl=True),
                                         reply_markup=markup, reply_parameters=reply))
    except TelegramAPIError:
        return await bot.send_message(chat_id, plain(body), reply_markup=markup, reply_parameters=reply)


async def edit(c, body, markup=None):
    where = {"chat_id": c.message.chat.id, "message_id": c.message.message_id}
    try:
        await c.bot(EditMessageText(rich_message=InputRichMessage(html=body, is_rtl=True),
                                    reply_markup=markup, **where))
    except TelegramAPIError as e:
        if "not modified" in str(e).lower():
            return
        try:
            await c.bot(EditMessageText(text=plain(body), reply_markup=markup, **where))
        except TelegramAPIError:
            pass


def esc(value):
    return html.escape(str(value))
