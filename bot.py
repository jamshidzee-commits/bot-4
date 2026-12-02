"""Ish o'rinlari boti: e'lon berish formasi (sarlavha, tavsif, maosh, shahar, joylashuv, rasm, telefon) -> admin tasdiqlaydi -> kanalga.
Admin botga oddiy rasm/video/matn yuborsa — tayyor post shabloni (pastida kanal havolasi)."""
import base64, hashlib, html, json, os, re, time
import requests
from cryptography.fernet import Fernet

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL_ID"]
ADMIN = str(os.environ["ADMIN_CHAT_ID"])
LINK = os.environ.get("CHANNEL_LINK", "").strip() or ("https://t.me/" + CHANNEL.lstrip("@") if CHANNEL.startswith("@") else "")
RUN_SECONDS = int(os.environ.get("RUN_SECONDS") or 55 * 60)
STATE = "state.json"
TG = f"https://api.telegram.org/bot{TOKEN}/"
FERNET = Fernet(base64.urlsafe_b64encode(hashlib.sha256(TOKEN.encode()).digest()))
FOOTER = "👉 Ish o'rinlari kanaliga obuna bo'ling"
ME = {"username": ""}


def api(method, **p):
    for _ in range(3):
        try:
            d = requests.post(TG + method, json=p, timeout=60).json()
        except Exception as ex:
            print("tarmoq xato", method, ex); time.sleep(2); continue
        if d.get("ok"):
            return d["result"]
        if d.get("error_code") == 429:
            time.sleep(int(d.get("parameters", {}).get("retry_after", 3)) + 1); continue
        if d.get("error_code") == 409:
            time.sleep(5); continue
        print("API xato", method, d.get("description"))
        return None
    return None


def load():
    try:
        s = json.load(open(STATE, encoding="utf-8"))
    except Exception:
        s = {}
    base = {"offset": 0, "next_id": 1, "drafts": {}, "ads": {}, "tpl": {}}
    base.update(s)
    return base


S = load()


