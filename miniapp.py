"""D4RK Team - the management mini app (Telegram Web App), owner of the group only"""
import hashlib, hmac, html, json, os, time
from pathlib import Path
from urllib.parse import parse_qsl

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, WebAppInfo
from aiohttp import web

from submenus import REPORT, REPORT_MODES
from ui import btn, kb

PAGE = Path(__file__).with_name("webapp.html")
# setting key -> (store, kind, limits)
SETTINGS = {
    "captcha": ("m", bool), "biolink": ("m", bool), "trial": ("m", bool), "chain": ("m", bool), "porn": ("m", bool),
    "drug": ("m", bool), "violence": ("m", bool), "betray": ("m", bool), "joinlock": ("m", bool),
    "service": ("m", bool), "thief": ("m", bool), "sender": ("m", bool), "panelreport": ("m", bool),
    "welcome_on": ("x", bool), "flood": ("x", int, 0, 100), "long": ("x", int, 0, 100000), "add": ("x", int, 0, 100),
    "selfdel": ("m", int, 0, 3600), "warn_limit": ("m", int, 1, 20), "ar_mode": ("m", str, REPORT_MODES),
}
TEXTS = ("welcome", "bye", "rules")
STAFF = ("owners", "seniors", "deputies", "mods", "vip")


def user_of(init_data, token, max_age=86400):
    """The Telegram user who opened the app, or None if the signature is wrong or old."""
    fields = dict(parse_qsl(init_data or "", keep_blank_values=True))
    received = fields.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    try:
        if not hmac.compare_digest(expected, received) or time.time() - int(fields["auth_date"]) > max_age:
            return None
        return json.loads(fields["user"])
    except (KeyError, ValueError):
        return None


