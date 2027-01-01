"""D4RK Team - guards, games, whisper, porn filter, AI, SMS, helper account"""
import asyncio, base64, html, json, os, random, re, time
from collections import OrderedDict, defaultdict, deque

import aiohttp
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from sightpool import sight_accounts
from aiogram.types import (CallbackQuery, ChatMemberUpdated, ChatPermissions, InlineKeyboardButton as B,
                           InlineKeyboardMarkup as K, Message)

SWITCHES = {"ضد تبچی": "captcha", "ضد ممبر دزد": "thief", "ضد خیانت": "betray", "ضد سندر": "sender",
            "ضد پورن": "porn", "حذف سرویس": "service", "بازی": "games", "هوش مصنوعی": "ai",
            "پیامک": "sms"}
HELP = ("<b>روشن/خاموش</b> + نام: " + "، ".join(SWITCHES) +
        "\n<code>رسانه موقت 10</code> (دقیقه، 0 = خاموش)\n<b>بازی:</b> تاس، دارت، بولینگ، فوتبال، بسکتبال، "
        "اسلات، حدس عدد، سنگ کاغذ قیچی، دوز\n<b>هوش مصنوعی:</b> <code>ربات سوال</code>\n"
        "<b>نجوا:</b> ریپلای روی کاربر و بنویس «نجوا» ، بعد متن را در پیوی ربات بفرست\n<b>هلپر:</b> <code>پاکسازی کامل 500</code>")
NO_SEND = ChatPermissions(can_send_messages=False)
DICE = {"تاس": "🎲", "دارت": "🎯", "بولینگ": "🎳", "فوتبال": "⚽", "بسکتبال": "🏀", "اسلات": "🎰"}
RPS = ["🪨", "📄", "✂️"]


def who(u):
    return f'<a href="tg://user?id={u.id}">{html.escape(u.full_name)}</a>'