def save():
    json.dump(S, open(STATE + ".tmp", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(STATE + ".tmp", STATE)


def enc(p): return FERNET.encrypt(p.encode()).decode()
def dec(t):
    try: return FERNET.decrypt(t.encode()).decode()
    except Exception: return ""
def e(x): return html.escape(str(x), quote=False)
def u16(t): return len(t.encode("utf-16-le")) // 2
def norm_phone(p):
    d = re.sub(r"\D", "", p or "")
    if len(d) == 9: d = "998" + d
    return "+" + d if len(d) >= 11 else ""


# ------------------------------------------------------------ forma
MENU = {"keyboard": [[{"text": "➕ E'lon berish / Подать вакансию"}]], "resize_keyboard": True}
CANCEL = {"keyboard": [[{"text": "❌ Bekor qilish / Отмена"}]], "resize_keyboard": True}
SKIP = "⏭ O'tkazib yuborish / Пропустить"
STEPS = ["title", "desc", "salary", "city", "loc", "photo", "phone"]
ASK = {
    "title": "1/7 📝 <b>E'lon sarlavhasi</b> (masalan: «Sotuvchi kerak»)\nЗаголовок (например: «Нужен продавец»)",
    "desc": "2/7 📄 <b>Tavsif</b>: nima ish, talablar, ish vaqti\nОписание: какая работа, требования, график",
    "salary": "3/7 💰 <b>Maosh</b> (masalan: 3 000 000 so'm yoki «Kelishiladi»)\nЗарплата",
    "city": "4/7 🏙 <b>Qaysi shahar / tuman?</b>\nГород / район",
    "loc": "5/7 📍 <b>Joylashuv</b> — pastdagi tugma orqali yuboring, yoki o'tkazib yuboring\nГеолокация — кнопкой ниже или пропустите",
    "photo": "6/7 🖼 <b>Rasm</b> (agar bo'lsa), yoki o'tkazib yuboring\nФото, если есть, или пропустите",
    "phone": "7/7 📞 <b>Telefon raqam</b> — pastdagi tugma orqali yuboring (Telegram raqamingiz)\nНомер телефона — кнопкой ниже",
}


def kb_for(step, admin=False):
    if step == "loc":
        return {"keyboard": [[{"text": "📍 Joylashuvni yuborish", "request_location": True}], [{"text": SKIP}], [{"text": CANCEL["keyboard"][0][0]["text"]}]], "resize_keyboard": True}
    if step == "photo":
        return {"keyboard": [[{"text": SKIP}], [{"text": CANCEL["keyboard"][0][0]["text"]}]], "resize_keyboard": True}
    if step == "phone":
        rows = [[{"text": "📞 Raqamimni yuborish", "request_contact": True}]]
        return {"keyboard": rows + [[{"text": CANCEL["keyboard"][0][0]["text"]}]], "resize_keyboard": True}
    return CANCEL


def ask(uid, step):
    note = ASK[step] + ("\n\n<i>Admin: boshqa odam nomidan — raqamni qo'lda yozing</i>" if step == "phone" and str(uid) == ADMIN else "")
    api("sendMessage", chat_id=uid, text=note, parse_mode="HTML", reply_markup=kb_for(step))


def build_caption(ad, phone):
    d = ad["data"]
    lines = [f"💼 <b>{e(d['title'])}</b>", "", f"📄 {e(d['desc'])}", "", f"💰 Maosh: <b>{e(d['salary'])}</b>", f"🏙 Shahar: {e(d['city'])}"]
    if d.get("loc"):
        lines.append(f'🗺 <a href="https://maps.google.com/?q={d["loc"][0]},{d["loc"][1]}">Xaritada ko\'rish</a>')
    if phone:
        lines.append(f"📞 Telefon: <b>{e(phone)}</b>")
    if ad.get("username"):
        lines.append(f"👤 Telegram: @{e(ad['username'])}")
    elif ad.get("uid") and ad.get("name"):
        lines.append(f'👤 Telegram: <a href="tg://user?id={ad["uid"]}">{e(ad["name"])}</a>')
    lines += ["", f'<a href="{e(LINK)}">{FOOTER}</a>' if LINK else FOOTER]
    return "\n".join(lines)


def post_markup():
    rows = [[{"text": "➕ E'lon berish", "url": f"https://t.me/{ME['username']}"}]]
    if LINK:
        rows.insert(0, [{"text": "📢 Kanalga", "url": LINK}])
    return {"inline_keyboard": rows}


def send_ad(chat, ad, phone, markup):
    cap = build_caption(ad, phone)
    if ad["data"].get("photo"):
        if len(cap) <= 1024:
            return api("sendPhoto", chat_id=chat, photo=ad["data"]["photo"], caption=cap, parse_mode="HTML", reply_markup=markup)
        api("sendPhoto", chat_id=chat, photo=ad["data"]["photo"])
    return api("sendMessage", chat_id=chat, text=cap, parse_mode="HTML", disable_web_page_preview=True, reply_markup=markup)


def finish(uid, frm, phone, tg_user=None):
    d = S["drafts"].pop(str(uid))
    aid = str(S["next_id"]); S["next_id"] += 1
    if str(uid) == ADMIN:  # admin boshqa odam nomidan beryapti: admin akkaunti emas, raqam egasining Telegrami
        ad = {"data": d["data"], "uid": uid, "username": tg_user, "name": None, "phone": enc(phone), "status": "pending"}
    else:
        ad = {"data": d["data"], "uid": uid, "username": frm.get("username"), "name": " ".join(x for x in (frm.get("first_name"), frm.get("last_name")) if x) or "Foydalanuvchi",
              "phone": enc(phone), "status": "pending"}
    S["ads"][aid] = ad
    kb = {"inline_keyboard": [[{"text": "✅ Kanalga", "callback_data": f"ok:{aid}"}, {"text": "❌ Rad etish", "callback_data": f"no:{aid}"}],
                               ]}
    send_ad(ADMIN, ad, phone, kb)
    api("sendMessage", chat_id=uid, text="✅ E'lon adminga yuborildi, tasdiqlangach kanalga chiqadi.\nОбъявление отправлено админу, после проверки появится в канале.", reply_markup=MENU)


def publish(aid):
    ad = S["ads"].get(aid)
    if not ad or ad["status"] != "pending":
        return False
    r = send_ad(CHANNEL, ad, dec(ad["phone"]), post_markup())
    if not r:
        return False
    ad["status"] = "live"; ad["phone"] = ""
    if str(ad["uid"]) != ADMIN:
        api("sendMessage", chat_id=ad["uid"], text="🎉 E'loningiz kanalga joylandi! / Ваша вакансия опубликована.")
    return True


# ------------------------------------------------------------ shablon (admin oddiy post)
def tpl_payload(m):
    media = m.get("photo") or m.get("video") or m.get("animation")
    body = ((m.get("caption") if media else m.get("text")) or "").rstrip()
    ents = list((m.get("caption_entities") if media else m.get("entities")) or [])
    sep = "\n\n" if body else ""
    ent = {"type": "text_link", "url": LINK} if LINK else {"type": "bold"}
    ents.append({**ent, "offset": u16(body + sep), "length": u16(FOOTER)})
    kind, fid = "text", None
    for k in ("photo", "video", "animation"):
        if m.get(k):
            kind, fid = k, (m[k][-1] if k == "photo" else m[k])["file_id"]
    return {"kind": kind, "file_id": fid, "text": body + sep + FOOTER, "entities": ents}


def tpl_send(chat, pl, markup):
    k, t, ents = pl["kind"], pl["text"], pl["entities"]
    if k == "text":
        return api("sendMessage", chat_id=chat, text=t, entities=ents, link_preview_options={"is_disabled": True}, reply_markup=markup)
    method = {"photo": "sendPhoto", "video": "sendVideo", "animation": "sendAnimation"}[k]
    if len(t) <= 1000:
        return api(method, chat_id=chat, **{k: pl["file_id"]}, caption=t, caption_entities=ents, reply_markup=markup)
    api(method, chat_id=chat, **{k: pl["file_id"]})
    return api("sendMessage", chat_id=chat, text=t, entities=ents, link_preview_options={"is_disabled": True}, reply_markup=markup)


# ------------------------------------------------------------ xabarlar
PIN_TEXT = (
    "👇 <b>E'lon berish uchun shu yerni bosing / Подать объявление — нажмите кнопку</b>\n\n"
    "💼 <b>ISH O'RINLARI</b> — vakansiyalar kanali\n"
    "📝 Pastdagi «E'lon berish» tugmasini bosing va botda formani to'ldiring.\n"
    '➡️ <a href="{link}">Ish o\'rinlari kanali — obuna bo\'ling / Подписаться</a>\n\n'
    "📝 Нажмите кнопку «Подать объявление» ниже и заполните форму в боте."
)


def send_pin(chat):
    cap = PIN_TEXT.format(link=e(LINK))
    kb = {"inline_keyboard": [[{"text": "➕ E'lon berish / Подать объявление", "url": f"https://t.me/{ME['username']}"}]]}
    pic = S.get("pin_photo")
    if pic:
        r = api("sendPhoto", chat_id=chat, photo=pic, caption=cap, parse_mode="HTML", reply_markup=kb)
        if r:
            return r
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "invite.jpg"), "rb") as fh:
            r = requests.post(TG + "sendPhoto", data={"chat_id": chat, "caption": cap, "parse_mode": "HTML", "reply_markup": json.dumps(kb)},
                              files={"photo": fh}, timeout=60).json()
        if r.get("ok"):
            S["pin_photo"] = r["result"]["photo"][-1]["file_id"]; save()
            return r["result"]
        print("pin xato", r.get("description"))
    except Exception as ex:
        print("pin xato", ex)
    return api("sendMessage", chat_id=chat, text=cap, parse_mode="HTML", reply_markup=kb)


