"""D4RK Team - full games: اسم فامیل, مافیا (roles in private chat, night and day) and وردل فارسی."""
import asyncio, random, re
from collections import Counter

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, Message

import fun
import play
from rich import table
from ui import BLUE, GREEN, RED, btn, cmd, fa, kb, norm, who

GAME2 = {}  # chat id -> the one full game running in that group
NF_SECS, MF_NIGHT, MF_DAY, WD_SECS = 120, 60, 90, 300
NF_CATS = [("اسم", "name"), ("فامیل", "family"), ("شهر", "city"), ("کشور", "country"),
           ("غذا", "food"), ("حیوان", "animal"), ("رنگ", "color"), ("میوه", "fruit")]
NF_KEY = {norm(label): key for label, key in NF_CATS}
NF_LETTERS = list("ابپتثجچحخدذرزسشصضطظعغفقکگلمنوهی")
ROLE_NAME = {"mafia": "🔪 مافیا", "doctor": "💉 دکتر", "detective": "🕵️ کارآگاه", "citizen": "👤 شهروند"}
ROLE_HELP = {"mafia": "هر شب با دکمه‌های همین پیوی یک نفر را برای حذف انتخاب کن . مافیاها با هم رأی می‌دهند .",
             "doctor": "هر شب یک نفر را نجات بده ( می‌توانی خودت را هم انتخاب کنی ) .",
             "detective": "هر شب یک نفر را بررسی کن تا بفهمی مافیا است یا نه .",
             "citizen": "روزها در گروه بحث کن و به کسی که فکر می‌کنی مافیاست رأی بده ."}
WD_SQ = {"g": "🟩", "y": "🟨", "x": "⬜"}
WORDS = ["باران", "آسمان", "پنجره", "گلدان", "تابلو", "مدرسه", "نقاشی", "سلامت", "کلمات", "دوستی", "تفریح",
         "جاسوس", "پرواز", "ستاره", "فرشته", "دیوار", "شکوفه", "رنگین", "موزیک", "بلوند", "قلعه‌ها", "خورشید",
         "آهنگی", "کیسه‌ها", "ماجرا", "خانواده", "عروسک", "مهربان", "کودکی", "تنهایی", "سینما", "زیتون"]
WORDS = [w for w in (norm(x) for x in WORDS) if len(w.replace(" ", "")) == 5 and re.fullmatch(r"[\u0621-\u06CC]+", w)]


def busy(chat):
    return chat in GAME2 or chat in fun.GAMES or chat in play.MP or chat in play.LOBBY


def nf_valid(value, letter):
    return bool(value) and value.startswith(letter) and bool(re.fullmatch(r"[\u0621-\u06CC\u200c ]+", value))


def nf_reason(value, letter):
    """Why an answer does not count, in plain words (empty string when it counts)."""
    if not value:
        return "خالی"
    if not value.startswith(letter):
        return f"با «{letter}» شروع نشده"
    if not nf_valid(value, letter):
        return "فقط حروف فارسی"
    return ""


def wd_score(guess, word):
    res, left = ["x"] * 5, list(word)
    for i, (g_, w_) in enumerate(zip(guess, word)):
        if g_ == w_:
            res[i], left[i] = "g", None
    for i, g_ in enumerate(guess):
        if res[i] != "g" and g_ in left:
            res[i], left[left.index(g_)] = "y", None
    return res


