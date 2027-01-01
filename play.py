"""D4RK Team - truth or dare (normal and 18+), service status, and the owner's pages for them."""
import asyncio, html, random, re, time

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, Message

import flair
import rich
from rich import p, table
import ui
from ui import BLUE, CLOCK_FONT_NAMES, GREEN, RED, btn, cmd, fa, kb, who

START = time.time()  # when this process started (Render wakes the service, the counter restarts)
TRUTH = {
    "n": ["بزرگ‌ترین ترسی که داری چیست؟", "آخرین بار کی دروغ گفتی و درباره چه چیزی بود؟",
          "عجیب‌ترین غذایی که دوست داری چیست؟", "آخرین چیزی که بی‌اجازه از یخچال خوردی چی بود؟",
          "اگر یک روز کامل نامرئی باشی کجا می‌روی؟", "به کدام عضو این گروه بیشتر اعتماد داری و چرا؟",
          "بدترین عادتی که داری چیست؟", "کدام فیلم را چندبار دیدی و هنوز دوستش داری؟",
          "اگر یک سال فقط یک نوع غذا بخوری کدام را انتخاب می‌کنی؟", "تا حالا در مدرسه یا دانشگاه تقلب کرده‌ای؟",
          "اولین چیزی که امروز صبح به آن فکر کردی چه بود؟", "اگر میلیاردر شوی اولین کاری که می‌کنی چیست؟",
          "کدام استعداد عجیب را داری که کسی نمی‌داند؟", "آخرین بار کی گریه کردی؟",
          "اگر بتوانی یک چیز را از زندگی‌ات حذف کنی چیست؟", "خجالت‌آورترین لحظه‌ات در یک مهمانی چه بود؟",
          "اگر به گذشته بروی کدام تصمیم را عوض می‌کنی؟", "چه چیزی تو را در ظاهر یک آدم خوشش می‌آید؟",
          "بدترین لقبی که تا حالا گرفته‌ای چیست؟", "اگر فقط یک آهنگ می‌توانستی گوش دهی کدام بود؟",
          "چه چیزی هست که همه فکر می‌کنند تو بلدی ولی بلد نیستی؟", "آخرین پیامی که پاک کردی چه بود؟",
          "دوست داری امسال چه کاری بکنی که تا حالا نکرده‌ای؟", "اگر یک اسم دیگر داشتی کدام بود؟"],
    "a": ["بزرگ‌ترین راز عاشقانه‌ات چیست؟ (فقط اگر دوست داری بگویی)", "کدام ویژگی در یک آدم برایت جذاب‌ترین است؟",
          "اولین بار که عاشق شدی کی بود و چه حسی داشتی؟", "بدترین قراری که رفته‌ای چه بود؟",
          "اگر همین الان یک نفر از این گروه به تو پیام خصوصی بدهد، فکر می‌کنی کی باشد؟",
          "کدام بخش از ظاهر یا شخصیت خودت را بیشتر دوست داری؟",
          "تا حالا کسی را از دور دوست داشته‌ای بدون اینکه بفهمد؟", "سخت‌ترین کاری که برای عشق کرده‌ای چیست؟",
          "اگر قرار بود یک هفته با یکی از اعضای گروه سفر کنی، کی را انتخاب می‌کردی؟",
          "بزرگ‌ترین اشتباهت در رابطه‌ها چه بوده؟", "چه چیزی در یک رابطه برایت غیرقابل قبول است؟",
          "آخرین بار که کسی را تا حد اشک خندانده‌ای کی بود؟", "اگر قلبت را روی یک آهنگ بگذاری کدام است؟",
          "کدام حرف را هیچ‌وقت به کسی نگفته‌ای؟", "اگر امشب فقط یک پیام بفرستی به چه کسی می‌فرستی؟"],
}
DARE = {
    "n": ["یک شعر یا جمله قشنگ را با صدای بلند در ویس بخوان.",
          "تا ۵ دقیقه فقط با ایموجی پیام بفرست.", "یک استیکر خنده‌دار برای آخرین نفری که پیام داده بفرست.",
          "عکس آخرین چیزی که خوردی را بفرست.", "یک جمله انگلیسی بنویس و معنی‌اش را به فارسی بگو.",
          "اسم خودت را با لهجه‌ای که بلدی در ویس بگو.", "یک لطیفه تعریف کن و بگو کی یادت داده.",
          "نام مستعار یکی از اعضای گروه را بگو و دلیلش را توضیح بده.",
          "یک بار بدون اینکه کسی بفهمد از جایت بلند شو و بنشین.",
          "یک کلمه را انتخاب کن و بقیه باید تا آخر روز جایگزین آن را در گفتگو بگویند.",
          "قدیمی‌ترین عکس گوشی‌ات را بفرست (فقط اگر خوب است).", "سه کار عجیب که امروز کردی را بنویس.",
          "برای آخرین نفری که پیام داده یک تعریف خوب بنویس.", "یک ویس ۱۰ ثانیه‌ای با صدای خیلی آهسته بفرست.",
          "تا یک ساعت اسم همه را با لقب جدید صدا بزن.", "یک شماره از گوشی‌ات که دوست داری اشتباهی بگیری را بنویس.",
          "یک کار خانگی که از آن متنفری را روی ویس شرح بده.", "از آخرین کتاب یا فیلمی که دیدی یک نقد یک‌خطی بنویس.",
          "یک قول بده که تا امشب انجامش می‌دهی و بعد بگو چیست.", "با صدای رباتیک یک جمله بگو و ویس بفرست.",
          "اسم سه نفر از گروه را به ترتیب محبوبیت بنویس.", "یک دعوت به یک بازی جدید در گروه بفرست."],
    "a": ["به یکی از اعضای گروه یک پیام محترمانه و دوستانه بفرست.",
          "یک ویس ۱۰ ثانیه‌ای با صدای شیطنت‌آمیز بفرست.", "یک تعریف از ظاهر یکی از اعضای گروه بنویس (مودبانه).",
          "یک شعر عاشقانه کوتاه بنویس و برای کسی که دوست داری بفرست.",
          "تا ۱۰ دقیقه فقط با یک نفر از گروه در خصوصی حرف بزن و بعد بگو چه شد.",
          "یک عکس از دکوری که دوست داری در خانه‌ات باشد بفرست.",
          "یک عشق کمدی‌ترین تجربه‌ات را تعریف کن.",
          "یک حرف بزن که باعث شود همه بگویند «اوه!»", "دربارهٔ اولین بوسه‌ات فقط یک جمله بگو.",
          "یک دوست‌داشتنی‌ترین ایموجی‌ات را برای کسی که آخر گفتگو بودی بفرست."],
}