def on_message(m):
    chat = m.get("chat", {})
    if chat.get("type") != "private" or not m.get("from") or m["from"].get("is_bot"):
        return
    uid, frm = m["from"]["id"], m["from"]
    text = (m.get("text") or "").strip()
    is_admin = str(uid) == ADMIN
    key = str(uid)

    if text.startswith("/start") or text.startswith("/menu"):
        S["drafts"].pop(key, None)
        api("sendMessage", chat_id=uid, text="👋 Salom! Bu <b>Ish o'rinlari</b> kanalining boti.\nЭто бот канала вакансий.\n\nIsh e'lonini joylash uchun pastdagi tugmani bosing 👇", parse_mode="HTML", reply_markup=MENU)
        return
    if text.startswith("/invite") or text.startswith("/link") or (text.startswith("/pin") and is_admin):
        to_channel = text.startswith("/pin")
        if send_pin(CHANNEL if to_channel else uid) and to_channel:
            api("sendMessage", chat_id=uid, text="✅ Kanalga joylandi. Endi uni o'zingiz qadab (pin) qo'ying.\nОпубликовано в канале. Закрепите пост вручную.")
        return
    if text.startswith("❌ Bekor"):
        S["drafts"].pop(key, None)
        api("sendMessage", chat_id=uid, text="Bekor qilindi / Отменено.", reply_markup=MENU)
        return
    if text.startswith("➕ E'lon berish") or text.startswith("/new"):
        S["drafts"][key] = {"step": "title", "data": {}}
        ask(uid, "title")
        return

    d = S["drafts"].get(key)
    if d:
        step = d["step"]
        if step == "phone":
            c = m.get("contact")
            if c:
                if c.get("user_id") != uid and not is_admin:
                    api("sendMessage", chat_id=uid, text="⚠️ Faqat o'zingizning raqamingizni yuboring (tugma orqali).\nОтправьте свой номер кнопкой.")
                    return
                finish(uid, frm, norm_phone(c["phone_number"]) or c["phone_number"])
            elif is_admin and text and norm_phone(re.sub(r"@\w+", "", text)):
                um = re.search(r"@(\w{4,})", text)
                finish(uid, frm, norm_phone(re.sub(r"@\w+", "", text)), um.group(1) if um else None)
            else:
                ask(uid, "phone")
            return
        if step == "loc":
            if m.get("location"):
                d["data"]["loc"] = [round(m["location"]["latitude"], 6), round(m["location"]["longitude"], 6)]
            elif not text.startswith("⏭"):
                ask(uid, "loc"); return
        elif step == "photo":
            if m.get("photo"):
                d["data"]["photo"] = m["photo"][-1]["file_id"]
            elif not text.startswith("⏭"):
                ask(uid, "photo"); return
        else:
            if not text or len(text) < 2:
                ask(uid, step); return
            lim = {"title": 100, "desc": 600, "salary": 60, "city": 80}[step]
            d["data"][step] = text[:lim]
        d["step"] = STEPS[STEPS.index(step) + 1]
        ask(uid, d["step"])
        return

    # admin: oddiy rasm/video/matn -> shablon
    if is_admin and not text.startswith("/") and (m.get("photo") or m.get("video") or m.get("animation") or text):
        k = str(m["message_id"])
        S["tpl"][k] = tpl_payload(m)
        for x in list(S["tpl"])[:-30]:
            S["tpl"].pop(x)
        kb = {"inline_keyboard": [[{"text": "✅ Kanalga joylash", "callback_data": f"tp:{k}"}, {"text": "❌ Bekor", "callback_data": f"ts:{k}"}]]}
        tpl_send(ADMIN, S["tpl"][k], kb)
        return
    api("sendMessage", chat_id=uid, text="E'lon berish uchun tugmani bosing 👇 / Нажмите кнопку 👇", reply_markup=MENU)


