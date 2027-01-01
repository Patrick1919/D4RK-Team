"""D4RK Team - truth or dare (normal and 18+), service status, and the owner's pages for them."""
import random, time

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

import rich
from rich import p, table
from ui import GREEN, RED, btn, fa, kb, who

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
ADD = {}  # owner id -> (kind, level) waiting for the next text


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
            ready = True

    async def custom(kind, level):
        await ensure()
        rows = await core.db.run("SELECT text FROM tf_questions WHERE kind=? AND level=?", kind, level)
        return [r[0] for r in rows]

    async def pool(kind, level):
        return (TRUTH if kind == "t" else DARE)[level] + await custom(kind, level)

    async def adult_on(chat_id):
        return (await core.xget(chat_id)).get("adult", False)

    def menu(adult):
        rows = [[btn("🟢 حقیقت عادی", "tf:t:n", GREEN), btn("🔴 جرئت عادی", "tf:d:n", GREEN)]]
        if adult:
            rows.append([btn("🔞 حقیقت ۱۸+", "tf:t:a", RED), btn("🔞 جرئت ۱۸+", "tf:d:a", RED)])
        return kb(rows)

    # ---------- group game ----------
    @router.message(group, F.text.in_({"جرئت حقیقت", "حقیقت یا جرئت", "جرئت یا حقیقت"}))
    async def start(m: Message):
        adult = await adult_on(m.chat.id)
        hint = "یکی را انتخاب کن . سوال به نفری می‌رسد که دکمه را زده ."
        await m.answer(f"🎲 <b>جرئت یا حقیقت</b>\n{hint}", reply_markup=menu(adult))

    @router.callback_query(F.data.startswith("tf:"))
    async def ask(c: CallbackQuery):
        _, kind, level = c.data.split(":")
        if level == "a" and not await adult_on(c.message.chat.id):
            return await c.answer("محتوای ۱۸+ در این گروه خاموش است .", show_alert=True)
        question = random.choice(await pool(kind, level))
        label = "حقیقت" if kind == "t" else "جرئت"
        await c.answer()
        await c.message.answer(f"🎲 {who(c.from_user.id, c.from_user.full_name)} ، {label} :\n{question}")

    @router.message(group, F.text.regexp(r"^(۱۸\+|18\+) (فعال|غیرفعال)$").as_("match"))
    async def adult_toggle(m: Message, match):
        if not await core.is_admin(m.bot, m.chat.id, m.from_user.id):
            return
        on = match[2] == "فعال"
        await core.xput(m.chat.id, "adult", on)
        await m.reply("✅ محتوای ۱۸+ " + ("روشن شد ." if on else "خاموش شد ."))

    # ---------- status ----------
    @router.message(F.chat.type.in_({"group", "supergroup", "private"}), F.text == "وضعیت ربات")
    async def status(m: Message):
        await m.answer(uptime_text())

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
                + p("برای افزودن سوال یکی از دکمه‌ها را بزن و بعد متن سوال را بفرست . «لغو» یعنی انصراف ."))
        markup = kb([[btn("➕ حقیقت عادی", "o:tf:add:t:n", GREEN), btn("➕ جرئت عادی", "o:tf:add:d:n", GREEN)],
                     [btn("➕ حقیقت ۱۸+", "o:tf:add:t:a", GREEN), btn("➕ جرئت ۱۸+", "o:tf:add:d:a", GREEN)],
                     [btn("🗑 حذف آخرین سوال اضافه‌شده", "o:tf:undo", RED)],
                     [btn("→ بازگشت", "o:home", None)]])
        return body, markup

    @router.callback_query(F.data.startswith("o:tf"), owner)
    async def tf_owner(c: CallbackQuery):
        parts = c.data.split(":")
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

    @router.message(private, lambda m: m.from_user is not None and m.from_user.id in ADD and bool(m.text))
    async def tf_add_text(m: Message):
        if m.from_user.id != core.OWNER_ID:
            return
        if m.text.strip() == "لغو":
            ADD.pop(m.from_user.id, None)
            return await m.answer("انصراف ✗")
        kind, level = ADD.pop(m.from_user.id)
        await ensure()
        await core.db.run("INSERT INTO tf_questions(kind, level, text) VALUES(?,?,?)", kind, level, m.text.strip())
        await m.answer("✅ سوال اضافه شد .")

    @router.callback_query(F.data == "o:svc", owner)
    async def svc_owner(c: CallbackQuery):
        await c.answer()
        await ensure()
        rows = await core.db.run("SELECT COUNT(*) FROM tf_questions")
        body = (p("⚙️ <b>سرویس و بازی‌ها</b>") + p(uptime_text())
                + table(["مورد", "مقدار"], [["سوال‌های اضافه‌شده", fa(rows[0][0])],
                                            ["ثبت در گروه", "با دستور «وضعیت ربات»"]]))
        await rich.edit(c, body, kb([[btn("🔄 بروزرسانی", "o:svc", None)], [btn("→ بازگشت", "o:home", None)]]))

    return router