def setup(core):
    router = Router()
    group = F.chat.type.in_({"group", "supergroup"})

    async def can_manage(bot, chat_id, uid, creator=None):
        return uid in (creator, core.OWNER_ID) or await core.is_admin(bot, chat_id, uid)

    async def award(chat, uid, name, points):
        if points > 0:
            await core.count(chat, "gamept", uid, name, points)

    # ================= اسم فامیل =================
    async def nf_start(bot, chat, host=None):
        if busy(chat):
            return await bot.send_message(chat, fun.frame("⚠️ بازی در جریان", "یک بازی دیگر در جریان است ."))
        letter = random.choice(NF_LETTERS)
        g = {"kind": "nf", "letter": letter, "answers": {}, "names": {}, "seq": 1, "host": host}
        GAME2[chat] = g
        lines = "\n".join(f"{label}: ..." for label, _ in NF_CATS)
        await bot.send_message(chat, fun.frame("🔤 اسم فامیل", f"حرف این دور : <b>{letter}</b>\n"
                                               f"راه سریع : ۸ جواب را به ترتیب با «،» جدا کن ، یا «-» برای خالی :\n"
                                               f"<code>علی، فاطمه، تهران، ایران، سیب، گربه، قرمز، موز</code>\n"
                                               f"یا به شکل کامل :\n<code>{lines}</code>\n"
                                               f"⏱ {fa(NF_SECS)} ثانیه فرصت داری . جواب تکراری امتیاز کمتری دارد ."))
        await bot.send_message(chat, fun.frame("⏱ زمان", "وقت تمام شد یا زودتر با دکمه‌ی زیر پایان بده ."),
                               reply_markup=kb([[btn("⏹ پایان زودتر", "nfx:end", RED)]]))
        asyncio.create_task(nf_timer(bot, chat, g["seq"]))

    async def nf_timer(bot, chat, seq):
        await asyncio.sleep(NF_SECS)
        g = GAME2.get(chat)
        if g and g["kind"] == "nf" and g["seq"] == seq:
            await nf_finish(bot, chat)

    @router.callback_query(F.data == "nfx:end")
    async def nf_stop(c: CallbackQuery, bot: Bot):
        chat = c.message.chat.id
        g = GAME2.get(chat)
        if not g or g["kind"] != "nf":
            return await c.answer("بازی‌ای در جریان نیست .", show_alert=True)
        if not (await core.is_admin(bot, chat, c.from_user.id) or c.from_user.id == g.get("host")):
            return await c.answer("فقط مدیران یا شروع‌کننده‌ی بازی می‌توانند پایان دهند .", show_alert=True)
        await c.answer()
        await nf_finish(bot, chat)

    async def nf_finish(bot, chat):
        g = GAME2.pop(chat, None)
        if not g:
            return
        letter, answers = g["letter"], g["answers"]
        scores = {uid: 0 for uid in answers}
        for key, _ in NF_CATS:
            counts = Counter(norm(a.get(key, "")) for a in answers.values() if nf_valid(norm(a.get(key, "")), letter))
            for uid, a in answers.items():
                v = norm(a.get(key, ""))
                if nf_valid(v, letter):
                    scores[uid] += 10 if counts[v] == 1 else 5
        rows = [[who(uid, g["names"][uid]), fa(pts)] for uid, pts in sorted(scores.items(), key=lambda x: -x[1])]
        body = f"حرف : <b>{letter}</b>\n" + (table(["بازیکن", "امتیاز"], rows) if rows else "کسی جواب نداد .")
        if answers:
            lines = []
            for uid, pts in sorted(scores.items(), key=lambda x: -x[1]):
                words = " · ".join(norm(answers[uid].get(key, "")) or "—" for _, key in NF_CATS)
                lines.append(f"👤 {who(uid, g['names'][uid])} ({fa(pts)} امتیاز)\n{words}")
            body += "\n\n" + "\n\n".join(lines)
        await bot.send_message(chat, fun.frame("🏁 پایان اسم فامیل", body))
        for uid, pts in scores.items():
            await award(chat, uid, g["names"][uid], pts // 5)

    def nf_short(text):
        """Eight answers in order, separated by «،» or new lines; «-» skips one."""
        parts = [p.strip() for p in re.split(r"[،,\n]", text)]
        return parts if len(parts) == len(NF_CATS) and all(parts) else None

    def nf_running(m):
        g = GAME2.get(m.chat.id)
        if not (g and g["kind"] == "nf" and m.text and m.from_user):
            return False
        return ":" in m.text or "：" in m.text or nf_short(m.text) is not None

    @router.message(group, nf_running)
    async def nf_answer(m: Message):
        g = GAME2.get(m.chat.id)
        parsed = {}
        short = nf_short(m.text) if not (":" in m.text or "：" in m.text) else None
        if short:
            for (_, key), value in zip(NF_CATS, short):
                if value not in ("-", "—"):
                    parsed[key] = norm(value)
        for line in m.text.replace("：", ":").splitlines():
            head, sep, value = line.partition(":")
            key = NF_KEY.get(norm(head))
            if key and sep:
                parsed[key] = norm(value)
        if not parsed:
            return
        mine = {**g["answers"].get(m.from_user.id, {}), **parsed}
        g["answers"][m.from_user.id] = mine
        g["names"][m.from_user.id] = m.from_user.full_name
        ok_n, bad = 0, []
        for label, key in NF_CATS:
            value = norm(mine.get(key, ""))
            reason = nf_reason(value, g["letter"])
            if reason:
                bad.append(f"• {label} : {reason}")
            else:
                ok_n += 1
        text = f"✅ <b>ثبت شد</b> — {fa(ok_n)} از {fa(len(NF_CATS))} جواب معتبر"
        if bad:
            text += "\n" + "\n".join(bad[:4]) + ("\n…" if len(bad) > 4 else "")
        await m.reply(text)

    # ================= مافیا =================
    def mf_alive(g):
        return [u for u in g["players"] if u in g["alive"]]

    def pick_kb(chat, code, uids, g):
        rows = [[btn(g["players"][u], f"mf:{code}:{chat}:{u}", BLUE) for u in uids[i:i + 2]]
                for i in range(0, len(uids), 2)]
        return kb(rows)

    def mf_winner(g):
        alive = g["alive"]
        mafia = sum(1 for u in alive if g["roles"][u] == "mafia")
        if mafia == 0:
            return "citizens"
        if mafia >= len(alive) - mafia:
            return "mafia"
        return None

    async def mf_open(bot, chat, uid, name):
        if busy(chat):
            return await bot.send_message(chat, fun.frame("⚠️ بازی در جریان", "یک بازی دیگر در جریان است ."))
        g = {"kind": "mf", "stage": "lobby", "creator": uid, "players": {}, "seq": 0}
        GAME2[chat] = g
        await bot.send_message(chat, mf_lobby_text(g), reply_markup=mf_lobby_markup())

    def mf_lobby_text(g):
        names = "\n".join(f"• {who(u, n)}" for u, n in g["players"].items()) or "هنوز کسی وارد نشده"
        return fun.frame("🎭 مافیای کامل", "برای ورود دکمه «ورود» را بزن . حداقل ۵ و حداکثر ۱۵ نفر .\n"
                         "هر بازیکن باید ربات را در پیوی استارت کرده باشد .\n"
                         f"👥 بازیکنان ( {fa(len(g['players']))} ) :\n{names}")

    def mf_lobby_markup():
        return kb([[btn("✋ ورود", "mf:join", GREEN)],
                   [btn("▶️ شروع بازی", "mf:start", GREEN), btn("⏹ پایان", "mf:stop", RED)]])

    async def mf_begin(bot, chat, g):
        players = list(g["players"])
        n = len(players)
        roles = ["mafia"] * max(1, n // 4) + ["doctor"] * (1 if n >= 6 else 0) + ["detective"] * (1 if n >= 7 else 0)
        roles += ["citizen"] * (n - len(roles))
        random.shuffle(roles)
        g["roles"] = dict(zip(players, roles))
        missing = []
        for u in players:
            try:
                await bot.send_message(u, f"🎭 نقش تو در مافیا : <b>{ROLE_NAME[g['roles'][u]]}</b>\n{ROLE_HELP[g['roles'][u]]}")
            except TelegramAPIError:
                missing.append(g["players"][u])
        if missing:
            return "این‌ها اول ربات را در پیوی استارت کنند : " + "، ".join(missing)
        g["alive"] = set(players)
        await bot.send_message(chat, fun.frame("🎭 بازی شروع شد", f"تعداد مافیا : {fa(sum(1 for r in roles if r == 'mafia'))}\n"
                                               "نقش‌ها در پیوی ربات فرستاده شد ."))
        await mf_night(bot, chat, g)
        return None

    async def mf_night(bot, chat, g):
        g["stage"], g["seq"] = "night", g["seq"] + 1
        g["acts"] = {"kill": {}, "save": None, "check": False}
        alive = mf_alive(g)
        await bot.send_message(chat, fun.frame("🌙 شب", "شهر خواب است . مافیا ، دکتر و کارآگاه در پیوی ربات کارشان را انجام دهند .\n"
                                               f"⏱ {fa(MF_NIGHT)} ثانیه"))
        for u in alive:
            role = g["roles"][u]
            try:
                if role == "mafia":
                    await bot.send_message(u, "🔪 شهروندی که امشب حذف می‌شود را انتخاب کن :",
                                           reply_markup=pick_kb(chat, "k", [x for x in alive if g["roles"][x] != "mafia"], g))
                elif role == "doctor":
                    await bot.send_message(u, "💉 امشب چه کسی را نجات بدهی؟", reply_markup=pick_kb(chat, "p", alive, g))
                elif role == "detective":
                    await bot.send_message(u, "🕵️ چه کسی را بررسی کنم؟",
                                           reply_markup=pick_kb(chat, "d", [x for x in alive if x != u], g))
            except TelegramAPIError:
                pass
        asyncio.create_task(mf_timer(bot, chat, g["seq"], MF_NIGHT, mf_resolve_night))

    async def mf_timer(bot, chat, seq, secs, fn):
        await asyncio.sleep(secs)
        g = GAME2.get(chat)
        if g and g.get("kind") == "mf" and g["seq"] == seq:
            await fn(bot, chat, g)

    def mf_all_acted(g):
        alive = g["alive"]
        mafia = [u for u in alive if g["roles"][u] == "mafia"]
        doctor = [u for u in alive if g["roles"][u] == "doctor"]
        detective = [u for u in alive if g["roles"][u] == "detective"]
        acts = g["acts"]
        return (len(acts["kill"]) >= len(mafia) and (not doctor or acts["save"] is not None)
                and (not detective or acts["check"]))

    async def mf_resolve_night(bot, chat, g):
        if g.get("stage") != "night":
            return
        g["stage"] = "resolving"
        kills = Counter(g["acts"]["kill"].values())
        victim = None
        if kills:
            top = max(kills.values())
            victim = random.choice([u for u, v in kills.items() if v == top])
        if victim is None:
            text = "🌅 صبح شد . شب آرامی بود ، کسی حذف نشد ."
        elif g["acts"]["save"] == victim:
            text = "🌅 صبح شد . مافیا کسی را هدف گرفت ولی دکتر نجاتش داد !"
        else:
            g["alive"].discard(victim)
            text = (f"🌅 صبح شد . {who(victim, g['players'][victim])} شب گذشته حذف شد .\n"
                    f"نقشش : {ROLE_NAME[g['roles'][victim]]}")
        await bot.send_message(chat, fun.frame("🌅 صبح", text))
        if not await mf_check_end(bot, chat, g):
            await mf_day(bot, chat, g)

    async def mf_day(bot, chat, g):
        g["stage"], g["seq"], g["votes"] = "day", g["seq"] + 1, {}
        alive = mf_alive(g)
        rows = [[btn(g["players"][u], f"mf:v:{chat}:{u}", BLUE) for u in alive[i:i + 2]]
                for i in range(0, len(alive), 2)]
        await bot.send_message(chat, fun.frame("☀️ روز", "بحث کنید و به یک نفر رأی بدهید . هر کس بیشترین رأی را بیاورد حذف می‌شود .\n"
                                               f"⏱ {fa(MF_DAY)} ثانیه"), reply_markup=kb(rows))
        asyncio.create_task(mf_timer(bot, chat, g["seq"], MF_DAY, mf_tally))

    async def mf_tally(bot, chat, g):
        if g.get("stage") != "day":
            return
        g["stage"] = "tally"
        counts = Counter(g["votes"].values())
        if not counts:
            text = "کسی رأی نداد . امروز کسی حذف نشد ."
        else:
            top = max(counts.values())
            tops = [u for u, v in counts.items() if v == top]
            if len(tops) > 1:
                text = "رأی‌ها مساوی شد . امروز کسی حذف نشد ."
            else:
                victim = tops[0]
                g["alive"].discard(victim)
                text = (f"🗳 {who(victim, g['players'][victim])} با {fa(top)} رأی حذف شد .\n"
                        f"نقشش : {ROLE_NAME[g['roles'][victim]]}")
        await bot.send_message(chat, fun.frame("🗳 رأی‌گیری", text))
        if not await mf_check_end(bot, chat, g):
            await mf_night(bot, chat, g)

    async def mf_check_end(bot, chat, g):
        winner = mf_winner(g)
        if winner:
            await mf_end(bot, chat, g, winner)
        return bool(winner)

    async def mf_end(bot, chat, g, winner=None):
        GAME2.pop(chat, None)
        g["stage"] = "over"
        if g.get("roles"):
            reveal = "\n".join(f"• {who(u, n)} : {ROLE_NAME[g['roles'][u]]}" for u, n in g["players"].items())
        else:
            reveal = ""
        if winner:
            title = "🔪 مافیا برد !" if winner == "mafia" else "🏙 شهروندان بردند !"
            for u, n in g["players"].items():
                if (g["roles"][u] == "mafia") == (winner == "mafia"):
                    await award(chat, u, n, 2)
        else:
            title = "⏹ بازی متوقف شد"
        await bot.send_message(chat, fun.frame(title, reveal or "بدون نتیجه ."))

    @router.callback_query(F.data.in_({"mf:join", "mf:start", "mf:stop"}))
    async def mf_lobby_cb(c: CallbackQuery, bot):
        chat = c.message.chat.id
        g = GAME2.get(chat)
        if not g or g.get("kind") != "mf":
            return await c.answer("بازی‌ای در انتظار نیست .", show_alert=True)
        uid = c.from_user.id
        if c.data == "mf:join":
            if g["stage"] != "lobby":
                return await c.answer("بازی شروع شده .", show_alert=True)
            if uid in g["players"]:
                return await c.answer("تو قبلاً وارد شده‌ای .")
            if len(g["players"]) >= 15:
                return await c.answer("ظرفیت بازی پر است .", show_alert=True)
            g["players"][uid] = c.from_user.full_name
            await c.answer("وارد شدی ✅")
            await bot.edit_message_text(mf_lobby_text(g), chat_id=chat, message_id=c.message.message_id,
                                        reply_markup=mf_lobby_markup())
        elif c.data == "mf:start":
            if not await can_manage(bot, chat, uid, g["creator"]):
                return await c.answer("فقط سازنده بازی یا ادمین .", show_alert=True)
            if len(g["players"]) < 5:
                return await c.answer("حداقل ۵ نفر لازم است .", show_alert=True)
            await c.answer()
            problem = await mf_begin(bot, chat, g)
            if problem:
                await bot.send_message(chat, problem)
        else:
            if not await can_manage(bot, chat, uid, g["creator"]):
                return await c.answer("فقط سازنده بازی یا ادمین .", show_alert=True)
            await c.answer()
            await mf_end(bot, chat, g, None)

    @router.callback_query(F.data.regexp(r"^mf:[kpd]:-?\d+:\d+$"))
    async def mf_night_act(c: CallbackQuery, bot):
        _, code, chat_s, target_s = c.data.split(":")
        chat, target, uid = int(chat_s), int(target_s), c.from_user.id
        g = GAME2.get(chat)
        if not g or g.get("kind") != "mf" or g["stage"] != "night" or uid not in g["alive"]:
            return await c.answer("الان نوبت این کار نیست .", show_alert=True)
        need = {"k": "mafia", "p": "doctor", "d": "detective"}[code]
        if g["roles"][uid] != need or target not in g["alive"]:
            return await c.answer("این کار برای تو نیست .", show_alert=True)
        acts = g["acts"]
        if code == "k":
            acts["kill"][uid] = target
            await c.answer("✅ رأی ثبت شد .")
        elif code == "p":
            acts["save"] = target
            await c.answer("✅ تصمیم ثبت شد .")
        else:
            acts["check"] = True
            verdict = "مافیاست ❌" if g["roles"][target] == "mafia" else "شهروند است ✅"
            await c.answer(f"🕵️ {g['players'][target]} {verdict}", show_alert=True)
        if mf_all_acted(g):
            await mf_resolve_night(bot, chat, g)

    @router.callback_query(F.data.regexp(r"^mf:v:-?\d+:\d+$"))
    async def mf_vote(c: CallbackQuery, bot):
        _, _, chat_s, target_s = c.data.split(":")
        chat, target, uid = int(chat_s), int(target_s), c.from_user.id
        g = GAME2.get(chat)
        if (not g or g.get("kind") != "mf" or g["stage"] != "day" or uid not in g["alive"]
                or target not in g["alive"] or uid == target):
            return await c.answer("الان نمی‌توانی رأی بدهی .", show_alert=True)
        g["votes"][uid] = target
        await c.answer(f"رأی تو به {g['players'][target]} ثبت شد .")
        if len(g["votes"]) >= len(g["alive"]):
            await mf_tally(bot, chat, g)

    # ================= وردل فارسی =================
    async def wd_start(bot, chat):
        if busy(chat):
            return await bot.send_message(chat, fun.frame("⚠️ بازی در جریان", "یک بازی دیگر در جریان است ."))
        if not WORDS:
            return await bot.send_message(chat, fun.frame("⚠️ وردل", "فهرست کلمه‌ها خالی است ."))
        g = {"kind": "wd", "word": random.choice(WORDS), "rows": [], "seq": 1}
        GAME2[chat] = g
        await bot.send_message(chat, fun.frame("🔠 وردل فارسی", "کلمه‌ای پنج‌حرفی مخفی است . هرکس حدس بزند و "
                                               "هر حرف را با رنگ می‌بینی :\n🟩 درست و سر جایش\n🟨 در کلمه است ولی جای دیگر\n"
                                               "⬜ در کلمه نیست\n"
                                               f"۶ فرصت داری و بازیکنان با هم . ⏱ {fa(WD_SECS)} ثانیه"))
        asyncio.create_task(wd_timer(bot, chat, g["seq"]))

    async def wd_timer(bot, chat, seq):
        await asyncio.sleep(WD_SECS)
        g = GAME2.get(chat)
        if g and g["kind"] == "wd" and g["seq"] == seq:
            GAME2.pop(chat, None)
            await bot.send_message(chat, fun.frame("⏱ وقت تمام شد", f"کلمه : <b>{g['word']}</b>"))

    def wd_running(m):
        g = GAME2.get(m.chat.id)
        return bool(g and g["kind"] == "wd" and m.text and m.from_user
                    and re.fullmatch(r"[\u0621-\u06CC]{5}", norm(m.text).replace(" ", "")))

    @router.message(group, wd_running)
    async def wd_guess(m: Message):
        g = GAME2[m.chat.id]
        guess = norm(m.text).replace(" ", "")
        colors = wd_score(guess, g["word"])
        g["rows"].append((guess, colors))
        board = "  ".join(f"{WD_SQ[c]} {ch}" for ch, c in zip(guess, colors))
        left = 6 - len(g["rows"])
        if guess == g["word"]:
            GAME2.pop(m.chat.id, None)
            points = 7 - len(g["rows"])
            await award(m.chat.id, m.from_user.id, m.from_user.full_name, points)
            return await m.reply(fun.frame("🏆 درست حدس زدی", f"{who(m.from_user.id, m.from_user.full_name)}\n{board}\n"
                                           f"کلمه : <b>{g['word']}</b>\n• امتیاز +{fa(points)}"))
        if left <= 0:
            GAME2.pop(m.chat.id, None)
            return await m.reply(fun.frame("😵 فرصت‌ها تمام شد", f"کلمه : <b>{g['word']}</b>"))
        await m.reply(f"{board}\nفرصت‌های باقی : {fa(left)}")

    # ================= شروع از گروه و از پنل بازی‌ها =================
    @router.message(group, cmd("اسم فامیل"))
    async def nf_cmd(m: Message, bot):
        await nf_start(bot, m.chat.id, m.from_user.id)

    @router.message(group, cmd("مافیا"))
    async def mf_cmd(m: Message, bot):
        await mf_open(bot, m.chat.id, m.from_user.id, m.from_user.full_name)

    @router.message(group, cmd("وردل", "وردل فارسی"))
    async def wd_cmd(m: Message, bot):
        await wd_start(bot, m.chat.id)

    @router.message(group, cmd("پایان"))
    async def stop_any(m: Message, bot):
        """Stops whichever full game runs here (admins and the game's creator only)."""
        g = GAME2.get(m.chat.id)
        if not g or not await can_manage(bot, m.chat.id, m.from_user.id, g.get("creator")):
            return
        if g["kind"] == "nf":
            await nf_finish(bot, m.chat.id)
        elif g["kind"] == "mf":
            await mf_end(bot, m.chat.id, g, None)
        else:
            GAME2.pop(m.chat.id, None)
            await bot.send_message(m.chat.id, fun.frame("⏹ وردل", "متوقف شد ."))

    @router.callback_query(F.data.startswith("g2:"))
    async def panel(c: CallbackQuery, bot):
        await c.answer()
        chat = c.message.chat.id
        kind = c.data.split(":", 1)[1]
        if kind == "nf":
            await nf_start(bot, chat)
        elif kind == "mf":
            await mf_open(bot, chat, c.from_user.id, c.from_user.full_name)
        elif kind == "wd":
            await wd_start(bot, chat)

    return router