def on_callback(cb):
    uid = str(cb["from"]["id"])
    if uid != ADMIN:
        api("answerCallbackQuery", callback_query_id=cb["id"]); return
    act, aid = cb["data"].split(":", 1)
    msg = cb["message"]
    done = lambda note: (api("answerCallbackQuery", callback_query_id=cb["id"], text=note),
                         api("editMessageReplyMarkup", chat_id=msg["chat"]["id"], message_id=msg["message_id"], reply_markup={"inline_keyboard": []}))
    if act == "ok":
        done("✅ Kanalga joylandi" if publish(aid) else "❌ Joylanmadi")
    elif act == "no":
        ad = S["ads"].get(aid)
        if ad and ad["status"] == "pending":
            ad["status"] = "rejected"; ad["phone"] = ""
            api("sendMessage", chat_id=ad["uid"], text="❌ E'loningiz rad etildi. / Ваша вакансия отклонена.")
        done("❌ Rad etildi")
    elif act == "tp":
        pl = S["tpl"].pop(aid, None)
        done("✅ Kanalga joylandi" if pl and tpl_send(CHANNEL, pl, post_markup()) else "❌ Joylanmadi")
    elif act == "ts":
        S["tpl"].pop(aid, None); done("❌ Bekor")


def main():
    api("deleteWebhook")
    me = api("getMe") or {}
    ME["username"] = me.get("username", "")
    print("Ish o'rinlari bot ishga tushdi:", ME["username"])
    end = time.time() + RUN_SECONDS
    while time.time() < end:
        ups = api("getUpdates", offset=S["offset"], timeout=int(min(25, max(1, end - time.time()))), allowed_updates=["message", "callback_query"])
        if ups is None:
            time.sleep(3); continue
        for u in ups:
            try:
                if "message" in u: on_message(u["message"])
                elif "callback_query" in u: on_callback(u["callback_query"])
            except Exception as ex:
                print("xato:", ex)
            S["offset"] = u["update_id"] + 1
        if ups:
            save()
    save()


if __name__ == "__main__":
    main()
