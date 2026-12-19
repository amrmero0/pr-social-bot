#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
بوت تيليجرام بسيط للتحكم في موقع pr.social
=========================================
- يشتغل بـ long polling على Telegram Bot API (من غير مكتبات خارجية)
- الأزرار: مهامي / الرصيد / مهام إنستجرام المتاحة
- القراءة من الموقع بتحصل بـ Playwright (متصفح) بجلسة محفوظة،
  لأن pr.social مفيهوش API عام.

التشغيل:
  1) اعمل بوت من BotFather وخد التوكن
  2) pip install playwright && playwright install chromium
  3) سجل دخولك على pr.social مرة في المتصفح واحفظ الجلسة:
         python pr_bot.py --save-login
     (هيفتح متصفح، سجل دخولك، وبعدين اقفل المتصفح - الجلسة هتتحفظ في state.json)
  4) ضع التوكن في المتغير TOKEN تحت أو في environment variable: TG_TOKEN
  5) python pr_bot.py

ملاحظة: الموقع بيمنع البوتات، فالبوت ده للعرض/القراءة فقط - متعملش بيه ضغط آلي على الموقع.
"""

import json
import os
import time
import urllib.request
import urllib.parse

TOKEN = os.environ.get("TG_TOKEN", "PUT-YOUR-BOT-TOKEN-HERE")
BASE = f"https://api.telegram.org/bot{TOKEN}"
STATE_FILE = "state.json"
PR_URL = "https://pr.social"


# ---------- Telegram helpers ----------
def api(method, **params):
    data = urllib.parse.urlencode(params).encode()
    with urllib.request.urlopen(f"{BASE}/{method}", data=data, timeout=60) as r:
        return json.loads(r.read().decode())


def get_updates(offset=None):
    params = {"timeout": 30}
    if offset:
        params["offset"] = offset
    url = f"{BASE}/getUpdates?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.loads(r.read().decode()).get("result", [])


def send(chat_id, text, keyboard=None):
    params = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if keyboard:
        params["reply_markup"] = json.dumps(keyboard, ensure_ascii=False)
    api("sendMessage", **params)


def menu():
    return {
        "inline_keyboard": [
            [{"text": "💰 الرصيد", "callback_data": "balance"},
             {"text": "📋 مهامي", "callback_data": "my"}],
            [{"text": "🎯 مهام إنستجرام المتاحة", "callback_data": "available"}],
        ]
    }


# ---------- pr.social (Playwright) ----------
def read_page(kind):
    """يفتح pr.social بجلسة محفوظة ويقرأ الرصيد أو المهام. يحتاج playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return "محتاج تسطب playwright: pip install playwright && playwright install chromium"

    if not os.path.exists(STATE_FILE):
        js = os.environ.get("PR_STATE_JSON")
        if js:
            with open(STATE_FILE, "w", encoding="utf-8") as f:
                f.write(js)

    if not os.path.exists(STATE_FILE):
        return "مفيش جلسة محفوظة - شغل: python pr_bot.py --save-login"

    url = {
        "balance": f"{PR_URL}/",
        "my": f"{PR_URL}/my-tasks",
        "available": f"{PR_URL}/tasks",
    }[kind]

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(storage_state=STATE_FILE)
        page = ctx.new_page()
        page.goto(url, wait_until="networkidle", timeout=60000)
        text = page.inner_text("body")
        b.close()
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return text[:3500]


def save_login():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=False)
        ctx = b.new_context()
        page = ctx.new_page()
        page.goto(PR_URL)
        print("سجل دخولك في المتصفح اللي فتح، وبعدين اقفل المتصفح.")
        page.wait_for_timeout(120000)
        ctx.storage_state(path=STATE_FILE)
        b.close()
    print("الجلسة اتحفظت في", STATE_FILE)


# ---------- main loop ----------
def main():
    print("البوت شغال...")
    offset = None
    while True:
        try:
            updates = get_updates(offset)
        except Exception as e:
            print("خطأ:", e)
            time.sleep(3)
            continue

        for upd in updates:
            offset = upd["update_id"] + 1
            msg = upd.get("message") or upd.get("callback_query")
            if not msg:
                continue
            chat_id = (msg.get("chat") or {}).get("id") or msg.get("message", {}).get("chat", {}).get("id")
            text = (msg.get("text") or "").strip()

            if upd.get("callback_query"):
                data = upd["callback_query"]["data"]
                api("answerCallbackQuery", callback_query_id=upd["callback_query"]["id"])
                send(chat_id, "ثواني...")
                send(chat_id, read_page(data), menu())
                continue

            if text.startswith("/start"):
                send(chat_id,
                     "أهلاً عمرو 👋\nده بوت التحكم في pr.social.\nاختار من الأزرار:",
                     menu())
            elif text.startswith("/balance"):
                send(chat_id, read_page("balance"))
            elif text.startswith("/tasks"):
                send(chat_id, read_page("available"))
            elif text.startswith("/help"):
                send(chat_id,
                     "/start القائمة\n/balance الرصيد\n/tasks مهام إنستجرام المتاحة")
            else:
                send(chat_id, "مش فاهم، استخدم /start")


if __name__ == "__main__":
    import sys
    if "--save-login" in sys.argv:
        save_login()
    else:
        main()
