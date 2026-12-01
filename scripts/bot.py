"""Ish o'rinlari kanali boti: admin rasm/video + matn yuboradi -> ko'rib chiqish -> kanalga (pastida havola va «Kanalga» tugmasi)."""
import json, os, requests

BOT = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]
ADMIN_ID = str(os.environ["ADMIN_CHAT_ID"])
LINK = os.environ.get("CHANNEL_LINK", "").strip()
if not LINK and CHANNEL_ID.startswith("@"):
    LINK = "https://t.me/" + CHANNEL_ID[1:]
TG = f"https://api.telegram.org/bot{BOT}/"
STATE = "state.json"
FOOTER = "👉 Ish o'rinlari kanaliga obuna bo'ling"


def tg(method, **data):
    try:
        r = requests.post(TG + method, json=data, timeout=30)
        print(method, r.status_code, r.text[:150])
        return r.json()
    except Exception as e:
        print("TG ERROR", method, e)
        return {"ok": False}


def u16(t):
    return len(t.encode("utf-16-le")) // 2


def load():
    try:
        return json.load(open(STATE))
    except Exception:
        return {"offset": 0, "tpl": {}}


def save(s):
    json.dump(s, open(STATE, "w"), ensure_ascii=False)


def payload(msg):
    media = msg.get("photo") or msg.get("video") or msg.get("animation")
    body = ((msg.get("caption") if media else msg.get("text")) or "").rstrip()
    ents = list((msg.get("caption_entities") if media else msg.get("entities")) or [])
    sep = "\n\n" if body else ""
    off = u16(body + sep)
    ents.append({"type": "text_link" if LINK else "bold", "offset": off, "length": u16(FOOTER), **({"url": LINK} if LINK else {})})
    kind, fid = "text", None
    if msg.get("photo"):
        kind, fid = "photo", msg["photo"][-1]["file_id"]
    elif msg.get("video"):
        kind, fid = "video", msg["video"]["file_id"]
    elif msg.get("animation"):
        kind, fid = "animation", msg["animation"]["file_id"]
    return {"kind": kind, "file_id": fid, "text": body + sep + FOOTER, "entities": ents}


def send(chat_id, pl, markup):
    k, text, ents = pl["kind"], pl["text"], pl["entities"]
    if k == "text":
        return tg("sendMessage", chat_id=chat_id, text=text, entities=ents,
                  link_preview_options={"is_disabled": True}, reply_markup=markup)
    method = {"photo": "sendPhoto", "video": "sendVideo", "animation": "sendAnimation"}[k]
    if len(text) <= 1000:
        return tg(method, chat_id=chat_id, **{k: pl["file_id"]}, caption=text, caption_entities=ents, reply_markup=markup)
    tg(method, chat_id=chat_id, **{k: pl["file_id"]})  # uzun matn: media, keyin matn + tugma
    return tg("sendMessage", chat_id=chat_id, text=text, entities=ents,
              link_preview_options={"is_disabled": True}, reply_markup=markup)


def channel_markup():
    return {"inline_keyboard": [[{"text": "📢 Kanalga", "url": LINK}]]} if LINK else None


def main():
    s = load()
    tg("deleteWebhook", drop_pending_updates=False)
    ups = tg("getUpdates", offset=s["offset"], timeout=0, allowed_updates=["message", "callback_query"]).get("result", [])
    for u in ups:
        s["offset"] = u["update_id"] + 1
        m = u.get("message")
        if m and str(m.get("chat", {}).get("id")) == ADMIN_ID and m.get("chat", {}).get("type") == "private":
            text = m.get("text") or ""
            if text.startswith("/"):
                tg("sendMessage", chat_id=ADMIN_ID, text="Пришли фото/видео с текстом (или просто текст) — я сделаю пост для канала.")
                continue
            if not (m.get("photo") or m.get("video") or m.get("animation") or text.strip()):
                continue
            key = str(m["message_id"])
            s["tpl"][key] = payload(m)
            for k in list(s["tpl"])[:-30]:
                s["tpl"].pop(k)
            kb = {"inline_keyboard": [[{"text": "✅ Kanalga joylash", "callback_data": "pub:" + key},
                                       {"text": "❌ Bekor", "callback_data": "skip:" + key}]]}
            if not send(ADMIN_ID, s["tpl"][key], kb).get("ok"):
                tg("sendMessage", chat_id=ADMIN_ID, text="❌ Не получилось сделать пост")
            continue
        q = u.get("callback_query")
        if not q or str(q["from"]["id"]) != ADMIN_ID:
            continue
        action, key = q["data"].split(":", 1)
        pl = s["tpl"].pop(key, None)
        if action == "pub" and pl:
            ok = send(CHANNEL_ID, pl, channel_markup()).get("ok")
            note = "✅ Kanalga joylandi" if ok else "❌ Joylanmadi (bot kanal admini ekanini tekshiring)"
        else:
            note = "❌ Bekor qilindi" if pl else "Уже обработано"
        tg("answerCallbackQuery", callback_query_id=q["id"], text=note)
        tg("editMessageReplyMarkup", chat_id=q["message"]["chat"]["id"],
           message_id=q["message"]["message_id"], reply_markup={"inline_keyboard": []})
    save(s)


if __name__ == "__main__":
    main()
