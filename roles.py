"""Global roles and titles.
sudo: full access in every group, can manage sellers and titles (only the bot owner adds sudo).
seller: can install and change settings for clients, nothing more.
title: a global title shown next to the person's name wherever the bot mentions them.
"""
import os

import asyncio

from aiogram import Bot, F, Router
from aiogram.types import Message
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.exceptions import TelegramAPIError

import ui
from ui import norm as norm_text

OWNER_ID = int(os.getenv("OWNER_ID", "0"))
ENV_SUDO = {int(i) for i in os.getenv("SUDO_IDS", "").split(",") if i.strip().isdigit()}
SUDO, SELLERS = set(ENV_SUDO), set()
ROLE_KEYS = {"سودو": "sudo", "فروشنده": "seller"}
GBANS = set()  # users banned from every group where the bot is installed


def is_sudo(uid):
    return bool(uid) and (uid == OWNER_ID or uid in SUDO)


def is_seller(uid):
    return bool(uid) and uid in SELLERS


def setup(core):
    router, db = Router(), core.db
    applied, promoted = set(), set()
    private = F.chat.type == "private"
    group = F.chat.type.in_({"group", "supergroup"})

    async def group_ids():
        return [r[0] for r in await db.run("SELECT chat_id FROM groups")]

    async def title_in(bot, chat_id, uid):
        """Telegram only lets the bot set a custom title for admins, so this covers admins."""
        title = ui.TITLES.get(uid)
        if not title:
            return
        try:
            member = await bot.get_chat_member(chat_id, uid)
            if member.status in ("administrator", "creator"):
                await bot.set_chat_administrator_custom_title(chat_id, uid, title[:16])
        except TelegramAPIError:
            pass

    async def ensure_sudo_admin(bot, chat_id, uid):
        """Make a sudo admin in a group the bot is installed in, and give them their title there."""
        key = (chat_id, uid)
        if key in promoted:
            return
        promoted.add(key)
        try:
            member = await bot.get_chat_member(chat_id, uid)
            if member.status not in ("administrator", "creator"):
                await bot.promote_chat_member(chat_id, uid, can_manage_chat=True, can_delete_messages=True,
                                              can_restrict_members=True, can_pin_messages=True,
                                              can_invite_users=True, can_manage_video_chats=True)
            title = ui.TITLES.get(uid) or ("مالک" if uid == OWNER_ID else "سودو")
            await bot.set_chat_administrator_custom_title(chat_id, uid, title[:16])
        except TelegramAPIError:
            promoted.discard(key)  # try again on the next message

    async def titles_everywhere(bot, uid):
        for chat_id in await group_ids():
            await title_in(bot, chat_id, uid)
            await asyncio.sleep(0.3)

    async def ban_everywhere(bot, uid):
        done = 0
        for chat_id in await group_ids():
            try:
                await bot.ban_chat_member(chat_id, uid)
                done += 1
            except TelegramAPIError:
                pass
            await asyncio.sleep(0.3)
        return done

    async def unban_everywhere(bot, uid):
        for chat_id in await group_ids():
            try:
                await bot.unban_chat_member(chat_id, uid, only_if_banned=True)
            except TelegramAPIError:
                pass
            await asyncio.sleep(0.3)

    async def init():
        await db.run("CREATE TABLE IF NOT EXISTS gbans(user_id INTEGER PRIMARY KEY)")
        GBANS.clear()
        GBANS.update(r[0] for r in await db.run("SELECT user_id FROM gbans"))
        await db.run("CREATE TABLE IF NOT EXISTS roles(user_id INTEGER, role TEXT, PRIMARY KEY(user_id, role))")
        await db.run("CREATE TABLE IF NOT EXISTS titles(user_id INTEGER PRIMARY KEY, title TEXT)")
        SUDO.clear()
        SUDO.update(ENV_SUDO)
        SELLERS.clear()
        for uid, role in await db.run("SELECT user_id, role FROM roles"):
            (SUDO if role == "sudo" else SELLERS).add(uid)
        ui.TITLES.clear()
        for uid, title in await db.run("SELECT user_id, title FROM titles"):
            ui.TITLES[uid] = title

    async def set_role(uid, role, on):
        if on:
            await db.run("INSERT OR IGNORE INTO roles VALUES(?,?)", uid, role)
        else:
            await db.run("DELETE FROM roles WHERE user_id=? AND role=?", uid, role)
        bucket = SUDO if role == "sudo" else SELLERS
        (bucket.add if on else bucket.discard)(uid)

    async def set_title(uid, title):
        if title:
            await db.run("INSERT INTO titles VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET title=excluded.title",
                         uid, title)
            ui.TITLES[uid] = title
        else:
            await db.run("DELETE FROM titles WHERE user_id=?", uid)
            ui.TITLES.pop(uid, None)

    def by(m):
        return ui.actor_rows(m.from_user, core.TEHRAN, core.jalali)

    async def say(m, icon, title, rows=()):
        text = ui.notice(icon, title, list(rows) + by(m))
        await (m.answer(text) if m.chat.type == "private" else m.reply(text))

    async def apply_role(m, uid, role, on, name=None):
        """Sudo is set by the bot owner only; sellers are set by any sudo."""
        if not m.from_user or not is_sudo(m.from_user.id):
            return
        if role == "sudo" and m.from_user.id != OWNER_ID:
            return await say(m, "⛔️", "فقط مالک ربات می‌تواند سودو تعیین کند")
        if role == "sudo" and uid == OWNER_ID and not on:
            return await say(m, "⛔️", "مالک ربات را نمی‌توان از سودو حذف کرد")
        if is_sudo(uid) and role == "seller" and uid not in SELLERS and on:
            return await say(m, "ℹ️", "این کاربر خودش سودو است", [("👤 کاربر", ui.who(uid, name))])
        await set_role(uid, role, on)
        title = "سودو" if role == "sudo" else "فروشنده"
        await say(m, "🛡" if on else "🚫", f"{title} {'تنظیم' if on else 'حذف'} شد",
                  [("👤 کاربر", ui.who(uid, name))])

    # private: «تنظیم سودو 123» / «حذف فروشنده 123» (افزودن هم کار می‌کند)
    @router.message(private, F.text.regexp(r"^(تنظیم|افزودن|حذف) (سودو|فروشنده) (\d{5,20})$").as_("match"))
    async def role_cmd(m, match):
        await apply_role(m, int(match[3]), ROLE_KEYS[match[2]], match[1] != "حذف")

    # group: reply to the person, then «تنظیم سودو» / «حذف سودو» / «تنظیم فروشنده» / «حذف فروشنده»
    REPLY_CMDS = {"تنظیم سودو": ("sudo", True), "حذف سودو": ("sudo", False),
                  "تنظیم فروشنده": ("seller", True), "حذف فروشنده": ("seller", False)}

    @router.message(group, F.reply_to_message)
    async def role_reply(m: Message):
        words = " ".join(norm_text(m.text).split())
        if words not in REPLY_CMDS or not m.from_user:
            raise SkipHandler  # not ours: let the other handlers (e.g. sticker/photo commands) see the reply
        if not is_sudo(m.from_user.id):
            return await m.reply(f"⛔️ فقط مالک یا سودوی ربات می‌تواند این کار را کند .\n"
                                 f"آیدی شما : <code>{m.from_user.id}</code>")
        target = m.reply_to_message.from_user
        if not target or target.is_bot:
            return await m.reply("روی پیام یک کاربر (نه ربات) ریپلای کن .")
        try:
            role, on = REPLY_CMDS[words]
            await apply_role(m, target.id, role, on, target.full_name)
        except Exception as e:  # noqa: BLE001 - say why it failed instead of staying silent
            core.log.exception("role reply")
            await m.reply(f"انجام نشد : {e}")

    @router.message(private, F.text.regexp(r"^عنوان (\d{5,20}) (.{1,40})$").as_("match"))
    async def title_cmd(m, match, bot: Bot):
        if not is_sudo(m.from_user.id):
            return
        uid, title = int(match[1]), match[2].strip()
        await set_title(uid, title)
        asyncio.create_task(titles_everywhere(bot, uid))
        await say(m, "🎖", "عنوان سراسری ثبت شد", [("👤 کاربر", ui.who(uid)), ("🎖 عنوان", title)])

    @router.message(private, F.text.regexp(r"^حذف عنوان (\d{5,20})$").as_("match"))
    async def drop_title_cmd(m, match):
        if not is_sudo(m.from_user.id):
            return
        uid = int(match[1])
        await set_title(uid, "")
        await say(m, "🗑", "عنوان سراسری حذف شد", [("👤 کاربر", ui.who(uid))])

    @router.message(private, F.text == "لیست دسترسی‌ها")
    async def list_cmd(m):
        if not is_sudo(m.from_user.id):
            return
        def names(ids):
            return "، ".join(ui.who(i) for i in sorted(ids)) or "—"
        text = ui.notice("📋", "دسترسی‌ها", [
            ("👑 مالک ربات", ui.who(OWNER_ID) if OWNER_ID else "—"),
            ("🛡 سودوها", names(SUDO - {OWNER_ID})),
            ("🛒 فروشنده‌ها", names(SELLERS)),
            ("🎖 عناوین", str(len(ui.TITLES))),
        ])
        await m.answer(text)

    @router.message(group, F.text.regexp(r"^عنوان سراسری (.{1,40})$").as_("match"))
    async def title_reply(m, match, bot: Bot):
        target = m.reply_to_message and m.reply_to_message.from_user
        if not is_sudo(m.from_user.id) or not target:
            return
        title = match[1].strip()
        await set_title(target.id, title)
        asyncio.create_task(titles_everywhere(bot, target.id))
        await say(m, "🎖", "عنوان سراسری ثبت شد", [("👤 کاربر", ui.who(target.id, target.full_name)),
                                                  ("🎖 عنوان", title)])

    @router.message(group, F.text == "حذف عنوان سراسری")
    async def drop_title_reply(m):
        target = m.reply_to_message and m.reply_to_message.from_user
        if not is_sudo(m.from_user.id) or not target:
            return
        await set_title(target.id, "")
        await say(m, "🗑", "عنوان سراسری حذف شد", [("👤 کاربر", ui.who(target.id, target.full_name))])

    async def gban_add(m, bot, uid, name=None):
        GBANS.add(uid)
        await db.run("INSERT OR IGNORE INTO gbans VALUES(?)", uid)
        asyncio.create_task(ban_everywhere(bot, uid))
        await say(m, "🚫", "بن سراسری", [("👤 کاربر", ui.who(uid, name)),
                                          ("📍 گروه‌ها", "در همه‌ی گروه‌های ربات")])

    async def gban_remove(m, bot, uid, name=None):
        GBANS.discard(uid)
        await db.run("DELETE FROM gbans WHERE user_id=?", uid)
        asyncio.create_task(unban_everywhere(bot, uid))
        await say(m, "✅", "بن سراسری برداشته شد", [("👤 کاربر", ui.who(uid, name))])

    @router.message(private, F.text.regexp(r"^(بن سراسری|رفع بن سراسری) (\d{5,20})$").as_("match"))
    async def gban_cmd(m, match, bot: Bot):
        if not is_sudo(m.from_user.id):
            return
        uid = int(match[2])
        if is_sudo(uid):
            return await m.answer("سودو را نمی‌توان بن سراسری کرد .")
        if match[1] == "بن سراسری":
            await gban_add(m, bot, uid)
        else:
            await gban_remove(m, bot, uid)

    @router.message(private, F.text == "لیست بن سراسری")
    async def gban_list(m):
        if not is_sudo(m.from_user.id):
            return
        names = "، ".join(ui.who(i) for i in sorted(GBANS)) or "—"
        await m.answer(ui.notice("🚫", "لیست بن سراسری", [("👥 تعداد", str(len(GBANS))), ("📋 افراد", names)]))

    @router.message(group, F.text == "بن سراسری")
    async def gban_reply(m, bot: Bot):
        target = m.reply_to_message and m.reply_to_message.from_user
        if not is_sudo(m.from_user.id) or not target or is_sudo(target.id):
            return
        await gban_add(m, bot, target.id, target.full_name)

    @router.message(group, F.text == "رفع بن سراسری")
    async def gunban_reply(m, bot: Bot):
        target = m.reply_to_message and m.reply_to_message.from_user
        if not is_sudo(m.from_user.id) or not target:
            return
        await gban_remove(m, bot, target.id, target.full_name)

    @router.message(group, F.new_chat_members)
    async def on_join(m, bot: Bot):
        for u in m.new_chat_members:
            if u.is_bot:
                continue
            if is_sudo(u.id) and u.id not in GBANS:
                await ensure_sudo_admin(bot, m.chat.id, u.id)
                continue
            if u.id in GBANS:
                try:
                    await bot.ban_chat_member(m.chat.id, u.id)
                except TelegramAPIError:
                    pass
        raise SkipHandler  # other join handlers still run

    @router.message(group)
    async def titled_member(m, bot: Bot):
        # first message of a sudo in a group: make them admin there; of a titled admin: set their title
        uid = m.from_user.id if m.from_user else None
        if is_sudo(uid):
            await ensure_sudo_admin(bot, m.chat.id, uid)
        elif uid in ui.TITLES and (m.chat.id, uid) not in applied:
            applied.add((m.chat.id, uid))
            await title_in(bot, m.chat.id, uid)
        raise SkipHandler

    core.roles_init = init
    return router, init