def setup(core):
    router = Router()

    @router.callback_query(F.data == "w:open")
    async def open_app(c: CallbackQuery, bot: Bot):
        chat = c.message.chat
        if not await core.is_admin(bot, chat.id, c.from_user.id) or not await core.is_owner(bot, chat.id, c.from_user.id):
            return await c.answer("این پنل فقط برای مالک همین گروه باز می‌شود .", show_alert=True)
        if not core.BASE_URL:
            return await c.answer("مینی‌اپ فقط وقتی ربات روی سرور (Render) اجرا شود کار می‌کند.", show_alert=True)
        try:
            await bot.send_message(
                c.from_user.id,
                f"🎛 <b>پنل مدیریت مینی اپ</b>\n\n• گروه : {html.escape(chat.title or '')}\n• آیدی : <code>{chat.id}</code>\n\n"
                "با دکمه‌ی زیر وارد پنل شوید ؛ قفل‌ها ، تنظیمات ، فیلترها ، دسترسی‌های گروه و کاربران همین گروه را "
                "از آنجا مدیریت کنید .\n≑ این پنل فقط برای مالک همین گروه باز می‌شود .",
                reply_markup=kb([[btn("🎛 ورود به پنل مینی اپ", web_app=WebAppInfo(
                    url=f"{core.BASE_URL}/app?c={chat.id}"))]]))
        except TelegramAPIError:
            return await c.answer("اول ربات رو تو پیوی استارت کن.", show_alert=True)
        await c.answer("✓ دکمه‌ی ورود به تنظیمات هوشمند به پیوی شما ارسال شد", show_alert=True)

    async def state(bot, chat_id):
        chat = await bot.get_chat(chat_id)
        x, m, locks = await core.xget(chat_id), await core.mget(chat_id), await core.get_locks(chat_id)
        warned = await core.db.run("SELECT COUNT(*) FROM warns WHERE chat_id=?", chat_id)
        important = ["link", "username", "forward", "bot", "attack", "swear", "inline", "fwdchannel"]
        score = sum(k in locks for k in important) + sum(bool(m.get(k)) for k in ("captcha", "betray"))
        return {
            "title": chat.title, "id": str(chat_id), "members": await bot.get_chat_member_count(chat_id),
            "credit": max(0, int((x["expire"] - time.time()) / 86400)) if os.getenv("SUBSCRIPTION") else None,
            "security": round(100 * score / (len(important) + 2)),
            "locks": [{"key": k, "label": label, "mode": locks.get(k)} for k, (label, _) in core.ALL.items()
                      if k != "allmedia"],
            "allMedia": core.is_on(locks, "everything"), "modes": core.MODES,
            "settings": {k: (x if s[0] == "x" else m).get(k, {"welcome_on": True, "panelreport": True,
                                                              "chain": True, "warn_limit": 3}.get(k, 0))
                         for k, s in SETTINGS.items()},
            "texts": {k: html.unescape(x.get(k) or "") for k in TEXTS},
            "words": x["words"], "reportWords": m.get("ar_words", []),
            "report": [{"key": k, "label": v[0], "on": k in m.get("ar_cats", [])} for k, v in REPORT.items()],
            "reportModes": REPORT_MODES,
            "lists": {k: [str(i) for i in x.get(k, [])] for k in STAFF + ("muted", "banned")},
            "warned": warned[0][0], "history": m.get("history", []),
            "helper": bool(core.helper_ready()),
        }

    async def change(bot, chat_id, user, action, args):
        """Applies one change; returns a message for the person."""
        if action == "lock":
            key, locks = args["key"], dict(await core.get_locks(chat_id))
            if key == "everything":
                core.toggle_lock(locks, key)
            elif key in core.ALL:
                order = [None, *core.MODES]
                new = order[(order.index(locks.get(key)) + 1) % len(order)]
                if new:
                    locks[key] = new
                else:
                    locks.pop(key, None)
                    locks.pop("allmedia", None)
            else:
                return "قفل ناشناخته"
            await core.save_locks(chat_id, locks)
        elif action == "set":
            key, value = args["key"], args["value"]
            store, kind, *limit = SETTINGS[key]
            if kind is bool:
                value = bool(value)
            elif kind is int:
                value = min(limit[1], max(limit[0], int(value)))
            elif value not in limit[0]:
                return "مقدار نامعتبر"
            await (core.xput if store == "x" else core.mput)(chat_id, key, value)
        elif action == "category":
            if args["key"] not in REPORT:
                return "دسته ناشناخته"
            current = set((await core.mget(chat_id)).get("ar_cats", [])) ^ {args["key"]}
            await core.mput(chat_id, "ar_cats", sorted(current))
        elif action == "word":
            word = str(args["word"]).strip().lower()[:64]
            get, put, key = (core.mget, core.mput, "ar_words") if args.get("report") else (core.xget, core.xput, "words")
            words = set((await get(chat_id)).get(key, []))
            words = words - {word} if args.get("remove") else words | ({word} if word else set())
            await put(chat_id, key, sorted(words))
        elif action == "text":
            if args["key"] not in TEXTS:
                return "نامعتبر"
            await core.xput(chat_id, args["key"], html.escape(str(args["value"])[:3000]))
        elif action == "remove":
            key, target = args["list"], int(args["id"])
            if key not in STAFF:
                return "نامعتبر"
            await core.xput(chat_id, key, [i for i in (await core.xget(chat_id)).get(key, []) if i != target])
        elif action == "user":
            act, target = args["act"], int(str(args["id"]).strip())
            if act not in ("ban", "mute", "unban", "unmute", "vip+"):
                return "نامعتبر"
            if act in ("ban", "mute") and await core.is_admin(bot, chat_id, target):
                return "این کاربر جزو مقام‌داران است"
            failure, _ = await core.member_apply(bot, chat_id, act, target)
            if failure:
                return failure
        elif action == "members":
            kind = args["kind"]
            if kind == "limited":
                return f"{await core.clear_list(bot, chat_id, 'muted')} نفر آزاد شد"
            if kind not in ("deleted", "fake", "week", "month", "bots"):
                return "نامعتبر"
            done, error = await core.clean_members(bot, chat_id, kind)
            return error or f"{done} عضو حذف شد"
        else:
            return "دستور ناشناخته"
        core.admin_cache.pop(chat_id, None)
        core.report(bot, await bot.get_chat(chat_id), user, f"تغییر از مینی‌اپ : {action} {args.get('key', '')}")
        return "ذخیره شد ✓"

    def routes(app, bot):
        async def page(_):
            return web.Response(text=PAGE.read_text(encoding="utf-8"), content_type="text/html",
                                headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

        async def api(request):
            try:
                body = await request.json()
                chat_id = int(body["chat"])
                person = user_of(body.get("initData"), bot.token)
                if not person:
                    return web.json_response({"error": "پنل را از دکمه‌ی داخل ربات باز کنید ."}, status=401)
                if await core.get_locks(chat_id) is None or not await core.is_owner(bot, chat_id, person["id"]):
                    return web.json_response({"error": "فقط مالک همین گروه ."}, status=403)
                message = None
                if body.get("action"):
                    from aiogram.types import User
                    actor = User(id=person["id"], is_bot=False, first_name=person.get("first_name", "-"),
                                 username=person.get("username"))
                    message = await change(bot, chat_id, actor, body["action"], body.get("args") or {})
                return web.json_response({"state": await state(bot, chat_id), "message": message})
            except (KeyError, ValueError, TypeError):
                return web.json_response({"error": "درخواست نامعتبر"}, status=400)
            except TelegramAPIError as e:
                core.log.warning("mini app: %s", e)
                return web.json_response({"error": "تلگرام درخواست را رد کرد ؛ دسترسی‌های ربات را بررسی کنید ."},
                                         status=502)

        app.router.add_get("/app", page)
        app.router.add_post("/app/api", api)

    core.miniapp_routes = routes
    return router
