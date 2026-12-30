# D4RK Team
Render Web Service
- Build: pip install -r requirements.txt
- Start: python bot.py
- Env: BOT_TOKEN, TURSO_URL, TURSO_TOKEN, OWNER_ID (اختیاری: فعال‌کردن اشتراک؛ مالک تو هر گروه «شارژ 30» می‌زنه)
- Uptime: https://<service>/health

تو گروه: ربات رو ادمین کن (حذف پیام، محدود کردن)، بعد «نصب»، «پنل»، «راهنما».

## اختیاری
- ضد پورن: SIGHTENGINE_USER, SIGHTENGINE_SECRET (sightengine.com)
- هوش مصنوعی: AI_URL (آدرس chat/completions سازگار با OpenAI), AI_KEY, AI_MODEL
- پیامک هشدار: KAVENEGAR_KEY, SMS_TO
- هلپر: API_ID, API_HASH, HELPER_SESSION (با make_session.py؛ اکانت جدا، ادمین گروه). ریسک محدود شدن اکانت داره.
- نجوا: در BotFather دستور /setinline
- ضد خیانت فقط ادمین‌هایی رو عزل می‌کنه که خود ربات ادمین کرده.

- فحش ویس: STT_URL (آدرس audio/transcriptions سازگار با OpenAI), STT_KEY, STT_MODEL
- برای لینک گروه و تایمر نام/بیو، ربات دسترسی «دعوت با لینک» و «تغییر اطلاعات گروه» لازم داره.
- دستورهای جدید: نریپ، بریپ، لیست نریپ، تنظیم/عزل ارشد، تنظیم/عزل معاون، معاف جوین، معاف اد، رهایی، رفع مسدود، سنجاق، حذف سنجاق، لینک، تگ، اطلاعات گروه، پیکربندی

## پنل مالک
OWNER_ID = آیدی عددی خودت. در پی‌وی ربات: /panel
- SUBSCRIPTION=1 : گروه‌ها فقط با شارژ کار کنند
- SUPPORT_URL, CHANNEL_URL : دکمه‌های منوی استارت
- BAD_WORDS : لیست فحش‌ها با کاما