TRUTH["n"] += [
    "اولین شغلی که دوست داشتی وقتی کوچک بودی چه بود؟", "کدام خاطره کودکی هنوز برایت شیرین است؟",
    "اگر یک مهارت را یک شبه یاد بگیری کدام را انتخاب می‌کنی؟", "بیشترین پولی که یک‌جا خرج کرده‌ای چه بود؟",
    "کدام برنامه یا اپلیکیشن را بیشتر از همه باز می‌کنی؟", "اگر بتوانی با یک شخصیت تاریخی شام بخوری کی است؟",
    "آخرین بار کی از خودت تعجب کردی؟", "عادت عجیبی که موقع خواب داری چیست؟",
    "اگر یک کار قانونی می‌توانستی بی‌دردسر انجام دهی چه بود؟", "بدترین پیشنهاد شغلی که رد کردی چه بود؟",
    "کدام جای دنیا را دوست داری بروی و هنوز نرفته‌ای؟", "چه چیزی باعث می‌شود بیشتر از همه عصبانی شوی؟",
    "اگر یک روز کامل فقط با یک کلمه حرف بزنی کدام کلمه را انتخاب می‌کنی؟", "تا حالا کسی را بدون دلیل دوست نداشته‌ای؟",
    "بزرگ‌ترین موفقیتی که داشتی چه بود و کسی فهمید؟", "کدام صدا یا بوی روزهای کودکی را به یاد می‌آوری؟",
    "اگر قرار بود یک نفر دیگر از این گروه را کاملاً بشناسی کی بود؟", "عجیب‌ترین جایی که خوابیده‌ای کجا بوده؟",
    "اگر امروز آخرین روز زندگی‌ات بود کجا می‌رفتی؟", "کدام شب بیشترین خنده را کرده‌ای؟",
]
TRUTH["a"] += [
    "اگر یک نفر از این گروه فقط یک ساعت به تو وقت بدهد، دوست داری کی باشد؟",
    "بزرگ‌ترین دروغی که برای جلب توجه گفته‌ای چه بود؟", "کدام یک از دوستانت را بیشتر به خاطر شوخ‌طبعی‌اش دوست داری؟",
    "اگر یک ویژگی را از دوست‌داشتنی‌ترین آدم زندگی‌ات کپی کنی کدام است؟", "چه چیزی باعث می‌شود قلبت تند بزند؟",
    "بزرگ‌ترین رؤیای عاشقانه‌ات چیست؟", "آخرین بار که یک نفر را واقعاً دلتنگ شدی کی بود؟",
    "اگر یک نفر امشب برایت شعر بفرستد دوست داری چه شعری باشد؟", "کدام رنگ و کدام عطر را با کسی پیوند می‌زنی؟",
    "در یک رابطه خوب چه کاری برایت از همه مهم‌تر است؟", "کدام صحنه عاشقانه فیلم‌ها را دوست داری واقعی شود؟",
    "اگر بتوانی یک قرار اتفاقی را دوباره تجربه کنی کدام بود؟",
]
DARE["n"] += [
    "یک داستان کوتاه سه‌جمله‌ای بنویس که در آن یک گربه قهرمان است.", "با صدای یک گوینده تلویزیون خبر امروز را بخوان.",
    "یک جمله بامزه از خودت بساز و در گروه بنویس.", "نام یکی از اعضای گروه را با هر حرفی که دوست داری دوباره بنویس.",
    "عکس آخرین چیزی که زیر دستت است را بفرست (فقط اگر امن است).", "یک کار خوب برای یکی از اعضای گروه پیشنهاد بده.",
    "یک آهنگ را فقط با ضرب‌آهنگ دهانت تقلید کن و ویس بفرست.", "یک جمله را وارونه بنویس و بقیه را حدس بزنند.",
    "تا آخر این بازی فقط سوال بپرس و جواب نده.", "یک ایموجی را انتخاب کن و تا ده دقیقه فقط همان را بفرست.",
    "یک شعر دو بیتی بساز و در گروه بخوان.", "یک کار بامزه که امروز در خانه کرده‌ای تعریف کن.",
    "یک جمله دربارهٔ آب‌وهوای امروز شهرت بنویس و با لهجه‌ای متفاوت در ویس بخوان.", "یک تبریک دلنشین برای یک نفر در گروه بنویس.",
    "اگر ممکن است یک عکس از منظره پنجره‌ات بفرست.", "یک راز کوچک و بی‌ضرر درباره خودت بگو.",
]
DARE["a"] += [
    "یک پیام عاشقانه کوتاه و محترمانه برای یکی از اعضای گروه بنویس.", "یک ویس ۱۰ ثانیه‌ای با صدای آرام و دلنشین بفرست.",
    "یک تعریف صادقانه از کیفیت یا مهربانی یکی از اعضای گروه بنویس.", "یک شعر عاشقانه کوتاه بنویس و بگو برای چه کسی است.",
    "یک سلام خیلی رسمی و بامزه به کل گروه بده.", "یک عکس از چیزی که امروز تو را خوشحال کرد بفرست.",
    "یک خاطره خنده‌دار از یک قرار بد تعریف کن.", "یک جمله شیطنت‌آمیز و بی‌ضرر بنویس و بگو به کدام عضو گروه می‌گویی.",
]

