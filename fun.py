"""D4RK Team - date card, weather panel (Open-Meteo, no key), game panel and points."""
import asyncio, random, re, time
from datetime import datetime

import aiohttp
from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

import flair
import rich
from rich import details, p, table
from ui import BLUE, GREEN, RED, btn, cmd, fa, kb, norm, who

DIGITS = {ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")} | {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
WEEK = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]
MONTHS = ["", "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
CITIES = ["تهران", "مشهد", "اصفهان", "شیراز", "تبریز", "لندن", "دبی", "سیبری", "قطب شمال", "کره شمالی"]
# places that are not cities: the nearest real city or settlement is used
PLACES = {"سیبری": "Novosibirsk", "قطب شمال": "Longyearbyen", "کره شمالی": "Pyongyang"}
WEATHER = {0: "صاف ☀️", 1: "کمی ابری 🌤", 2: "نیمه ابری ⛅", 3: "ابری ☁️", 45: "مه 🌫", 48: "مه یخ‌زده 🌫",
           51: "نم‌نم باران 🌦", 53: "نم‌نم باران 🌦", 55: "نم‌نم سنگین 🌧", 61: "باران خفیف 🌦",
           63: "باران 🌧", 65: "باران شدید 🌧", 71: "برف خفیف 🌨", 73: "برف ❄️", 75: "برف سنگین ❄️",
           80: "رگبار 🌦", 81: "رگبار 🌧", 82: "رگبار شدید ⛈", 95: "رعد و برق ⛈", 96: "رعد و برق با تگرگ ⛈",
           99: "طوفان تگرگ ⛈"}
WORDS = ["کتاب", "تلگرام", "گیتار", "باران", "خورشید", "کامپیوتر", "دوستان", "بازار", "شکلات", "آسمان",
         "پنجره", "انار", "فوتبال", "دریا", "کوهستان", "موسیقی", "زمستان", "جنگل", "فیلسوف", "معماری"]
SENTENCES = ["زندگی یعنی حرکت کردن", "ربات مدیریت گروه را تمیز نگه می‌دارد", "امروز هوا خیلی خوب است",
             "کتاب خواندن ذهن را تیز می‌کند", "سریع و دقیق تایپ کن", "دوست خوب در سختی شناخته می‌شود"]
WORDS += ["ستاره", "پرنده", "جادو", "زمین", "معلم", "قلعه", "ساحل", "مهربان", "دانشگاه", "پرتقال",
          "هواپیما", "شطرنج", "یخچال", "بختک", "اسب‌سوار", "کاغذ", "مداد", "تابستان", "باغبان", "صندوق"]
SENTENCES += ["امروز بهترین روز برای شروع دوباره است", "دوست واقعی کسی است که تو را بی‌قید دوست دارد",
              "هر چیزی که ارزشمند است نیاز به صبر دارد", "کتاب خوب مثل دوست خوب است و همیشه کمک می‌کند",
              "بدون تمرین هیچ مهارتی به دست نمی‌آید", "صبح زود بیدار شو و روزت را با لبخند شروع کن"]
RIDDLES = [
    ("پا دارم ولی راه نمی‌روم ، رو خودم چیز می‌گذارم . من چیستم؟", ["میز"]),
    ("هرچه بیشتر از من برداری بزرگ‌تر می‌شوم . من چیستم؟", ["گودال", "حفره"]),
    ("هرچه بیشتر مرا ببینی ، کمتر می‌بینی . من چیستم؟", ["تاریکی"]),
    ("زبان دارم ولی حرف نمی‌زنم . من چیستم؟", ["کفش"]),
    ("کلاه دارم ولی سر ندارم . من چیستم؟", ["قارچ"]),
    ("عقربه دارم ولی زنده نیستم ، صدا دارم ولی حرف نمی‌زنم . من چیستم؟", ["ساعت"]),
]
TRIVIA = [
    ("پایتخت ژاپن کدام شهر است؟", ["توکیو"]), ("بزرگ‌ترین سیاره منظومه شمسی کدام است؟", ["مشتری"]),
    ("شاهنامه را چه کسی سروده است؟", ["فردوسی"]), ("سریع‌ترین جانور خشکی کدام است؟", ["یوزپلنگ", "یوزپلنگ آسیایی"]),
    ("بلندترین قله ایران کدام است؟", ["دماوند"]), ("ایران چند استان دارد؟", ["۳۱", "31", "سی‌ویک"]),
    ("فلزی که در دمای اتاق مایع است؟", ["جیوه"]), ("آب در سطح دریا در چند درجه سانتی‌گراد می‌جوشد؟", ["۱۰۰", "100"]),
    ("نماد شیمیایی طلا چیست؟", ["au"]), ("سیاره سرخ کدام است؟", ["مریخ"]),
    ("بزرگ‌ترین اقیانوس جهان کدام است؟", ["آرام", "اقیانوس آرام", "آرامش"]),
    ("رنگ حاصل از ترکیب آبی و زرد چیست؟", ["سبز"]), ("واحد نیرو در سیستم SI چیست؟", ["نیوتون", "نیوتن"]),
    ("زبان رسمی برزیل کدام است؟", ["پرتغالی"]), ("شش‌ضلعی چند ضلع دارد؟", ["۶", "6", "شش"]),
    ("یک بزرگسال معمولاً چند دندان دارد؟", ["۳۲", "32", "سی و دو"]),
    ("نزدیک‌ترین ستاره به زمین کدام است؟", ["خورشید"]), ("پرجمعیت‌ترین شهر ایران کدام است؟", ["تهران"]),
]
def role_of(cfg, uid, owner_id):
    if uid == owner_id:
        return "owner"
    if uid in (cfg.get("vip") or []):
        return "vip"
    if uid in (cfg.get("mods") or []):
        return "mod"
    return "user"


def frame(title, body):
    return f"━━•── <b>{title}</b> ──•━━\n{body}"


def body_of(text):
    return text.split("\n", 1)[1] if "\n" in text else text


BOLD = {ord(str(i)): chr(0x1D7CE + i) for i in range(10)}    # 𝟏𝟐
DOUBLE = {ord(str(i)): chr(0x1D7D8 + i) for i in range(10)}  # 𝟙𝟚
MONO = {ord(str(i)): chr(0x1D7F6 + i) for i in range(10)}    # 𝟷𝟸
FA_DIGITS = {ord(str(i)): chr(0x6F0 + i) for i in range(10)}  # ۱۲
CLOCK_FONTS = ["فارسی", "بولد", "دوتایی", "کد"]
CLOCK_MAPS = [FA_DIGITS, BOLD, DOUBLE, MONO]
GAMES = {}   # chat id -> the game that is running now (one per group)
GAME_NAMES = {"math": "🧮 ریاضی سریع", "word": "🔤 حدس کلمه", "num": "🔢 حدس عدد", "type": "⌨️ تایپ سریع",
              "riddle": "🧩 معما", "trivia": "❓ مسابقه دانش", "react": "⚡ واکنش سریع",
              "chain": "🔗 زنجیره کلمه"}


def setup(core):
    router = Router()
    group = F.chat.type.in_({"group", "supergroup"})

    async def enabled(chat_id):
        return (await core.xget(chat_id)).get("games", True)

    async def clock_font():
        try:
            rows = await core.db.run("SELECT v FROM tf_settings WHERE k='clock_font'")
            return int(rows[0][0]) if rows else 0
        except Exception:
            return 0

    async def date_card(chat_id):
        now = datetime.now(core.TEHRAN)
        y, mo, d = core.jalali(now)
        font = (await core.xget(chat_id)).get("clock_font", await clock_font())
        clock = now.strftime("%H:%M").translate(CLOCK_MAPS[font])
        return (p("📅 تاریخ و ساعت امروز")
                + table(["مورد", "مقدار"], [
                    ["شمسی", f"{WEEK[now.weekday()]} {fa(d)} {MONTHS[mo]} {fa(y)}"],
                    ["میلادی", fa(now.strftime("%Y/%m/%d"))],
                    ["ساعت (تهران)", clock]]))

    def weather_panel():
        rows = [[btn(c, f"fun:w:{c}", BLUE) for c in CITIES[i:i + 3]] for i in range(0, len(CITIES), 3)]
        text = (p("🌦 آب و هوای شهرها")
                + p("برای دیدن آب و هوا بنویس : <code>آب و هوا تهران</code>", "یا یکی از شهرهای زیر را بزن :"))
        return text, kb(rows)

    def wwo_to_wmo(code):
        """wttr.in uses its own weather codes; map them onto the WMO codes the WEATHER table uses."""
        code = int(code)
        if code == 113: return 0
        if code == 116: return 2
        if code in (119, 122): return 3
        if code in (143, 248, 260): return 45
        if code in (200, 386, 389, 392, 395): return 95
        if 323 <= code <= 338 or code in (179, 227, 230, 368, 371): return 75 if code >= 329 else 73
        if 176 <= code <= 185 or 263 <= code <= 284 or 293 <= code <= 320 or 350 <= code <= 377: return 61
        return 2

    async def fetch_open_meteo(s, lat, lon):
        base = {"latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 3,
                "daily": "weather_code,temperature_2m_max,temperature_2m_min"}
        async with s.get("https://api.open-meteo.com/v1/forecast", params={
                **base, "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                                   "wind_speed_10m,weather_code"}) as r:
            data = await r.json(content_type=None)
        if "current" not in data or "daily" not in data:
            raise ValueError(f"open-meteo: {data.get('reason', 'no current')}")
        return data["current"], data["daily"]

    async def fetch_wttr(s, query):
        """Second source, no key needed: wttr.in accepts a city name or «lat,lon»."""
        async with s.get(f"https://wttr.in/{query}", params={"format": "j1"}) as r:
            data = await r.json(content_type=None)
        cc = data["current_condition"][0]
        now = {"temperature_2m": float(cc["temp_C"]), "apparent_temperature": float(cc["FeelsLikeC"]),
               "relative_humidity_2m": int(cc["humidity"]), "wind_speed_10m": float(cc["windspeedKmph"]),
               "weather_code": wwo_to_wmo(cc["weatherCode"])}
        days = data["weather"][:3]
        daily = {"time": [d["date"] for d in days],
                 "weather_code": [wwo_to_wmo(d["hourly"][4]["weatherCode"]) for d in days],
                 "temperature_2m_min": [float(d["mintempC"]) for d in days],
                 "temperature_2m_max": [float(d["maxtempC"]) for d in days]}
        return now, daily

    async def weather_body(city):
        lookup = PLACES.get(city, city)
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as s:
                places = []
                try:
                    async with s.get("https://geocoding-api.open-meteo.com/v1/search",
                                     params={"name": lookup, "count": 1, "language": "fa"}) as r:
                        places = (await r.json(content_type=None)).get("results") or []
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
                    places = []
                if not places:  # geocoding down or no match: let wttr.in look the name up itself
                    try:
                        now, daily = await fetch_wttr(s, lookup.replace(" ", "+"))
                    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, IndexError, TypeError):
                        return None
                else:
                    lat, lon = places[0]["latitude"], places[0]["longitude"]
                    try:
                        now, daily = await fetch_open_meteo(s, lat, lon)
                    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, TypeError) as e:
                        core.log.warning("weather: open-meteo failed (%s), trying wttr.in", e)
                        try:
                            now, daily = await fetch_wttr(s, f"{lat},{lon}")
                        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, IndexError, TypeError) as e2:
                            core.log.warning("weather: wttr.in failed too (%s)", e2)
                            return "error"
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            return "error"
        humidity = "—" if now["relative_humidity_2m"] is None else fa(f"{now['relative_humidity_2m']}٪")
        days = [[fa(day), WEATHER.get(code, "—"), f"{fa(round(lo))}° / {fa(round(hi))}°"]
                for day, code, lo, hi in zip(daily["time"], daily["weather_code"],
                                             daily["temperature_2m_min"], daily["temperature_2m_max"])]
        return (p(f"━━•── <b>آب و هوای {city}</b> ──•━━")
                + table(["مورد", "وضعیت"], [
                    ["الان", WEATHER.get(now["weather_code"], "—")],
                    ["دما", f"{fa(round(now['temperature_2m']))}° ( حس {fa(round(now['apparent_temperature']))}° )"],
                    ["رطوبت", humidity],
                    ["باد", f"{fa(round(now['wind_speed_10m']))} کیلومتر در ساعت"]])
                + details("سه روز آینده 🗓", table(["روز", "وضعیت", "کمینه / بیشینه"], days), True))

    def new_game(kind):
        if kind == "math":
            a, b, c = random.randint(2, 19), random.randint(2, 19), random.randint(2, 9)
            pick = random.choice(["mul", "sq", "mix"])
            if pick == "mul":
                ans, expr = (a + b) * c, f"({fa(a)} + {fa(b)}) × {fa(c)}"
            elif pick == "sq":
                n = random.randint(11, 30)
                ans, expr = n * n, f"{fa(n)}²"
            else:
                x, y = random.randint(6, 19), random.randint(2, 9)
                ans, expr = x * y + a, f"{fa(x)} × {fa(y)} + {fa(a)}"
            return {"ans": str(ans), "secs": 30, "hint": None,
                    "text": f"🧮 <b>ریاضی پیشرفته</b>\nجواب درست را اول بنویس :\n<code>{expr} = ?</code>"}
        if kind == "word":
            word = random.choice(WORDS)
            if random.random() < 0.5:
                letters = list(word)
                for _ in range(10):
                    random.shuffle(letters)
                    if "".join(letters) != word:
                        break
                shown, head = " ".join(letters), "🔀 <b>کلمه بهم ریخته</b>\nحروف را مرتب کن و کلمه را بنویس :"
            else:
                shown = " ".join([word[0]] + ["_"] * (len(word) - 1))
                head = f"🔤 <b>حدس کلمه</b>\nکلمه‌ای با {fa(len(word))} حرف :"
            return {"ans": word, "secs": 60, "text": f"{head}\n<code>{shown}</code>",
                    "hint": f"💡 راهنما : کلمه با «{word[0]}» شروع می‌شود و {fa(len(word))} حرف دارد ."}
        if kind == "num":
            secret = random.randint(1, 100)
            return {"ans": str(secret), "secs": 120, "tries": 7,
                    "text": "🔢 <b>حدس عدد</b>\nیک عدد بین ۱ تا ۱۰۰ فکر کردم . هفت فرصت داری .\n"
                            "بنویس ، می‌گویم بالاتر یا پایین‌تر و نزدیک یا دور .",
                    "hint": f"💡 راهنما : عدد {'زوج' if secret % 2 == 0 else 'فرد'} است ."}
        if kind == "riddle":
            question, answers = random.choice(RIDDLES)
            return {"ans": answers[0], "accept": answers, "secs": 75,
                    "text": f"🧩 <b>معما</b>\n{question}",
                    "hint": f"💡 راهنما : جواب با «{answers[0][0]}» شروع می‌شود ."}
        if kind == "trivia":
            question, answers = random.choice(TRIVIA)
            return {"ans": answers[0], "accept": answers, "secs": 40,
                    "text": f"❓ <b>مسابقه دانش</b>\n{question}",
                    "hint": f"💡 راهنما : جواب {fa(len(answers[0]))} حرف دارد ."}
        if kind == "chain":
            return {"ans": "", "secs": 120, "need": None, "used": set(), "hint": None,
                    "text": "🔗 <b>زنجیره کلمه</b>\nهر نفر یک کلمه بگوید . کلمه بعدی باید با آخرین حرف کلمه قبلی شروع شود ."}
        if kind == "react":
            return {"ans": "بزن", "secs": 15, "delay": random.randint(3, 6), "hint": None,
                    "text": "⚡ <b>واکنش سریع</b>\nآماده باش ! بعد از چند ثانیه کلمه می‌آید و اولین نفری که آن را بنویسد برنده است ."}
        sentence = random.choice(SENTENCES)
        return {"ans": sentence, "secs": 60, "hint": f"💡 راهنما : جمله با «{sentence.split()[0]}» شروع می‌شود .",
                "text": f"⌨️ <b>تایپ سریع</b>\nاین جمله را اول و دقیق تایپ کن :\n<code>{sentence}</code>"}

    async def tag(m):
        return who(m.from_user.id, m.from_user.full_name)

    async def crown(m):
        cfg = await core.xget(m.chat.id)
        return flair.pick(role_of(cfg, m.from_user.id, core.OWNER_ID), "win")

    async def start_game(bot, chat_id, kind):
        if not await enabled(chat_id):
            return await bot.send_message(chat_id, "بازی‌ها توسط مدیر گروه خاموش شده‌اند .")
        if chat_id in GAMES:
            return await bot.send_message(chat_id, "یک بازی در جریان است . صبر کن تمام شود .")
        game = new_game(kind) | {"kind": kind, "bot": bot, "chat": chat_id, "started": time.time()}
        GAMES[chat_id] = game
        await bot.send_message(chat_id, frame(GAME_NAMES[kind], body_of(game["text"]) +
                                               f"\n⏱ {fa(game['secs'])} ثانیه فرصت داری ."))

        async def hint_later():
            await asyncio.sleep(game["secs"] / 2)
            if GAMES.get(chat_id) is game and game.get("hint"):
                await bot.send_message(chat_id, game["hint"])

        async def expire():
            await asyncio.sleep(game["secs"] + game.get("delay", 0))
            if GAMES.get(chat_id) is game:
                GAMES.pop(chat_id, None)
                if kind == "chain":
                    note = "⏱ زمان زنجیره کلمه تمام شد ."
                elif kind == "react":
                    note = "⏱ کسی به موقع جواب نداد ."
                else:
                    note = f"⏱ وقت تمام شد ! جواب درست : <b>{game['ans']}</b>"
                await bot.send_message(chat_id, note)
        async def go_later():
            await asyncio.sleep(game["delay"])
            if GAMES.get(chat_id) is game:
                game["go"], game["started"] = True, time.time()
                await bot.send_message(chat_id, frame("⚡ الان!", "اولین نفری که بنویسد : <code>بزن</code>"))

        if kind == "react":
            asyncio.create_task(go_later())
        asyncio.create_task(hint_later())
        asyncio.create_task(expire())

    async def points_body(chat_id):
        today = datetime.now(core.TEHRAN).strftime("%Y-%m-%d")
        rows = await core.db.run("SELECT MAX(name), SUM(n), user_id FROM daystats WHERE chat_id=? AND day=? "
                                 "AND key='gamept' GROUP BY user_id ORDER BY SUM(n) DESC LIMIT 10", chat_id, today)
        return (p("🏆 امتیاز بازی امروز")
                + (table(["کاربر", "امتیاز"], [[who(u, n), fa(s)] for n, s, u in rows])
                   if rows else p("هنوز امتیازی ثبت نشده .")))

    # ---- opening commands ----
    @router.message(group, cmd("تاریخ", "تاریخ امروز", "ساعت"))
    async def date(m: Message):
        await rich.send(m.bot, m.chat.id, await date_card(m.chat.id), None, m.message_id)

    @router.message(group, cmd("آب و هوا"))
    async def weather_menu(m: Message):
        text, markup = weather_panel()
        await rich.send(m.bot, m.chat.id, text, markup, m.message_id)

    @router.message(group, cmd("بازی ها"))
    async def games_menu(m: Message):
        rows = [[btn(GAME_NAMES["math"], "fun:g:math", GREEN), btn(GAME_NAMES["word"], "fun:g:word", GREEN)],
                [btn(GAME_NAMES["num"], "fun:g:num", GREEN), btn(GAME_NAMES["type"], "fun:g:type", GREEN)],
                [btn(GAME_NAMES["riddle"], "fun:g:riddle", GREEN)],
                [btn(GAME_NAMES["trivia"], "fun:g:trivia", GREEN), btn(GAME_NAMES["react"], "fun:g:react", GREEN)],
                [btn(GAME_NAMES["chain"], "fun:g:chain", GREEN)],
                [btn("🔤 اسم فامیل", "g2:nf", GREEN), btn("🔠 وردل فارسی", "g2:wd", GREEN)],
                [btn("🎭 مافیای کامل", "g2:mf", GREEN)],
                [btn("🎲 جرئت یا حقیقت", "fun:tf", GREEN)],
                [btn("👥 جرئت یا حقیقت گروهی", "mp:lobby", GREEN)],
                [btn("🏆 امتیاز امروز", "fun:pts", BLUE)]]
        await rich.send(m.bot, m.chat.id, p("🎮 <b>بازی‌ها</b>", "یکی را انتخاب کن . برنده هر بازی یک امتیاز می‌گیرد ."),
                        kb(rows), m.message_id)

    @router.message(group, lambda m: re.match(r"^(?:اب و هوا|هوا) (.{2,40})$", norm(m.text)))
    async def weather(m: Message):
        city = re.match(r"^(?:اب و هوا|هوا) (.{2,40})$", norm(m.text)).group(1).strip()
        body = await weather_body(city)
        if body is None:
            return  # unknown place: stay quiet in the group
        if body == "error":
            return await m.reply("سرویس آب و هوا الان جواب نداد . بعداً دوباره امتحان کن .")
        await rich.send(m.bot, m.chat.id, body, None, m.message_id)

    @router.message(group, cmd("امتیاز امروز"))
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
        if game["kind"] == "chain":
            if " " in text or not text or (game["need"] and not text.startswith(game["need"])):
                return
            if text in game["used"]:
                return await m.reply("این کلمه قبلاً گفته شده . یکی دیگر بگو .")
            game["used"].add(text)
            game["need"] = text[-1]
            await core.count(m.chat.id, "gamept", m.from_user.id, m.from_user.full_name)
            return await m.reply(frame("🔗 زنجیره", f"{await tag(m)} ✅\nکلمه بعدی باید با «{game['need']}» شروع شود ."))
        if game["kind"] == "react":
            if not game.get("go") or text != "بزن":
                return
            GAMES.pop(m.chat.id, None)
            ms = int((time.time() - game["started"]) * 1000)
            points = 2 if ms < 1000 else 1
            await core.count(m.chat.id, "gamept", m.from_user.id, m.from_user.full_name, points)
            return await m.reply(frame("⚡ اول رسید", f"{await tag(m)}\n{await crown(m)}\n"
                                       f"زمان واکنش : <b>{fa(ms)}</b> میلی‌ثانیه\n• امتیاز +{fa(points)}"))
        if game["kind"] == "num":
            if not text.isdigit():
                return
            guess, secret = int(text), int(game["ans"])
            if guess != secret:
                game["tries"] -= 1
                if game["tries"] <= 0:
                    GAMES.pop(m.chat.id, None)
                    return await m.reply(f"😵 فرصت‌ها تمام شد ! عدد درست : <b>{fa(secret)}</b>")
                diff = abs(guess - secret)
                side = "بالاتر ⬆️" if guess < secret else "پایین‌تر ⬇️"
                heat = "🔥 خیلی نزدیک" if diff <= 3 else "🌡 نزدیک" if diff <= 10 else "❄️ دور"
                return await m.reply(f"{side} • {heat} • فرصت باقی‌مانده : {fa(game['tries'])}")
        elif text.lower() not in [a.lower() for a in game.get("accept", [game["ans"]])]:
            return
        GAMES.pop(m.chat.id, None)
        points = 2 if time.time() - game["started"] < game["secs"] / 2 else 1
        await core.count(m.chat.id, "gamept", m.from_user.id, m.from_user.full_name, points)
        await m.reply(frame("🏆 برنده", f"{await tag(m)}\n{await crown(m)}\n"
                            f"پاسخ : <b>{game['ans']}</b>\n• امتیاز +{fa(points)}"))

    return router
