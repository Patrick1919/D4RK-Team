"""Sightengine accounts in rotation.

Picks the least used account that is available, pauses one that ran out of quota (1h, 2h, 4h ... up to a day),
takes out one whose key was refused until the owner resets it, and tells the owner when every account is down.
The state lives in the database, so a restart keeps it. Optional SIGHTENGINE_DAILY_LIMIT stops an account
before it reaches its own daily quota.
"""
import os
import time
from datetime import datetime

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

import roles
import ui

NOTICE_EVERY = 6 * 3600  # at most one "everything is down" message every six hours


def sight_accounts():
    """Every Sightengine account from the environment, in order:
    SIGHTENGINE_USER + SIGHTENGINE_SECRET, then SIGHTENGINE_USER_2 + SIGHTENGINE_SECRET_2, and so on up to _20,
    plus SIGHTENGINE_ACCOUNTS=user:secret,user:secret for a list in one variable."""
    accounts = []
    for n in range(1, 21):
        suffix = "" if n == 1 else f"_{n}"
        user, secret = os.getenv(f"SIGHTENGINE_USER{suffix}"), os.getenv(f"SIGHTENGINE_SECRET{suffix}")
        if user and secret:
            accounts.append((user.strip(), secret.strip()))
    for pair in os.getenv("SIGHTENGINE_ACCOUNTS", "").split(","):
        if ":" in pair:
            user, secret = (x.strip() for x in pair.split(":", 1))
            if user and secret and (user, secret) not in accounts:
                accounts.append((user, secret))
    return accounts


class SightPool:
    def __init__(self, core):
        self.core, self.db, self.state, self.last_notice = core, core.db, {}, 0

    def today(self):
        return datetime.now(self.core.TEHRAN).strftime("%Y-%m-%d")

    def daily_limit(self):
        try:
            return int(os.getenv("SIGHTENGINE_DAILY_LIMIT", "0") or 0)
        except ValueError:
            return 0

    async def init(self):
        await self.db.run("CREATE TABLE IF NOT EXISTS sight_state(acc TEXT PRIMARY KEY, used INTEGER, day TEXT, "
                          "fails INTEGER, off_until REAL, dead INTEGER, last REAL)")
        rows = await self.db.run("SELECT acc, used, day, fails, off_until, dead, last FROM sight_state")
        for acc, used, day, fails, off, dead, last in rows:
            self.state[acc] = {"used": used or 0, "day": day or "", "fails": fails or 0,
                               "off": off or 0, "dead": bool(dead), "last": last or 0}

    def st(self, acc):
        s = self.state.setdefault(acc, {"used": 0, "day": "", "fails": 0, "off": 0, "dead": False, "last": 0})
        if s["day"] != self.today():  # the daily counter starts again each day
            s["day"], s["used"] = self.today(), 0
        return s

    async def save(self, acc):
        s = self.st(acc)
        await self.db.run(
            "INSERT INTO sight_state VALUES(?,?,?,?,?,?,?) ON CONFLICT(acc) DO UPDATE SET used=excluded.used, "
            "day=excluded.day, fails=excluded.fails, off_until=excluded.off_until, dead=excluded.dead, last=excluded.last",
            acc, s["used"], s["day"], s["fails"], s["off"], int(s["dead"]), s["last"])

    def available(self, acc):
        s = self.st(acc)
        if s["dead"] or s["off"] > time.time():
            return False
        limit = self.daily_limit()
        return not (limit and s["used"] >= limit)

    def candidates(self):
        """Usable accounts: least used today first, then the one used longest ago."""
        ok = [(u, k) for u, k in sight_accounts() if self.available(u)]
        return sorted(ok, key=lambda uk: (self.st(uk[0])["used"], self.st(uk[0])["last"]))

    async def ok(self, acc):
        s = self.st(acc)
        s["used"] += 1
        s["fails"] = 0
        s["last"] = time.time()
        await self.save(acc)

    async def quota_out(self, acc):
        s = self.st(acc)
        s["fails"] += 1
        pause = min(3600 * 2 ** (s["fails"] - 1), 86400)
        s["off"] = time.time() + pause
        await self.save(acc)
        return pause

    async def refused(self, acc):
        self.st(acc)["dead"] = True
        await self.save(acc)

    def rows(self):
        now, limit = time.time(), self.daily_limit()
        out = []
        for user, _ in sight_accounts():
            s = self.st(user)
            if s["dead"]:
                state = "✖ کلید نامعتبر ( با «ریست ضدپورن» دوباره امتحان می‌شود )"
            elif s["off"] > now:
                until = datetime.fromtimestamp(s["off"], self.core.TEHRAN).strftime("%H:%M")
                state = f"⏸ در انتظار تا {until}"
            elif limit and s["used"] >= limit:
                state = "⏸ به سقف امروز رسیده"
            else:
                state = "✔ آماده"
            out.append((user, f"{state} — امروز {ui.fa(s['used'])} بررسی"))
        return out

    async def reset(self):
        for user, _ in sight_accounts():
            s = self.st(user)
            s.update(fails=0, off=0, dead=False)
            await self.save(user)

    async def notify_owner(self, bot, text, urgent=False):
        owner = self.core.OWNER_ID
        if not owner:
            return
        now = time.time()
        if not urgent and now - self.last_notice < NOTICE_EVERY:
            return
        self.last_notice = now
        try:
            await bot.send_message(owner, text)
        except TelegramAPIError:
            pass


def setup(core):
    pool = SightPool(core)
    core.sight = pool
    router = Router()
    private = F.chat.type == "private"

    @router.message(private, F.text == "وضعیت ضدپورن")
    async def status(m: Message):
        if not roles.is_sudo(m.from_user.id):
            return
        rows = pool.rows() or [("—", "هیچ اکانتی تنظیم نشده است")]
        await m.answer(ui.notice("🛡", "وضعیت اکانت‌های ضدپورن", rows))

    @router.message(private, F.text == "ریست ضدپورن")
    async def reset(m: Message):
        if not roles.is_sudo(m.from_user.id):
            return
        await pool.reset()
        await m.answer(ui.notice("✅", "اکانت‌های ضدپورن ریست شدند", ui.actor_rows(m.from_user, core.TEHRAN, core.jalali)))

    return router, pool.init