TRUTH["n"] += [
    "تا حالا کسی را به خاطر یک دروغ کوچک لو دادی؟", "بدترین کاری که در مدرسه یا دانشگاه کردی و هیچ‌کس نفهمید چه بود؟",
    "آخرین بار که بی‌دلیل به کسی بد گفتی کی بود؟", "اگر بتوانی یک نفر از این گروه را بی‌سروصدا بی‌خبر کنی کی است؟",
    "چه کسی در این گروه بیشتر از همه تو را عصبانی می‌کند؟", "کدام پیام را در این گروه دوست داشتی ولی جواب ندادی؟",
    "بیشترین زمانی که در یک روز کامل بی‌حوصله بوده‌ای کی بود؟", "کدام کار را هر روز انجام می‌دهی ولی از آن متنفری؟",
    "اگر یک هفته فقط با یک نفر از گروه هم‌اتاق باشی کی را انتخاب می‌کنی؟", "تا حالا از گوشی کسی بی‌اجازه عکس گرفته‌ای؟",
    "اگر از امروز به بعد فقط یک کار را مجبور باشی بکنی کدام است؟", "بدترین تصمیمی که امسال گرفتی چه بود؟",
    "آخرین بار که به خاطر کسی گریه کردی کی بود؟", "اگر بتوانی یک عادت بد یکی از اعضای گروه را ببری، کدام است؟",
    "چه چیزی تو را در مهمانی‌ها بیشتر از همه معذب می‌کند؟", "کدام فیلم یا سریال را وانمود کرده‌ای دیده‌ای؟",
    "اگر امشب یک پیام به کسی بفرستی بدون اینکه بفهمد از طرف کیست، به چه کسی می‌فرستی؟",
    "از بین همه رنگ‌ها، کدام را همیشه از دیگران پنهان کرده‌ای چون دوستش داری؟",
]
TRUTH["a"] += [
    "کدام یک از اعضای این گروه را بیشتر از همه دوست داری به سینما ببری و چرا؟",
    "اگر یک نفر از گروه امشب تو را به یک شام شیک دعوت کند و بگوید از قبل هیچ چیزی نگو، چه می‌کنی؟",
    "بزرگ‌ترین بوسه‌ای که یادت است چه حسی داشت؟ (فقط اگر دوست داری بگویی)",
    "آخرین بار که یک نفر برایت ناز کرد و تو بی‌صبرانه منتظر بودی کی بود؟",
    "اگر فقط بتوانی یک ویژگی از طرف مقابلت را تغییر دهی، کدام را تغییر می‌دهی؟",
    "چه چیزی در یک نفر تو را فوراً جذب می‌کند: چشم، خنده، صدا یا حرف زدن؟",
    "کدام یک از اعضای این گروه بیشترین احتمال را دارد که اولین کسی باشد که تو را دوست بدارد؟",
    "اگر بتوانی یک قرار عاشقانه را در یکی از شهرهای دنیا تجربه کنی، کجا و با چه کسی؟",
    "اولین چیزی که در یک نفر نگاه می‌کنی چیست؟", "بزرگ‌ترین عشقی که در زندگی‌ات داشتی چه بود؟",
    "اگر کسی بگوید تو عاشق او هستی و تو اصلاً نمی‌دانی، چه واکنشی نشان می‌دهی؟",
]
DARE["n"] += [
    "یک ویس ۵ ثانیه‌ای بفرست و فقط بگو «من مال خودم نیستم» با صدای خیلی جدی.",
    "پیام آخر یک نفر از گروه را کپی کن و بگو چرا این پیام را انتخاب کردی.",
    "یک سوال بپرس که اگر کسی از تو بپرسد جوابش دشوار باشد و بعد جواب بده.",
    "برای ۱۰ دقیقه فقط با حروف بزرگ پیام بنویس.", "یک شعر خنده‌دار برای کل گروه بنویس و بخوان.",
    "اسم خودت را با صدای کارتون‌ها در ویس بگو.", "با استفاده از سه ایموجی یک داستان کوتاه بساز و بفرست.",
    "یک نفر از گروه را انتخاب کن و یک سوال بپرس که فقط او جواب بدهد.",
    "یک چیز که امروز در خانه دیدی را به شکل یک شعر توصیف کن.",
    "اگر بتوانی یک قانون جدید برای این گروه بگذاری چیست؟ و بگو چرا.",
]
DARE["a"] += [
    "یک ویس ۱۰ ثانیه‌ای با صدای خیلی آرام و عاشقانه بفرست و بگو برای کدام عضو گروه است.",
    "یک پیام کوتاه و شیطنت‌آمیز برای یکی از اعضای گروه بنویس (محترمانه و بدون بی‌احترامی).",
    "یک قرار عاشقانه خیالی با یکی از اعضای گروه طراحی کن و جزئیاتش را تعریف کن.",
    "یک ویس بفرست که در آن یک راز کوچک درباره یک عشق قدیمی‌ات می‌گویی (بدون اسم).",
    "اگر امشب یک نفر از این گروه تو را به یک رقص دعوت کند، چه پاسخی می‌دهی؟ جواب را در ویس بگو.",
    "یک شعر شیطنت‌آمیز و محترمانه برای کسی که دوستش داری بنویس و بفرست.",
    "یک تعریف از لبخند یکی از اعضای گروه بنویس و بگو چرا قشنگ است.",
    "یک جمله عاشقانه بنویس که بتوانی بدون خجالت بخوانی، و بگو برای چه کسی است.",
]
ADD = {}  # owner id -> (kind, level) waiting for the next text


LOBBY = {}  # chat id -> group game waiting for players
MP = {}     # chat id -> group game that is running
LAST = []   # (chat id, question) of the latest asked questions, for the owner to check


def remember(chat_id, text):
    LAST.append((chat_id, text))
    del LAST[:-10]


