"""To'lov cheklari: saqlash va qaror (tasdiqlash / kam to'langan / noto'g'ri chek).
Qarorni botdagi tugmalar ham, admin paneli ham shu yerdan qabul qiladi."""

REPLIES = {
    "ok": ("✅ To'lovingiz tasdiqlandi, rahmat! Buyurtmangiz tayyorlanmoqda. 🌭", "✅ Tasdiqlandi"),
    "less": ("⚠️ O'tkazilgan summa yetarli emas. Iltimos, yetishmayotgan qismini o'tkazib, "
             "yangi chekni shu chatga yuboring.", "⚠️ Kam to'langan, mijozga xabar yuborildi"),
    "bad": ("❌ Chekni tasdiqlab bo'lmadi. Iltimos, to'g'ri to'lov chekini qayta yuboring.",
            "❌ Noto'g'ri chek, mijozga xabar yuborildi"),
}


def init(db):
    db.execute("CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, order_id INTEGER, "
               "file_id TEXT, mime TEXT, note TEXT, admin_msg_id INTEGER, admin_caption TEXT, "
               "status TEXT DEFAULT 'new', created TEXT DEFAULT (datetime('now','+5 hours')), decided_at TEXT)")
    db.commit()


def add_receipt(db, uid, order_id, file_id, mime, note):
    cur = db.execute("INSERT INTO receipts (uid, order_id, file_id, mime, note) VALUES (?,?,?,?,?)",
                     (uid, order_id, file_id, mime, note))
    db.commit()
    return cur.lastrowid


def set_admin_message(db, rid, msg_id, caption):
    db.execute("UPDATE receipts SET admin_msg_id=?, admin_caption=? WHERE id=?", (msg_id, caption, rid))
    db.commit()


async def decide(db, bot, admin_chat_id, uid, action, skip_msg_id=None):
    """Qaror qabul qiladi. Qaytaradi: (True/False, matn). skip_msg_id: tugma bosilgan xabar (uni chaqiruvchi o'zi yangilaydi)."""
    if action not in REPLIES:
        return False, "Noto'g'ri amal"
    to_user, status = REPLIES[action]
    try:
        await bot.send_message(uid, to_user)
    except Exception:
        return False, "Mijozga xabar yuborib bo'lmadi (u botni bloklagan bo'lishi mumkin)."
    if action == "ok":
        db.execute("DELETE FROM pending WHERE uid=?", (uid,))
    open_rows = db.execute("SELECT id, admin_msg_id, admin_caption FROM receipts WHERE uid=? AND status='new'", (uid,)).fetchall()
    db.execute("UPDATE receipts SET status=?, decided_at=datetime('now','+5 hours') WHERE uid=? AND status='new'", (action, uid))
    db.commit()
    for _, msg_id, cap in open_rows:  # Telegramdagi admin xabaridan tugmalarni olib tashlaymiz
        if msg_id and msg_id != skip_msg_id:
            try:
                await bot.edit_message_caption(chat_id=admin_chat_id, message_id=msg_id,
                                               caption=f"{cap or ''}\n\n{status} (admin paneli)", reply_markup=None)
            except Exception:
                pass
    return True, status
