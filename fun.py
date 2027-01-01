"""D4RK Team - date card, weather panel (Open-Meteo, no key), game panel and points."""
import asyncio, random, re
from datetime import datetime

import aiohttp
from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

import rich
from rich import details, p, table
from ui import BLUE, GREEN, RED, btn, fa, kb, who

DIGITS = {ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")} | {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
WEEK = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]
MONTHS = ["", "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
CITIES = ["تهران", "مشهد", "اصفهان", "شیراز", "تبریز", "کرج", "لندن", "دبی"]
WEATHER = {0: "صاف ☀️", 1: "کمی ابری 🌤", 2: "نیمه ابری ⛅", 3: "ابری ☁️", 45: "مه 🌫", 48: "مه یخ‌زده 🌫",
           51: "نم‌نم باران 🌦", 53: "نم‌نم باران 🌦", 55: "نم‌نم سنگین 🌧", 61: "باران خفیف 🌦",
           63: "باران 🌧", 65: "باران شدید 🌧", 71: "برف خفیف 🌨", 73: "برف ❄️", 75: "برف سنگین ❄️",
           80: "رگبار 🌦", 81: "رگبار 🌧", 82: "رگبار شدید ⛈", 95: "رعد و برق ⛈", 96: "رعد و برق با تگرگ ⛈",
           99: "طوفان تگرگ ⛈"}
WORDS = ["کتاب", "تلگرام", "گیتار", "باران", "خورشید", "کامپیوتر", "دوستان", "بازار", "شکلات", "آسمان",
         "پنجره", "انار", "فوتبال", "دریا", "کوهستان", "موسیقی", "زمستان", "جنگل", "فیلسوف", "معماری"]
SENTENCES = ["زندگی یعنی حرکت کردن", "ربات مدیریت گروه را تمیز نگه می‌دارد", "امروز هوا خیلی خوب است",
             "کتاب خواندن ذهن را تیز می‌کند", "سریع و دقیق تایپ کن", "دوست خوب در سختی شناخته می‌شود"]
GAMES = {}   # chat id -> the game that is running now (one per group)
GAME_NAMES = {"math": "🧮 ریاضی سریع", "word": "🔤 حدس کلمه", "num": "🔢 حدس عدد", "type": "⌨️ تایپ سریع"}


def setup(core):
    router = Router()
    group = F.chat.type.in_({"group", "supergroup"})

    async def enabled(chat_id):
        return (await core.xget(chat_id)).get("games", True)

    def date_card():
        now = datetime.now(core.TEHRAN)
        y, mo, d = core.jalali(now)
        return (p("📅 تاریخ و ساعت امروز")
                + table(["مورد", "مقدار"], [
                    ["شمسی", f"{WEEK[now.weekday()]} {fa(d)} {MONTHS[mo]} {fa(y)}"],
                    ["میلادی", fa(now.strftime("%Y/%m/%d"))],
                    ["ساعت (تهران)", fa(now.strftime("%H:%M"))]]))

    def weather_panel():
        rows = [[btn(c, f"fun:w:{c}", BLUE) for c in CITIES[i:i + 3]] for i in range(0, len(CITIES), 3)]
        text = (p("🌦 آب و هوای شهرها")
                + p("برای دیدن آب و هوا بنویس : <code>آب و هوا تهران</code>", "یا یکی از شهرهای زیر را بزن :"))
        return text, kb(rows)

    async def weather_body(city):
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as s:
                async with s.get("https://geocoding-api.open-meteo.com/v1/search",
                                 params={"name": city, "count": 1, "language": "fa"}) as r:
                    places = (await r.json()).get("results") or []
                if not places:
                    return None
                place = places[0]
                async with s.get("https://api.open-meteo.com/v1/forecast", params={
                        "latitude": place["latitude"], "longitude": place["longitude"], "timezone": "auto",
                        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code",
                        "daily": "weather_code,temperature_2m_max,temperature_2m_min", "forecast_days": 3}) as r:
                    data = await r.json()
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError):
            return "error"
        now, daily = data["current"], data["daily"]
        days = [[fa(day), WEATHER.get(code, "—"), f"{fa(round(lo))}° / {fa(round(hi))}°"]
                for day, code, lo, hi in zip(daily["time"], daily["weather_code"],
                                             daily["temperature_2m_min"], daily["temperature_2m_max"])]
        return (p(f"━━•── آب و هوای {place.get('name', city)} ──•━━")
                + table(["مورد", "وضعیت"], [
                    ["الان", WEATHER.get(now["weather_code"], "—")],
                    ["دما", f"{fa(round(now['temperature_2m']))}° ( حس {fa(round(now['apparent_temperature']))}° )"],
                    ["رطوبت", fa(f"{now['relative_humidity_2m']}٪")],
                    ["باد", f"{fa(round(now['wind_speed_10m']))} کیلومتر در ساعت"]])
                + details("سه روز آینده 🗓", table(["روز", "وضعیت", "کمینه / بیشینه"], days), True))

    def new_game(kind):
        if kind == "math":
            a, b = random.randint(10, 99), random.randint(2, 19)
            op = random.choice(["+", "-", "×"])
            ans = a + b if op == "+" else a - b if op == "-" else a * b
            return {"ans": str(ans), "secs": 45, "text": f"🧮 <b>ریاضی سریع</b>\nجواب درست را اول بنویس :\n"
                                                           f"<code>{fa(a)} {op} {fa(b)} = ?</code>"}
        if kind == "word":
            word = random.choice(WORDS)
            mask = " ".join([word[0]] + ["_"] * (len(word) - 1))
            return {"ans": word, "secs": 90, "text": f"🔤 <b>حدس کلمه</b>\nکلمه‌ای با {fa(len(word))} حرف :\n"
                                                      f"<code>{mask}</code>\nاولین نفری که درست بنویسد برنده است ."}
        if kind == "num":
            secret = random.randint(1, 100)
            return {"ans": str(secret), "secs": 120, "text": "🔢 <b>حدس عدد</b>\nیک عدد بین ۱ تا ۱۰۰ فکر کردم .\n"
                                                              "عدد بنویس ، من می‌گویم بالاتر یا پایین‌تر ."}
        sentence = random.choice(SENTENCES)
        return {"ans": sentence, "secs": 60, "text": f"⌨️ <b>تایپ سریع</b>\nاین جمله را اول و دقیق تایپ کن :\n"
                                                      f"<code>{sentence}</code>"}

    async def start_game(bot, chat_id, kind):
        if not await enabled(chat_id):
            return await bot.send_message(chat_id, "بازی‌ها توسط مدیر گروه خاموش شده‌اند .")
        if chat_id in GAMES:
            return await bot.send_message(chat_id, "یک بازی در جریان است . صبر کن تمام شود .")
        game = new_game(kind) | {"kind": kind, "bot": bot, "chat": chat_id}
        GAMES[chat_id] = game
        await bot.send_message(chat_id, game["text"] + f"\n⏱ {fa(game['secs'])} ثانیه فرصت داری .")

        async def expire():
            await asyncio.sleep(game["secs"])
            if GAMES.get(chat_id) is game:
                GAMES.pop(chat_id, None)
                await bot.send_message(chat_id, f"⏱ وقت تمام شد ! جواب درست : <b>{game['ans']}</b>")
        asyncio.create_task(expire())

    async def points_body(chat_id):
        today = datetime.now(core.TEHRAN).strftime("%Y-%m-%d")
        rows = await core.db.run("SELECT MAX(name), SUM(n), user_id FROM daystats WHERE chat_id=? AND day=? "
                                 "AND key='gamept' GROUP BY user_id ORDER BY SUM(n) DESC LIMIT 10", chat_id, today)
        return (p("🏆 امتیاز بازی امروز")
                + (table(["کاربر", "امتیاز"], [[who(u, n), fa(s)] for n, s, u in rows])
                   if rows else p("هنوز امتیازی ثبت نشده .")))

    # ---- opening commands ----
    @router.message(group, F.text.in_({"تاریخ", "تاریخ امروز", "ساعت"}))
    async def date(m: Message):
        await rich.send(m.bot, m.chat.id, date_card(), None, m.message_id)

    @router.message(group, F.text == "آب و هوا")
    async def weather_menu(m: Message):
        text, markup = weather_panel()
        await rich.send(m.bot, m.chat.id, text, markup, m.message_id)

    @router.message(group, F.text == "بازی ها")
    async def games_menu(m: Message):
        rows = [[btn(GAME_NAMES["math"], "fun:g:math", GREEN), btn(GAME_NAMES["word"], "fun:g:word", GREEN)],
                [btn(GAME_NAMES["num"], "fun:g:num", GREEN), btn(GAME_NAMES["type"], "fun:g:type", GREEN)],
                [btn("🎲 جرئت یا حقیقت", "fun:tf", GREEN)],
                [btn("👥 جرئت یا حقیقت گروهی", "mp:lobby", GREEN)],
                [btn("🏆 امتیاز امروز", "fun:pts", BLUE)]]
        await rich.send(m.bot, m.chat.id, p("🎮 <b>بازی‌ها</b>", "یکی را انتخاب کن . برنده هر بازی یک امتیاز می‌گیرد ."),
                        kb(rows), m.message_id)

    @router.message(group, lambda m: re.match(r"^(?:آب و هوا|هوا) (.{2,40})$", m.text or ""))
    async def weather(m: Message):
        city = re.match(r"^(?:آب و هوا|هوا) (.{2,40})$", m.text).group(1).strip()
        body = await weather_body(city)
        if body is None:
            return  # unknown place: stay quiet in the group
        if body == "error":
            return await m.reply("سرویس آب و هوا الان جواب نداد . بعداً دوباره امتحان کن .")
        await rich.send(m.bot, m.chat.id, body, None, m.message_id)

    @router.message(group, F.text == "امتیاز امروز")
    async def points(m: Message):
        await rich.send(m.bot, m.chat.id, await points_body(m.chat.id), None, m.message_id)

    # ---- panel buttons ----
    @router.callback_query(F.data.startswith("fun:"))
    async def panel(c: CallbackQuery, bot):
        _, kind, arg = (c.data.split(":", 2) + [""])[:3]
        chat_id = c.message.chat.id
        await c.answer()
        if kind == "w":
            body = await weather_body(arg)
            if body in (None, "error"):
                return await bot.send_message(chat_id, "آب و هوای این شهر پیدا نشد .")
            await rich.send(bot, chat_id, body)
        elif kind == "g":
            await start_game(bot, chat_id, arg)
        elif kind == "tf":
            adult = (await core.xget(chat_id)).get("adult", False)
            rows = [[btn("🟢 حقیقت عادی", "tf:t:n", GREEN), btn("🔴 جرئت عادی", "tf:d:n", GREEN)]]
            if adult:
                rows.append([btn("🔞 حقیقت ۱۸+", "tf:t:a", RED), btn("🔞 جرئت ۱۸+", "tf:d:a", RED)])
            await bot.send_message(chat_id, "🎲 <b>جرئت یا حقیقت</b>\nیکی را انتخاب کن .", reply_markup=kb(rows))
        elif kind == "pts":
            await rich.send(bot, chat_id, await points_body(chat_id))

    # ---- answers to a running game ----
    @router.message(group, lambda m: m.chat.id in GAMES and bool(m.text) and m.from_user is not None)
    async def answer(m: Message):
        game = GAMES.get(m.chat.id)
        if not game:
            return
        text = " ".join(m.text.translate(DIGITS).split())
        if game["kind"] == "num":
            if not text.isdigit():
                return
            if int(text) != int(game["ans"]):
                return await m.reply("بالاتر ⬆️" if int(text) < int(game["ans"]) else "پایین‌تر ⬇️")
        elif text != game["ans"]:
            return
        GAMES.pop(m.chat.id, None)
        await core.count(m.chat.id, "gamept", m.from_user.id, m.from_user.full_name)
        await m.reply(f"🏆 {who(m.from_user.id, m.from_user.full_name)} برنده شد !\n"
                      f"پاسخ : <b>{game['ans']}</b>\n• امتیاز +۱")

    return router