def setup(core):
    router = Router()
    group = F.chat.type.in_({"group", "supergroup"})
    private = F.chat.type == "private"
    ready = False

    async def ensure():
        nonlocal ready
        if not ready:
            await core.db.run("CREATE TABLE IF NOT EXISTS tf_questions(id INTEGER PRIMARY KEY AUTOINCREMENT, "
                              "kind TEXT, level TEXT, text TEXT)")
            await core.db.run("CREATE TABLE IF NOT EXISTS tf_settings(k TEXT PRIMARY KEY, v TEXT)")
            ready = True

    async def custom(kind, level):
        await ensure()
        rows = await core.db.run("SELECT text FROM tf_questions WHERE kind=? AND level=?", kind, level)
        return [r[0] for r in rows]

    DEFAULTS = {"max_players": 10, "rounds": 3, "turn_secs": 60, "clock_font": 0}

    async def setting(key):
        await ensure()
        rows = await core.db.run("SELECT v FROM tf_settings WHERE k=?", key)
        return int(rows[0][0]) if rows else DEFAULTS[key]

    async def set_setting(key, value):
        await ensure()
        await core.db.run("INSERT INTO tf_settings(k, v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                          key, str(value))

    async def pool(kind, level, chat_id=None):
        return (TRUTH if kind == "t" else DARE)[level] + await custom(kind, level)

    async def draw(kind, level, chat_id):
        """A random usable question: blank or letterless entries (e.g. owner typos) are skipped."""
        items = []
        for q in await pool(kind, level, chat_id):
            q = (q or "").strip()
            if re.search(r"[A-Za-z\u0600-\u06FF]{2}", q):
                items.append(q)
        return random.choice(items) if items else None

    def question_html(user, kind, question):
        label = "حقیقت" if kind == "t" else "جرئت"
        return f"🎲 {who(user.id, user.full_name)} ، {label} :\n{html.escape(question, quote=False)}"

    GKEYS = {"tf_max": "max_players", "tf_rounds": "rounds", "tf_secs": "turn_secs", "tf_font": "clock_font"}

    async def gsetting(chat_id, key):
        """This group's value if its admin set one, otherwise the bot owner's default."""
        cfg = await core.xget(chat_id)
        if key in cfg:
            return cfg[key]
        return await setting(GKEYS[key])

    async def adult_on(chat_id):
        return (await core.xget(chat_id)).get("adult", False)

    def menu(adult):
        rows = [[btn("🟢 حقیقت عادی", "tf:t:n", GREEN), btn("🔴 جرئت عادی", "tf:d:n", GREEN)]]
        if adult:
            rows.append([btn("🔞 حقیقت ۱۸+", "tf:t:a", RED), btn("🔞 جرئت ۱۸+", "tf:d:a", RED)])
        return kb(rows)

    # ---------- group game ----------
    @router.message(group, cmd("جرئت حقیقت", "حقیقت یا جرئت", "جرئت یا حقیقت"))
    async def start(m: Message):
        adult = await adult_on(m.chat.id)
        hint = "یکی را انتخاب کن . سوال به نفری می‌رسد که دکمه را زده ."
        await m.answer(f"🎲 <b>جرئت یا حقیقت</b>\n{hint}", reply_markup=menu(adult))

    # ---------- single player: one question at a time, with next and end buttons ----------
    SOLO = {}  # (chat id, user id) -> {"kind", "level", "count"}

    def solo_kb(uid, kind, level):
        return kb([[btn("✅ پاسخ دادم ، سوال بعد", f"tf1:next:{uid}:{kind}:{level}", GREEN)],
                   [btn("⏹ پایان دادن", f"tf1:end:{uid}", RED)]])

    @router.callback_query(F.data.startswith("tf:"))
    async def ask(c: CallbackQuery):
        _, kind, level = c.data.split(":")
        chat_id, uid = c.message.chat.id, c.from_user.id
        if level == "a" and not await adult_on(chat_id):
            return await c.answer("محتوای ۱۸+ در این گروه خاموش است .", show_alert=True)
        question = await draw(kind, level, chat_id)
        if question is None:
            return await c.answer("سوالی برای این بخش پیدا نشد .", show_alert=True)
        remember(chat_id, question)
        SOLO[chat_id, uid] = {"kind": kind, "level": level, "count": 0}
        await c.answer()
        await c.message.answer(question_html(c.from_user, kind, question), reply_markup=solo_kb(uid, kind, level))

    @router.callback_query(F.data.startswith("tf1:"))
    async def solo(c: CallbackQuery):
        parts = c.data.split(":")
        action, owner = parts[1], int(parts[2])
        chat_id = c.message.chat.id
        if c.from_user.id != owner:
            return await c.answer("این بازی مال کس دیگری است .", show_alert=True)
        state = SOLO.get((chat_id, owner))
        if action == "end":
            SOLO.pop((chat_id, owner), None)
            done = state["count"] if state else 0
            await c.answer()
            return await c.message.edit_text(ui.notice("⏹", "بازی تمام شد", [
                ("👤 بازیکن", who(owner, c.from_user.full_name)),
                ("✅ سوال‌های پاسخ داده‌شده", fa(done)),
            ]))
        kind, level = parts[3], parts[4]
        if level == "a" and not await adult_on(chat_id):
            return await c.answer("محتوای ۱۸+ در این گروه خاموش است .", show_alert=True)
        question = await draw(kind, level, chat_id)
        if question is None:
            return await c.answer("سوالی برای این بخش پیدا نشد .", show_alert=True)
        remember(chat_id, question)
        if state is None:
            state = {"kind": kind, "level": level, "count": 0}
            SOLO[chat_id, owner] = state
        state["count"] += 1
        await c.answer()
        await c.message.edit_reply_markup(reply_markup=None)
        await c.message.answer(question_html(c.from_user, kind, question), reply_markup=solo_kb(owner, kind, level))

    @router.message(group, F.text.regexp(r"^(۱۸\+|18\+) (فعال|غیرفعال)$").as_("match"))
    async def adult_toggle(m: Message, match):
        if not await core.is_admin(m.bot, m.chat.id, m.from_user.id):
            return
        on = match[2] == "فعال"
        await core.xput(m.chat.id, "adult", on)
        await m.reply("✅ محتوای ۱۸+ " + ("روشن شد ." if on else "خاموش شد ."))

    # ---------- status ----------
    @router.message(F.chat.type.in_({"group", "supergroup", "private"}), cmd("وضعیت ربات", "ربات"))
    async def status(m: Message):
        cfg = await core.xget(m.chat.id) if m.chat.type != "private" else {}
        if m.from_user.id == core.OWNER_ID:
            role = "owner"
        elif m.from_user.id in (cfg.get("mods") or []):
            role = "mod"
        elif m.from_user.id in (cfg.get("vip") or []):
            role = "vip"
        else:
            role = "user"
        if m.text == "ربات":  # everyone gets a greeting that fits their rank
            return await m.reply(flair.pick(role, "hello"))
        if role != "owner":  # the status report is for the owner only
            return
        await m.answer(f"{flair.pick(role, 'status')}\n{uptime_text()}")

    def uptime_text():
        secs = int(time.time() - START)
        d, rest = divmod(secs, 86400)
        h, rest = divmod(rest, 3600)
        mi = rest // 60
        return (f"🟢 ربات بیدار و فعال است .\n"
                f"• مدت از آخرین بیداری : {fa(d)} روز و {fa(h)} ساعت و {fa(mi)} دقیقه")

    # ---------- owner pages ----------
    def owner(c):
        return c.from_user.id == core.OWNER_ID

    async def tf_page():
        rows = []
        names = {("t", "n"): "حقیقت عادی", ("d", "n"): "جرئت عادی", ("t", "a"): "حقیقت ۱۸+", ("d", "a"): "جرئت ۱۸+"}
        for (kind, level), name in names.items():
            built_in = len((TRUTH if kind == "t" else DARE)[level])
            rows.append([name, fa(built_in), fa(len(await custom(kind, level)))])
        body = (p("🎲 <b>جرئت یا حقیقت</b>")
                + table(["بخش", "سوال اصلی", "اضافه‌شده"], rows)
                + p("برای افزودن سوال یکی از دکمه‌ها را بزن . می‌توانی چند خط یا یک فایل .txt بفرستی ، "
                    "هر خط یک سوال . «پایان» یعنی تمام و «لغو» یعنی انصراف ."))
        mx, rounds, secs = await setting("max_players"), await setting("rounds"), await setting("turn_secs")

        def choice(label, key, value, options):
            return ([[btn(f"• {label} : {fa(value)}", "noop", BLUE)]]
                    + [[btn(f"{'✓ ' if v == value else ''}{fa(v)}", f"o:tf:set:{key}:{v}",
                            GREEN if v == value else RED) for v in options]])

        font_rows = []

        markup = kb([[btn("➕ حقیقت عادی", "o:tf:add:t:n", GREEN), btn("➕ جرئت عادی", "o:tf:add:d:n", GREEN)],
                     [btn("➕ حقیقت ۱۸+", "o:tf:add:t:a", GREEN), btn("➕ جرئت ۱۸+", "o:tf:add:d:a", GREEN)],
                     [btn("🗑 حذف آخرین سوال اضافه‌شده", "o:tf:undo", RED)],
                     [btn("🕘 آخرین سوال‌ها", "o:tf:last", BLUE)]]
                    + choice("بازیکن حداکثر", "max_players", mx, (5, 10, 15))
                    + choice("تعداد دور", "rounds", rounds, (1, 3, 5))
                    + choice("زمان هر نوبت ( ثانیه )", "turn_secs", secs, (30, 60, 90))
                    + font_rows
                    + [[btn("→ بازگشت", "o:home", None)]])
        return body, markup

    @router.callback_query(F.data.startswith("o:tf"), owner)
    async def tf_owner(c: CallbackQuery):
        parts = c.data.split(":")
        if len(parts) == 5 and parts[2] == "set":
            await set_setting(parts[3], int(parts[4]))
            await c.answer("ذخیره شد .")
            body, markup = await tf_page()
            return await rich.edit(c, body, markup)
        if c.data == "o:tf:last":
            await c.answer()
            lines = "\n".join(f"• {t}" for _, t in LAST[-10:]) or "هنوز سوالی پرسیده نشده ."
            return await rich.edit(c, p("🕘 <b>آخرین سوال‌ها</b>") + p(lines),
                                   kb([[btn("→ بازگشت", "o:tf", None)]]))
        if len(parts) == 5 and parts[2] == "add":
            ADD[c.from_user.id] = (parts[3], parts[4])
            await c.answer()
            return await c.message.answer("متن سوال را بفرست . برای انصراف بنویس «لغو» .")
        if c.data == "o:tf:undo":
            await ensure()
            await core.db.run("DELETE FROM tf_questions WHERE id = (SELECT MAX(id) FROM tf_questions)")
            await c.answer("آخرین سوال اضافه‌شده حذف شد .", show_alert=True)
        else:
            await c.answer()
        body, markup = await tf_page()
        await rich.edit(c, body, markup)

    async def save_questions(kind, level, text):
        """One question per line; numbers like "3." are dropped; duplicates and empty lines are skipped."""
        await ensure()
        known = set(r[0] for r in await core.db.run(
            "SELECT text FROM tf_questions WHERE kind=? AND level=?", kind, level))
        known |= set((TRUTH if kind == "t" else DARE)[level])
        added = skipped = 0
        for line in text.splitlines():
            q = " ".join(re.sub(r"^\s*\d+[\).\-]\s*", "", line).split())
            if not q or len(q) > 400:
                skipped += bool(q)
                continue
            if q in known:
                skipped += 1
                continue
            await core.db.run("INSERT INTO tf_questions(kind, level, text) VALUES(?,?,?)", kind, level, q)
            known.add(q)
            added += 1
        return added, skipped

    def saved_text(added, skipped):
        return (f"✅ {fa(added)} سوال ذخیره شد .\n• تکراری یا نامعتبر : {fa(skipped)}\n"
                "برای ادامه بفرست ، برای بستن «پایان» بزن .")

    @router.message(private, lambda m: m.from_user is not None and m.from_user.id in ADD and bool(m.text))
    async def tf_add_text(m: Message):
        if m.from_user.id != core.OWNER_ID:
            return
        text = m.text.strip()
        if text == "لغو":
            ADD.pop(m.from_user.id, None)
            return await m.answer("انصراف ✗")
        if text == "پایان":
            ADD.pop(m.from_user.id, None)
            return await m.answer("✅ تمام شد .")
        kind, level = ADD[m.from_user.id]
        added, skipped = await save_questions(kind, level, m.text)
        await m.answer(saved_text(added, skipped))

    @router.message(private, lambda m: m.from_user is not None and m.from_user.id in ADD and m.document is not None)
    async def tf_add_file(m: Message, bot: Bot):
        if m.from_user.id != core.OWNER_ID:
            return
        if m.document.file_size and m.document.file_size > 1_000_000:
            return await m.answer("فایل بزرگ‌تر از ۱ مگابایت است .")
        file = await bot.get_file(m.document.file_id)
        data = await bot.download_file(file.file_path)
        kind, level = ADD[m.from_user.id]
        added, skipped = await save_questions(kind, level, data.read().decode("utf-8", "ignore"))
        await m.answer(saved_text(added, skipped))

    @router.callback_query(F.data == "o:svc", owner)
    async def svc_owner(c: CallbackQuery):
        await c.answer()
        await ensure()
        rows = await core.db.run("SELECT COUNT(*) FROM tf_questions")
        body = (p("⚙️ <b>سرویس و بازی‌ها</b>") + p(uptime_text())
                + table(["مورد", "مقدار"], [["سوال‌های اضافه‌شده", fa(rows[0][0])],
                                            ["ثبت در گروه", "با دستور «وضعیت ربات»"]]))
        await rich.edit(c, body, kb([[btn("🔄 بروزرسانی", "o:svc", None)], [btn("→ بازگشت", "o:home", None)]]))

    # ---------- group game: several players, turns, tags ----------
    def lobby_markup():
        return kb([[btn("✋ ورود", "mp:join", GREEN)],
                   [btn("⚙️ تنظیمات بازی", "mp:settings", BLUE)],
                   [btn("▶️ شروع بازی", "mp:start", GREEN), btn("⏹ پایان", "mp:stop", RED)]])

    def lobby_text(lob):
        names = "\n".join(f"• {who(u, n)}" for u, n in lob["players"].items()) or "هنوز کسی وارد نشده"
        return ("🎲 <b>جرئت یا حقیقت گروهی</b>\nبرای ورود دکمه «ورود» را بزن . حداقل دو نفر لازم است .\n"
                f"👥 بازیکنان ( {fa(len(lob['players']))} از {fa(lob['max'])} ) :\n{names}")

    async def can_manage(bot, chat_id, uid, creator=None):
        return uid in (creator, core.OWNER_ID) or await core.is_admin(bot, chat_id, uid)

    async def open_lobby(bot, chat_id, uid):
        if chat_id in MP or chat_id in LOBBY:
            return await bot.send_message(chat_id, "یک بازی گروهی در جریان است .")
        lob = {"creator": uid, "players": {}, "max": await gsetting(chat_id, "tf_max"), "msg": None, "view": "lobby"}
        LOBBY[chat_id] = lob
        msg = await bot.send_message(chat_id, lobby_text(lob), reply_markup=lobby_markup())
        lob["msg"] = msg.message_id

    async def stop_game(bot, chat_id):
        LOBBY.pop(chat_id, None)
        if MP.pop(chat_id, None):
            await bot.send_message(chat_id, "⏹ بازی گروهی متوقف شد .")

    async def next_turn(bot, chat_id):
        g = MP.get(chat_id)
        if not g:
            return
        uid, name = g["players"][g["idx"]]
        g["turn"] += 1
        g["current"], g["stage"] = uid, "choose"
        g["secs"], g["rounds"] = await gsetting(chat_id, "tf_secs"), await gsetting(chat_id, "tf_rounds")
        rows = [[btn("🟢 حقیقت عادی", "mp:c:t:n", GREEN), btn("🔴 جرئت عادی", "mp:c:d:n", GREEN)]]
        if g["adult"]:
            rows.append([btn("🔞 حقیقت ۱۸+", "mp:c:t:a", RED), btn("🔞 جرئت ۱۸+", "mp:c:d:a", RED)])
        rows.append([btn("⏭ نفر بعد", "mp:next", BLUE)])
        await bot.send_message(chat_id, f"🎲 نوبت {who(uid, name)} است\n• دور {fa(g['round'])} از {fa(g['rounds'])}\n"
                                        f"⏱ {fa(g['secs'])} ثانیه فرصت داری .", reply_markup=kb(rows))
        asyncio.create_task(turn_timer(bot, chat_id, g["turn"], g["secs"]))

    async def turn_timer(bot, chat_id, tid, secs):
        await asyncio.sleep(secs)
        g = MP.get(chat_id)
        if g and g["turn"] == tid:
            uid, name = g["players"][g["idx"]]
            await bot.send_message(chat_id, f"⏱ {who(uid, name)} وقت نداشت . نوبت رد شد .")
            await advance(bot, chat_id)

    async def advance(bot, chat_id):
        g = MP.get(chat_id)
        if not g:
            return
        g["idx"] += 1
        if g["idx"] >= len(g["players"]):
            g["idx"], g["round"] = 0, g["round"] + 1
        if g["round"] > await gsetting(chat_id, "tf_rounds"):
            MP.pop(chat_id, None)
            return await bot.send_message(chat_id, "🏁 بازی تمام شد ! ممنون که بازی کردید .")
        await next_turn(bot, chat_id)

    @router.message(group, cmd("جرئت حقیقت گروهی", "بازی گروهی"))
    async def lobby_cmd(m: Message, bot: Bot):
        await open_lobby(bot, m.chat.id, m.from_user.id)

    @router.message(group, cmd("پایان بازی"))
    async def stop_cmd(m: Message, bot: Bot):
        if await can_manage(bot, m.chat.id, m.from_user.id):
            await stop_game(bot, m.chat.id)

    async def group_panel(chat_id, section=None):
        """One message, several sections: None is the main list, otherwise one setting's page."""
        cfg = await core.xget(chat_id)
        adult = cfg.get("adult", False)
        mx, rounds = await gsetting(chat_id, "tf_max"), await gsetting(chat_id, "tf_rounds")
        secs = await gsetting(chat_id, "tf_secs")
        head = "🎲 <b>تنظیمات جرئت یا حقیقت این گروه</b>\n"
        if section is None:
            body = head + "یک بخش را انتخاب کن . تغییرات فقط برای همین گروه است ."
            rows = [[btn(f"👥 بازیکن حداکثر : {fa(mx)}", "gt:sec:max", BLUE)],
                    [btn(f"🔁 تعداد دور : {fa(rounds)}", "gt:sec:rounds", BLUE)],
                    [btn(f"⏱ زمان هر نوبت : {fa(secs)} ثانیه", "gt:sec:secs", BLUE)],
                    [btn(f"🔞 ۱۸+ : {'روشن ✓' if adult else 'خاموش ✗'}", "gt:sec:adult", GREEN if adult else RED)],
                    [btn("🔙 برگشت", "gt:back", BLUE)]]
            return body, kb(rows)
        if section == "adult":
            body = head + "۱۸+ : وقتی روشن باشد سوال‌های ۱۸+ هم در بازی می‌آید ."
            rows = [[btn(f"• ۱۸+ : {'روشن ✓' if adult else 'خاموش ✗'}", "gt:adult", GREEN if adult else RED)]]
        else:
            label, key, value, options = {
                "max": ("بازیکن حداکثر", "tf_max", mx, (5, 10, 15)),
                "rounds": ("تعداد دور", "tf_rounds", rounds, (1, 3, 5)),
                "secs": ("زمان هر نوبت ( ثانیه )", "tf_secs", secs, (30, 60, 90)),
            }[section]
            body = head + f"• {label} : {fa(value)}"
            rows = [[btn(f"{'✓ ' if v == value else ''}{fa(v)}", f"gt:set:{key}:{v}:{section}",
                         GREEN if v == value else RED) for v in options]]
        rows.append([btn("🔙 برگشت", "gt:main", BLUE)])
        return body, kb(rows)

    @router.message(group, cmd("حذف"), lambda m: m.reply_to_message is not None)
    async def delete_one(m: Message, bot: Bot):
        """Reply to any message (the bot's own too) with "حذف" to delete just that message."""
        if not await can_manage(bot, m.chat.id, m.from_user.id):
            return
        try:
            await bot.delete_message(m.chat.id, m.reply_to_message.message_id)
        except TelegramAPIError:
            return await m.reply("این پیام را نمی‌توانم حذف کنم ( قدیمی‌تر از ۴۸ ساعت یا بدون دسترسی ) .")
        await m.delete()

    @router.message(group, cmd("تنظیمات جرئت حقیقت"))
    async def group_settings(m: Message, bot: Bot):
        if not await can_manage(bot, m.chat.id, m.from_user.id):
            return
        body, markup = await group_panel(m.chat.id)
        await rich.send(bot, m.chat.id, body, markup, m.message_id)

    @router.callback_query(F.data.startswith("gt:"))
    async def group_cb(c: CallbackQuery, bot: Bot):
        chat = c.message.chat.id
        if not await can_manage(bot, chat, c.from_user.id):
            return await c.answer("فقط ادمین‌های گروه می‌توانند تغییر دهند .", show_alert=True)
        parts = c.data.split(":")
        action, lob = parts[1], LOBBY.get(chat)
        in_lobby = bool(lob) and lob.get("view") == "settings"
        section, note = None, None
        if action == "set":
            await core.xput(chat, parts[2], int(parts[3]))
            section, note = parts[4], "ذخیره شد ."
            if lob:
                lob["max"] = await gsetting(chat, "tf_max")
        elif action == "adult":
            await core.xput(chat, "adult", not (await core.xget(chat)).get("adult", False))
            section, note = "adult", "ذخیره شد ."
        elif action == "sec":
            section = parts[2]
        elif action == "back":
            await c.answer()
            if in_lobby:
                lob["view"] = "lobby"
                return await bot.edit_message_text(lobby_text(lob), chat_id=chat, message_id=lob["msg"],
                                                   reply_markup=lobby_markup())
            return await c.message.edit_text("تنظیمات بسته شد .")
        await c.answer(note)
        body, markup = await group_panel(chat, section)
        await rich.edit(c, body, markup)

    @router.callback_query(F.data == "mp:settings")
    async def lobby_settings(c: CallbackQuery, bot: Bot):
        """Turns the lobby message itself into the settings panel (no extra message)."""
        chat = c.message.chat.id
        lob = LOBBY.get(chat)
        if not lob:
            return await c.answer("بازی‌ای در انتظار بازیکن نیست .", show_alert=True)
        if not await can_manage(bot, chat, c.from_user.id):
            return await c.answer("فقط ادمین‌ها و مالک گروه می‌توانند تغییر دهند .", show_alert=True)
        lob["view"] = "settings"
        await c.answer()
        body, markup = await group_panel(chat)
        await bot.edit_message_text(body, chat_id=chat, message_id=lob["msg"], reply_markup=markup)

    @router.callback_query(F.data.startswith("tmr:font:"))
    async def timer_font(c: CallbackQuery, bot: Bot):
        """The clock font of the group: changed from the timer section by its admins and owner."""
        chat = c.message.chat.id
        if not await can_manage(bot, chat, c.from_user.id):
            return await c.answer("فقط ادمین‌ها و مالک گروه می‌توانند تغییر دهند .", show_alert=True)
        index = int(c.data.rsplit(":", 1)[1])
        await core.xput(chat, "clock_font", index)
        rows = []
        for row in c.message.reply_markup.inline_keyboard:
            if row and (row[0].callback_data or "").startswith("tmr:font:"):
                rows.append([btn(f"{'✓ ' if i == index else ''}{name}", f"tmr:font:{i}",
                                 GREEN if i == index else RED) for i, name in enumerate(CLOCK_FONT_NAMES)])
            elif row and (row[0].callback_data or "") == "noop" and "فونت ساعت" in (row[0].text or ""):
                rows.append([btn(f"• فونت ساعت : {CLOCK_FONT_NAMES[index]} •", "noop", BLUE)])
            else:
                rows.append(list(row))
        await c.message.edit_reply_markup(reply_markup=kb(rows))
        await c.answer("ذخیره شد .")

    @router.callback_query(F.data == "mp:lobby")
    async def lobby_btn(c: CallbackQuery, bot: Bot):
        await c.answer()
        await open_lobby(bot, c.message.chat.id, c.from_user.id)

    @router.callback_query(F.data == "mp:join")
    async def join(c: CallbackQuery, bot: Bot):
        lob = LOBBY.get(c.message.chat.id)
        if not lob:
            return await c.answer("بازی‌ای در انتظار بازیکن نیست .", show_alert=True)
        if c.from_user.id in lob["players"]:
            return await c.answer("تو قبلاً وارد شده‌ای .")
        if len(lob["players"]) >= lob["max"]:
            return await c.answer("ظرفیت بازی پر است .", show_alert=True)
        lob["players"][c.from_user.id] = c.from_user.full_name
        await c.answer("وارد شدی ✅")
        if lob.get("view") == "lobby":
            await bot.edit_message_text(lobby_text(lob), chat_id=c.message.chat.id, message_id=lob["msg"],
                                        reply_markup=lobby_markup())

    @router.callback_query(F.data == "mp:start")
    async def start_mp(c: CallbackQuery, bot: Bot):
        chat = c.message.chat.id
        lob = LOBBY.get(chat)
        if not lob:
            return await c.answer("بازی‌ای در انتظار بازیکن نیست .", show_alert=True)
        if not await can_manage(bot, chat, c.from_user.id, lob["creator"]):
            return await c.answer("فقط سازنده بازی یا ادمین می‌تواند شروع کند .", show_alert=True)
        if len(lob["players"]) < 2:
            return await c.answer("حداقل دو نفر لازم است .", show_alert=True)
        LOBBY.pop(chat, None)
        MP[chat] = {"creator": lob["creator"], "players": list(lob["players"].items()), "idx": 0, "round": 1,
                    "turn": 0, "current": None, "stage": "choose", "adult": await adult_on(chat)}
        await c.answer()
        await bot.edit_message_text("🎲 بازی شروع شد !", chat_id=chat, message_id=lob["msg"])
        await next_turn(bot, chat)

    @router.callback_query(F.data == "mp:stop")
    async def stop_btn(c: CallbackQuery, bot: Bot):
        chat = c.message.chat.id
        game = LOBBY.get(chat) or MP.get(chat) or {}
        if not await can_manage(bot, chat, c.from_user.id, game.get("creator")):
            return await c.answer("فقط سازنده بازی یا ادمین می‌تواند آن را متوقف کند .", show_alert=True)
        await c.answer()
        await stop_game(bot, chat)

    @router.callback_query(F.data.startswith("mp:c:"))
    async def choose(c: CallbackQuery, bot: Bot):
        chat = c.message.chat.id
        g = MP.get(chat)
        if not g or c.from_user.id != g["current"] or g["stage"] != "choose":
            return await c.answer("الان نوبت تو نیست .", show_alert=True)
        _, _, kind, level = c.data.split(":")
        if level == "a" and not g["adult"]:
            return await c.answer("۱۸+ در این گروه خاموش است .", show_alert=True)
        question = await draw(kind, level, chat)
        if question is None:
            return await c.answer("سوالی برای این بخش پیدا نشد .", show_alert=True)
        remember(chat, question)
        g["stage"] = "answer"
        await c.answer()
        await c.message.answer(question_html(c.from_user, kind, question),
                               reply_markup=kb([[btn("✅ پاسخ دادم", "mp:done", GREEN)],
                                                [btn("⏭ نفر بعد", "mp:next", BLUE)]]))

    @router.callback_query(F.data == "mp:done")
    async def done(c: CallbackQuery, bot: Bot):
        chat = c.message.chat.id
        g = MP.get(chat)
        if not g or c.from_user.id != g["current"] or g["stage"] != "answer":
            return await c.answer("الان نوبت تو نیست .", show_alert=True)
        await core.count(chat, "gamept", c.from_user.id, c.from_user.full_name)
        await c.answer("امتیاز +۱")
        await c.message.edit_reply_markup(reply_markup=None)
        await advance(bot, chat)

    @router.callback_query(F.data == "mp:next")
    async def skip(c: CallbackQuery, bot: Bot):
        """The game's creator (or an admin) moves on to the next player."""
        chat = c.message.chat.id
        g = MP.get(chat)
        if not g:
            return await c.answer("بازی‌ای در جریان نیست .", show_alert=True)
        if not await can_manage(bot, chat, c.from_user.id, g["creator"]):
            return await c.answer("فقط سازنده بازی یا ادمین می‌تواند نفر بعد را بزند .", show_alert=True)
        await c.answer()
        await advance(bot, chat)

    return router