def setup(core):
    core.sight_accounts = sight_accounts
    db, router = core.db, Router()
    cache, bans, numbers, boards = {}, defaultdict(deque), {}, {}
    tasks, helper = set(), None

    async def init():
        await db.run("CREATE TABLE IF NOT EXISTS cfg2(chat_id INTEGER PRIMARY KEY, data TEXT)")
        await db.run("CREATE TABLE IF NOT EXISTS whisper(id TEXT PRIMARY KEY, sender INTEGER, "
                     "target TEXT, body TEXT)")

    async def get(chat_id):
        if chat_id not in cache:
            rows = await db.run("SELECT data FROM cfg2 WHERE chat_id=?", chat_id)
            cache[chat_id] = json.loads(rows[0][0]) if rows else {"games": True}
        return cache[chat_id]

    async def put(chat_id, key, value):
        cfg = (await get(chat_id)) | {key: value}
        await db.run("INSERT INTO cfg2 VALUES(?,?) ON CONFLICT(chat_id) DO UPDATE SET data=excluded.data",
                     chat_id, json.dumps(cfg))
        cache[chat_id] = cfg

    core.mget, core.mput = get, put

    def drop_cache(chat_id):
        cache.pop(chat_id, None)
        core.drop_xcache(chat_id)

    core.drop_cache = drop_cache
    core.later = lambda seconds, fn: later(seconds, fn)

    fun = re.compile(rf"^({'|'.join(DICE)}|حدس عدد|سنگ کاغذ قیچی|دوز|ربات .+|آمار|راهنما)$", re.S)
    core.is_fun = lambda text: bool(fun.match(text))
    core.SWEAR = [w for w in os.getenv("BAD_WORDS", "کیر,کص,جنده,کونی,مادرجنده").split(",") if w]
    core.stt_ready = lambda: all(os.getenv(k) for k in ("STT_URL", "STT_KEY", "STT_MODEL"))
    waiting = set()  # (chat_id, user_id) who have not pressed the captcha button

    async def voice_swears(bot, m):
        if not core.stt_ready() or m.voice.duration > 180:
            return False
        try:
            buf = await bot.download(m.voice)
            form = aiohttp.FormData({"model": os.getenv("STT_MODEL")})
            form.add_field("file", buf.read(), filename="voice.ogg")
            async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {os.getenv('STT_KEY')}"}) as s:
                async with s.post(os.getenv("STT_URL"), data=form) as r:
                    text = (await r.json())["text"]
        except (aiohttp.ClientError, KeyError, ValueError, TelegramAPIError) as e:
            core.log.warning("voice check failed: %s", e)
            return False
        words = set(re.findall(r"\w+", text.lower()))
        return bool(words & (set(core.SWEAR) | set((await get(m.chat.id)).get("banwords", []))))

    core.voice_swears = voice_swears

    def later(seconds, coro_fn):
        async def job():
            await asyncio.sleep(seconds)
            try:
                await coro_fn()
            except TelegramAPIError:
                pass
        task = asyncio.create_task(job())
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    async def sms(text):
        key, to = os.getenv("KAVENEGAR_KEY"), os.getenv("SMS_TO")
        if key and to:
            async with aiohttp.ClientSession() as s:
                await s.post(f"https://api.kavenegar.com/v1/{key}/sms/send.json",
                             data={"receptor": to, "message": text})

    porn_cache = OrderedDict()  # file_unique_id -> (time, raw Sightengine result): the same media is scanned once
    session = {"s": None}

    LONG_VIDEO, BIG_VIDEO = 60, 20 * 1024 * 1024  # sync video check: under a minute, and what Bot API can download

    def target(m):
        """(file, is_video): every video is checked frame by frame, pictures and long clips by one picture."""
        for x in (m.video, m.animation, m.video_note, m.document):
            if x and (x is not m.document or (x.mime_type or "").startswith("video/")):
                if (x.duration or 0) <= LONG_VIDEO and (x.file_size or 0) <= BIG_VIDEO:
                    return x, True
                return (x.thumbnail, False) if x.thumbnail else (None, False)
        if m.photo:
            sizes = sorted(m.photo, key=lambda p: max(p.width, p.height))
            return next((p for p in sizes if max(p.width, p.height) >= 640), sizes[-1]), False
        st = m.sticker
        if st and not (st.is_animated or st.is_video):
            return st, False
        if st and st.thumbnail:
            return st.thumbnail, False
        return None, False

    async def sight_call(raw, video, user, secret):
        """One Sightengine request: (json, http status), or (None, None) when the call itself failed."""
        form = aiohttp.FormData({"models": "nudity-2.1,recreational_drug,violence,weapon,gore-2.0",
                                 "api_user": user, "api_secret": secret})
        form.add_field("media", raw, filename="v.mp4" if video else "m.jpg")
        if session["s"] is None or session["s"].closed:
            session["s"] = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25))
        url = ("https://api.sightengine.com/1.0/video/check-sync.json" if video
               else "https://api.sightengine.com/1.0/check.json")
        try:
            async with session["s"].post(url, data=form) as r:
                return await r.json(content_type=None), r.status
        except Exception as e:  # noqa: BLE001 - a timeout on one account must not stop the others
            core.log.warning("sightengine call: %s", e)
            return None, None

    async def scan(bot, media, video):
        key = media.file_unique_id
        hit = porn_cache.get(key)
        if hit and time.time() - hit[0] < 6 * 3600:
            porn_cache.move_to_end(key)
            return hit[1]
        pool = core.sight
        candidates = pool.candidates()
        if not candidates:
            await pool.notify_owner(bot, "⚠️ ضدپورن : همه‌ی اکانت‌های Sightengine در دسترس نیستند . "
                                         "«وضعیت ضدپورن» را بزن یا اکانت تازه اضافه کن .")
            return None
        buf = await bot.download(media)
        raw = buf.getvalue()
        res = None
        for user, secret in candidates:  # least used first; a failed account is skipped for this media
            res, status = await sight_call(raw, video, user, secret)
            if res is None:
                continue  # network trouble: try the next account
            if res.get("status") == "success":
                await pool.ok(user)
                break
            err = res.get("error") or {}
            text = f"{err.get('type', '')} {err.get('message', '')}".lower()
            if status in (401, 403) or any(w in text for w in ("auth", "forbidden", "unauthor", "invalid key", "secret")):
                await pool.refused(user)
                await pool.notify_owner(bot, f"🔑 ضدپورن : کلید اکانت {user} نامعتبر است و از چرخه خارج شد .",
                                        urgent=True)
                res = None
                continue
            if status == 429 or any(w in text for w in ("quota", "limit", "credit", "subscription")):
                pause = await pool.quota_out(user)
                core.log.warning("sightengine %s out of quota, paused %d s", user, pause)
                res = None
                continue
            core.log.warning("sightengine: %s", err)  # the media itself failed: other accounts would fail too
            return None
        if res is None or res.get("status") != "success":
            if not pool.candidates():
                await pool.notify_owner(bot, "⚠️ ضدپورن : همه‌ی اکانت‌های Sightengine الان از کار افتاده‌اند .")
            return None  # not cached: the next message tries again
        if not video and os.getenv("GOOGLE_VISION_KEY"):
            res["vision"] = await vision(raw)  # a second service: pictures only
        porn_cache[key] = (time.time(), res)
        while len(porn_cache) > 5000:
            porn_cache.popitem(last=False)
        return res

    LIKELY = {"VERY_UNLIKELY": 0, "UNLIKELY": 0.2, "POSSIBLE": 0.5, "LIKELY": 0.8, "VERY_LIKELY": 1.0}

    async def vision(raw):
        """Google Cloud Vision SafeSearch: adult, violence and racy as 0..1. Any failure just gives nothing."""
        body = {"requests": [{"image": {"content": base64.b64encode(raw).decode()},
                              "features": [{"type": "SAFE_SEARCH_DETECTION"}]}]}
        try:
            async with session["s"].post("https://vision.googleapis.com/v1/images:annotate",
                                         params={"key": os.getenv("GOOGLE_VISION_KEY")}, json=body) as r:
                data = await r.json()
            ann = (data.get("responses") or [{}])[0].get("safeSearchAnnotation") or {}
            return {k: LIKELY.get(ann.get(k.upper(), "VERY_UNLIKELY"), 0) for k in ("adult", "violence", "racy")}
        except Exception as e:  # noqa: BLE001 - a dead second service must not stop the first one
            core.log.warning("vision: %s", e)
            return {}

    def frames_of(res):
        data = res.get("data")
        if isinstance(data, dict) and isinstance(data.get("frames"), list):
            return data["frames"]  # a video: judge every frame
        return [res]

    def verdict(res, cfg):
        """Judged with the group's own strength, so changing the slider needs no new API call."""
        limit = cfg.get("threshold", 60) / 100
        for frame in frames_of(res):
            scores = [0]
            nudity = frame.get("nudity", {})
            if cfg.get("porn"):
                scores += [nudity.get(k, 0) for k in ("sexual_activity", "sexual_display", "erotica")]
                if cfg.get("porn_level") == "strict":
                    scores.append(nudity.get("suggestive", 0) * 0.8)
            if cfg.get("drug"):
                scores.append(frame.get("recreational_drug", {}).get("prob", 0))
            if cfg.get("violence"):
                scores.append(frame.get("violence", {}).get("prob", 0))
            if cfg.get("weapon"):
                scores.append(frame.get("weapon", {}).get("prob", 0))
            if cfg.get("gore"):
                scores.append(frame.get("gore", {}).get("prob", 0))
            extra = res.get("vision") or {}  # the second service's picture verdict
            if cfg.get("porn"):
                scores.append(extra.get("adult", 0))
            if cfg.get("violence"):
                scores.append(extra.get("violence", 0))
            if max(scores) > limit:
                return True
        return False

    async def is_porn(m, bot, cfg):
        if not sight_accounts():
            return False
        media, video = target(m)
        if not media:
            return False
        res = await scan(bot, media, video)
        return bool(res) and verdict(res, cfg)

    async def porn_applies(m, bot, cfg):
        """users: regular members / vip: + VIPs / strict: + admins (owners and anonymous admins exempt)."""
        level = cfg.get("porn_level", "users")
        if m.sender_chat:
            return m.sender_chat.id != m.chat.id and not m.is_automatic_forward
        if not m.from_user:
            return False
        uid = m.from_user.id
        if level == "strict":
            return not await core.is_owner(bot, m.chat.id, uid)
        if await core.sender_is_admin(m, bot):
            return False
        return level == "vip" or uid not in (await core.xget(m.chat.id))["vip"]

    async def check_porn(m, bot, cfg):
        if cfg.get("porn_expire", 0) < time.time():  # anti-porn is charged on its own
            return False
        if not any(cfg.get(k) for k in ("porn", "drug", "violence", "weapon", "gore")):
            return False
        kind = next((k for k in ("photo", "video", "animation", "sticker", "video_note", "document")
                     if getattr(m, k)), None)  # a GIF also has .document, so take the first match only
        if not kind or kind in cfg.get("porn_skip", []) or not await porn_applies(m, bot, cfg):
            return False
        return await is_porn(m, bot, cfg)

    async def give_up(bot, msg, user_id):
        chat_id = msg.chat.id
        if (chat_id, user_id) not in waiting:
            return
        waiting.discard((chat_id, user_id))
        cfg = await get(chat_id)
        mode = cfg.get("tab_mode", "kick")
        if mode != "mute":  # already muted by the captcha
            await bot.ban_chat_member(chat_id, user_id)
            if mode == "kick":
                await bot.unban_chat_member(chat_id, user_id)
        await msg.delete()

    async def middleware(handler, m: Message, data):
        if (m.chat.type not in ("group", "supergroup") or await core.get_locks(m.chat.id) is None
                or await core.expired(m.chat.id)):
            return await handler(m, data)
        bot, cfg, chat_id = data["bot"], await get(m.chat.id), m.chat.id
        try:
            if await check_porn(m, bot, cfg):
                if m.from_user:
                    await core.count(m.chat.id, "porn", m.from_user.id, m.from_user.full_name)
                await core.removed(m, bot, "تصویر یا فیلم نامناسب ( ضد پورن )")
                return await m.delete()
            if m.new_chat_members and cfg.get("captcha"):
                for u in m.new_chat_members:
                    suspicious = not u.username or not u.last_name
                    if not u.is_bot and (suspicious or not cfg.get("susp", True)):
                        await bot.restrict_chat_member(chat_id, u.id, NO_SEND)
                        sent = await m.answer(f"{who(u)} برای چت کردن دکمه رو بزن:", reply_markup=K(
                            inline_keyboard=[[B(text="من ربات نیستم ✅", callback_data=f"g:cap:{u.id}",
                                                style="success")]]))
                        waiting.add((chat_id, u.id))
                        later(cfg.get("captcha_min", 3) * 60, lambda uid=u.id, msg=sent: give_up(bot, msg, uid))
            service = (m.new_chat_members or m.left_chat_member or m.pinned_message or m.new_chat_title
                       or m.new_chat_photo or m.video_chat_started or m.video_chat_ended)
            kind = ("join" if m.new_chat_members else "left" if m.left_chat_member else "pin" if m.pinned_message
                    else "call" if m.video_chat_started or m.video_chat_ended else "info")
            if service and (cfg.get("service") or kind in cfg.get("svc", [])):
                later(2, m.delete)
            if not service and not m.is_automatic_forward and not await core.sender_is_admin(m, bot):
                if m.sender_chat and cfg.get("sender"):
                    await core.removed(m, bot, "ارسال به‌نام کانال یا گروه ( ضد سندر )")
                    return await m.delete()
                if cfg.get("thief") and re.search(r"(t|telegram)\.me/(\+|joinchat/)|tg://join",
                                                  core.text_of(m) + " ".join(
                                                      e.url or "" for e in m.entities or []), re.I):
                    await core.removed(m, bot, "لینک دعوت گروه دیگر ( ضد ممبر دزد )")
                    await m.delete()
                    if not m.sender_chat:
                        mode = cfg.get("thiefmode") or "mute"
                        if mode == "mute":
                            await bot.restrict_chat_member(chat_id, m.from_user.id, NO_SEND)
                        elif mode == "ban":
                            await bot.ban_chat_member(chat_id, m.from_user.id)
                        if mode != "delete":
                            await m.answer(f"⛔️ {who(m.from_user)} تبلیغ گروه دیگه: {mode}")
                    return
            if cfg.get("temp") and (m.photo or m.video or m.animation or m.document or m.sticker):
                later(cfg["temp"] * 60, m.delete)
        except (TelegramAPIError, aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
            core.log.warning("guard failed in %s: %s", chat_id, e)
        return await handler(m, data)

    @router.chat_member()
    async def betrayal(ev: ChatMemberUpdated, bot: Bot):
        cfg, actor, new = await get(ev.chat.id), ev.from_user, ev.new_chat_member
        removed = actor.id != new.user.id and new.status in ("kicked", "left")
        muted = (cfg.get("betray_cases", 1) == 2 and actor.id != new.user.id and new.status == "restricted"
                 and not new.can_send_messages)
        if not cfg.get("betray") or not (removed or muted) or actor.id == bot.id:
            return
        window, count = cfg.get("betray_window", 2), cfg.get("betray_count", 5)
        q, now = bans[ev.chat.id, actor.id], time.time()
        q.append(now)
        while now - q[0] > window:
            q.popleft()
        if len(q) < count:
            return
        q.clear()
        mode = cfg.get("betray_mode", "demote")
        text = f"🚨 {who(actor)} در {window} ثانیه {count} نفر رو حذف کرد."
        try:  # works only for admins promoted by this bot
            await bot.promote_chat_member(ev.chat.id, actor.id, can_manage_chat=False,
                                          can_restrict_members=False, can_delete_messages=False,
                                          can_invite_users=False, can_promote_members=False)
            if mode != "demote":
                await bot.ban_chat_member(ev.chat.id, actor.id)
                if mode == "kick":
                    await bot.unban_chat_member(ev.chat.id, actor.id)
            text += {"demote": " عزل شد.", "kick": " اخراج شد.", "ban": " مسدود شد."}[mode]
        except TelegramAPIError:
            text += " نتونستم عزلش کنم؛ مالک سریع بررسی کنه."
        await bot.send_message(ev.chat.id, text)
        if cfg.get("sms"):
            await sms(f"D4RK: mass removal in {ev.chat.title}")

    def command(pattern, admin=False):
        def wrap(fn):
            async def run(m: Message, bot: Bot, match: re.Match):
                if await core.get_locks(m.chat.id) is None or await core.expired(m.chat.id):
                    return
                if not admin or await core.sender_is_admin(m, bot):
                    await fn(m, bot, match)
            router.message.register(run, F.chat.type.in_({"group", "supergroup"}),
                                    F.text.regexp(pattern).as_("match"))
            return fn
        return wrap

    @command(rf"^(روشن|خاموش) ({'|'.join(SWITCHES)})$", admin=True)
    async def switch(m, bot, match):
        await put(m.chat.id, SWITCHES[match[2]], match[1] == "روشن")
        await m.reply("✅ ذخیره شد.")

    @command(r"^رسانه موقت (\d{1,4})$", admin=True)
    async def temp(m, bot, match):
        await put(m.chat.id, "temp", int(match[1]))
        await m.reply("✅ ذخیره شد.")

    @command(r"^راهنمای پیشرفته$")
    async def guide(m, bot, match):
        await m.reply(HELP)

    @command(rf"^({'|'.join(DICE)}|حدس عدد|سنگ کاغذ قیچی|دوز)$")
    async def game(m, bot, match):
        if not (await get(m.chat.id)).get("games"):
            return
        name = match[1]
        if name in DICE:
            await m.reply_dice(emoji=DICE[name])
        elif name == "حدس عدد":
            numbers[m.chat.id] = random.randint(1, 100)
            await m.reply("یه عدد بین ۱ تا ۱۰۰ انتخاب کردم. حدس بزنید!")
        elif name == "دوز":
            msg = await m.reply("❌⭕️ دوز: نفر اول و دوم بازی کنن.", reply_markup=grid([" "] * 9))
            boards[m.chat.id, msg.message_id] = {"b": [" "] * 9, "p": []}
        else:
            await m.reply("انتخاب کن:", reply_markup=K(inline_keyboard=[
                [B(text=x, callback_data=f"g:rps:{i}") for i, x in enumerate(RPS)]]))

    @command(r"^\d{1,3}$")
    async def guess(m, bot, match):
        secret, n = numbers.get(m.chat.id), int(match[0])
        if secret is None:
            return
        if n == secret:
            del numbers[m.chat.id]
            await m.reply(f"🎉 {who(m.from_user)} درست گفتی!")
        else:
            await m.reply("بیشتر ⬆️" if n < secret else "کمتر ⬇️")

    def grid(b):
        return K(inline_keyboard=[[B(text=b[i] if b[i] != " " else "▫️", callback_data=f"g:ttt:{i}")
                                   for i in range(r, r + 3)] for r in (0, 3, 6)])

    @router.callback_query(F.data.startswith("g:"))
    async def play(c: CallbackQuery, bot: Bot):
        _, kind, value = c.data.split(":")
        chat_id, i = c.message.chat.id, int(value)
        if kind == "cap":
            if c.from_user.id != i:
                return await c.answer("این دکمه برای تو نیست")
            waiting.discard((chat_id, i))
            await bot.restrict_chat_member(chat_id, i, (await bot.get_chat(chat_id)).permissions)
            await c.message.delete()
        elif kind == "rps":
            mine = random.randrange(3)
            result = ["مساوی", "بردی 🎉", "باختی"][(i - mine) % 3]
            return await c.answer(f"تو {RPS[i]} من {RPS[mine]} : {result}", show_alert=True)
        else:
            key = (chat_id, c.message.message_id)
            g, uid = boards.get(key), c.from_user.id
            if not g:
                return await c.answer("بازی تموم شده")
            if uid not in g["p"] and len(g["p"]) < 2:
                g["p"].append(uid)
            turn = sum(x != " " for x in g["b"]) % 2
            if turn >= len(g["p"]) or g["p"][turn] != uid or g["b"][i] != " ":
                return await c.answer("الان نمی‌شه")
            b = g["b"]
            b[i] = "❌⭕"[turn]
            lines = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))
            won = any(b[x] == b[y] == b[z] != " " for x, y, z in lines)
            text = f"🏆 {who(c.from_user)} برد!" if won else "مساوی شد." if " " not in b else None
            if text:
                del boards[key]
                await c.message.edit_text(text, reply_markup=grid(b))
            else:
                await c.message.edit_reply_markup(reply_markup=grid(b))
        await c.answer()

    @command(r"(?s)^ربات (.+)$")
    async def ai(m, bot, match):
        url, key, model = os.getenv("AI_URL"), os.getenv("AI_KEY"), os.getenv("AI_MODEL")
        if not (await get(m.chat.id)).get("ai") or not (url and key and model):
            return
        body = {"model": model, "messages": [{"role": "user", "content": match[1][:1000]}]}
        try:
            async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {key}"}) as s:
                async with s.post(url, json=body) as r:
                    answer = (await r.json())["choices"][0]["message"]["content"]
            await m.reply(html.escape(answer[:3500]))
        except (aiohttp.ClientError, KeyError, ValueError):
            await m.reply("هوش مصنوعی جواب نداد.")

    core.helper_ready = lambda: all(os.getenv(k) for k in ("HELPER_SESSION", "API_ID", "API_HASH"))

    async def get_helper():
        nonlocal helper
        if helper is None:
            from telethon import TelegramClient
            from telethon.sessions import StringSession
            helper = TelegramClient(StringSession(os.environ["HELPER_SESSION"]), int(os.environ["API_ID"]),
                                    os.environ["API_HASH"])
            await helper.connect()
            await helper.get_dialogs()
        return helper

    core.get_helper = get_helper

    @command(r"^پاکسازی کامل (\d{1,4})$", admin=True)
    async def full_purge(m, bot, match):
        if not core.helper_ready():
            return await m.reply("هلپر تنظیم نشده. برای پیام‌های دو روز اخیر: «پاکسازی همه»")
        client = await get_helper()
        ids = [x.id async for x in client.iter_messages(m.chat.id, limit=int(match[1]))]
        await client.delete_messages(m.chat.id, ids)
        await bot.send_message(m.chat.id, f"🧹 {len(ids)} پیام پاک شد.")

    return router, middleware, init
