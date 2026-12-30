# روی گوشی/کامپیوتر خودت اجرا کن؛ خروجی رو فقط در HELPER_SESSION رندر بذار
from telethon.sync import TelegramClient
from telethon.sessions import StringSession

with TelegramClient(StringSession(), int(input("API_ID: ")), input("API_HASH: ")) as c:
    print(c.session.save())
