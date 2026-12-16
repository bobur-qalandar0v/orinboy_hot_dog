# """
# O'rinboy Hotdog buyurtma boti (aiogram 3).

# Muhit o'zgaruvchilari: BOT_TOKEN, WEBAPP_URL, ADMIN_CHAT_ID, CARD_NUMBER, CARD_OWNER,
# ADMIN_PASSWORD (admin panel uchun), PUBLIC_URL (ixtiyoriy: menyu API ning ochiq HTTPS manzili)
# """
# import asyncio
# import html
# import json
# import os
# import re
# import sqlite3
# from datetime import datetime
# from urllib.parse import urlencode

# import admin
# import courier
# import zal
# from aiogram import Bot, Dispatcher, F
# from aiogram.filters import Command, CommandStart
# from aiogram.fsm.context import FSMContext
# from aiogram.fsm.state import State, StatesGroup
# from aiogram.types import (CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
#                            KeyboardButton, Message, ReplyKeyboardMarkup,
#                            ReplyKeyboardRemove, WebAppInfo)

# BOT_TOKEN = os.environ["BOT_TOKEN"]
# WEBAPP_URL = os.environ["WEBAPP_URL"]
# ADMIN_CHAT_ID = int(os.environ["ADMIN_CHAT_ID"])
# CARD_NUMBER = os.environ.get("CARD_NUMBER", "")
# CARD_OWNER = os.environ.get("CARD_OWNER", "")
# PUBLIC_URL = (os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")

# bot = Bot(BOT_TOKEN)
# dp = Dispatcher()

# db = sqlite3.connect(os.environ.get("DB_PATH") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "users.db"))
# db.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, phone TEXT, address TEXT)")
# db.execute("CREATE TABLE IF NOT EXISTS pending(uid INTEGER PRIMARY KEY, total INTEGER)")
# db.execute("CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, created TEXT, "
#            "items TEXT, total INTEGER, pay TEXT, address TEXT, comment TEXT, status TEXT DEFAULT 'new')")
# for _sql in ("ALTER TABLE orders ADD COLUMN rating INTEGER", "ALTER TABLE orders ADD COLUMN zone TEXT",
#              "ALTER TABLE orders ADD COLUMN zone_id TEXT", "ALTER TABLE orders ADD COLUMN delivery INTEGER DEFAULT 0", "ALTER TABLE orders ADD COLUMN ahead INTEGER",
#              "ALTER TABLE orders ADD COLUMN printed INTEGER DEFAULT 0",
#              "ALTER TABLE users ADD COLUMN zone TEXT", "ALTER TABLE users ADD COLUMN registered TEXT"):
#     try:
#         db.execute(_sql)
#     except sqlite3.OperationalError:
#         pass
# if db.execute("PRAGMA user_version").fetchone()[0] < 1:
#     if os.environ.get("RENDER"):
#         # Render serveri UTC vaqtida ishlagan: eski yozuvlarni Toshkent vaqtiga (+5 soat) o'tkazamiz
#         db.execute("UPDATE orders SET created = strftime('%Y-%m-%d %H:%M:%S', created, '+5 hours')")
#     db.execute("PRAGMA user_version = 1")
# admin.init_settings(db)
# admin.init_menu(db)
# admin.init_zones(db)
# zal.init_zal(db)
# courier.init_courier(db)
# db.commit()


# def get_user(uid):
#     row = db.execute("SELECT name, phone, address, zone FROM users WHERE id=?", (uid,)).fetchone()
#     return dict(zip(("name", "phone", "address", "zone"), row)) if row else None


# def save_user(uid, name, phone, address=""):
#     now = admin.tashkent_now().strftime("%Y-%m-%d %H:%M:%S")
#     # Manzil so'ralmaydi; /yangilash eski mijozning avvalgi manzilini o'chirib yubormasligi kerak
#     db.execute("INSERT INTO users(id, name, phone, address, registered) VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
#                "name=excluded.name, phone=excluded.phone, "
#                "address=COALESCE(NULLIF(excluded.address, ''), users.address), "
#                "registered=COALESCE(users.registered, excluded.registered)", (uid, name, phone, address, now))
#     db.commit()


# def fmt(n):
#     return f"{n:,}".replace(",", " ") + " so'm"


# def active_order(uid):
#     """Hali tayyorlanishi boshlanmagan (tahrirlash va bekor qilish mumkin) buyurtma."""
#     r = db.execute("SELECT id, items, total, zone_id FROM orders WHERE uid=? AND status='new' ORDER BY id DESC LIMIT 1",
#                    (uid,)).fetchone()
#     return {"id": r[0], "items": json.loads(r[1]), "total": r[2], "zone": r[3]} if r else None


# def kb_for(uid):
#     user = get_user(uid)
#     if not user:
#         return ReplyKeyboardRemove()
#     params = {"n": user["name"].split()[0]}
#     if user["address"]:  # manzil faqat eski mijozlarda bor
#         params["a"] = user["address"]
#     if PUBLIC_URL:
#         params["api"] = PUBLIC_URL
#     order = active_order(uid)
#     zid = (order or {}).get("zone") or user.get("zone")
#     if zid:
#         params["z"] = zid
#     if order:
#         params["e"] = order["id"]
#         params["c"] = ",".join(f"{i['id']}:{i['qty']}" for i in order["items"] if i["id"] != "bonus")
#     sep = "&" if "?" in WEBAPP_URL else "?"
#     app = WebAppInfo(url=WEBAPP_URL + sep + urlencode(params))
#     if order:
#         rows = [[KeyboardButton(text="✏️ Buyurtmani tahrirlash", web_app=app)],
#                 [KeyboardButton(text="❌ Buyurtmani bekor qilish")]]
#     else:
#         rows = [[KeyboardButton(text="🌭 Buyurtma berish", web_app=app)]]
#     rows.append([KeyboardButton(text="👤 Ma'lumotlarim")])
#     return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


# class Reg(StatesGroup):
#     name = State()
#     phone = State()


# async def ask_name(message: Message, state: FSMContext):
#     await state.set_state(Reg.name)
#     await message.answer("Ism va familiyangizni yozing:", reply_markup=ReplyKeyboardRemove())


# @dp.message(CommandStart())
# async def start(message: Message, state: FSMContext):
#     await state.clear()
#     user = get_user(message.from_user.id)
#     if user:
#         st = admin.shop_status(db)
#         extra = "" if st["open"] else "\n\n" + admin.closed_message(st)
#         await message.answer(f"Salom, {user['name']}! Buyurtma berish uchun tugmani bosing.{extra}",
#                              reply_markup=kb_for(message.from_user.id))
#     else:
#         await message.answer("Salom! O'rinboy Hotdog botiga xush kelibsiz. "
#                              "Buyurtma berish uchun avval qisqa ro'yxatdan o'tamiz (bir marta).")
#         await ask_name(message, state)


# @dp.message(Command("yangilash"))
# async def update_profile(message: Message, state: FSMContext):
#     await ask_name(message, state)


# @dp.message(F.text == "👤 Ma'lumotlarim")
# async def my_info(message: Message):
#     user = get_user(message.from_user.id)
#     if not user:
#         await message.answer("Avval /start bosing.")
#         return
#     addr = f"\nManzil: {user['address']}" if user["address"] else ""
#     await message.answer(f"Ism: {user['name']}\nTelefon: {user['phone']}{addr}\n\n"
#                          "O'zgartirish uchun /yangilash ni bosing.")


# @dp.message(Reg.name, F.text)
# async def reg_name(message: Message, state: FSMContext):
#     name = message.text.strip()
#     if len(name) < 3:
#         await message.answer("Iltimos, ism va familiyangizni to'liq yozing.")
#         return
#     await state.update_data(name=name)
#     await state.set_state(Reg.phone)
#     kb = ReplyKeyboardMarkup(
#         keyboard=[[KeyboardButton(text="📱 Raqamimni yuborish", request_contact=True)]],
#         resize_keyboard=True, one_time_keyboard=True,
#     )
#     await message.answer("Telefon raqamingizni yuboring (tugmani bosing yoki o'zingiz yozing):", reply_markup=kb)


# @dp.message(Reg.phone)
# async def reg_phone(message: Message, state: FSMContext):
#     raw = message.contact.phone_number if message.contact else (message.text or "")
#     digits = re.sub(r"\D", "", raw)
#     if len(digits) == 9:
#         digits = "998" + digits
#     if len(digits) != 12 or not digits.startswith("998"):
#         await message.answer("Raqam noto'g'ri. Masalan: +998 90 123 45 67")
#         return
#     # Manzil so'ralmaydi: yetkazish joyi buyurtma berishda hudud tanlash orqali aniqlanadi
#     data = await state.get_data()
#     save_user(message.from_user.id, data["name"], "+" + digits)
#     await state.clear()
#     await message.answer("Rahmat, ro'yxatdan o'tdingiz! Endi buyurtma berishingiz mumkin.",
#                          reply_markup=kb_for(message.from_user.id))


# @dp.message(F.web_app_data)
# async def on_order(message: Message):
#     uid = message.from_user.id
#     user = get_user(uid)
#     if not user:
#         await message.answer("Avval /start orqali ro'yxatdan o'ting.")
#         return
#     st = admin.shop_status(db)
#     if not st["open"]:
#         await message.answer(admin.closed_message(st), reply_markup=kb_for(uid))
#         return
#     order = json.loads(message.web_app_data.data)

#     # Narx va nomlar sahifadan emas, bazadan olinadi (soxtalashtirib bo'lmaydi)
#     menu = {m["id"]: m for m in admin.get_menu(db)}
#     items, soldout, bad = [], [], False
#     for it in order.get("items", []):
#         m = menu.get(it.get("id"))
#         try:
#             qty = int(it.get("qty", 0))
#         except (TypeError, ValueError):
#             qty = 0
#         if not m or not 0 < qty <= 50:
#             bad = True
#         elif m["sold"]:
#             soldout.append(m["name"])
#         else:
#             items.append({"id": m["id"], "name": m["name"], "qty": qty, "price": m["price"]})
#     if soldout or bad or not items:
#         msg = "Kechirasiz, buyurtmani qabul qilib bo'lmadi."
#         if soldout:
#             msg += "\nHozircha tugagan: " + ", ".join(soldout) + "."
#         msg += "\nMenyuni qayta ochib, qaytadan tanlang."
#         await message.answer(msg, reply_markup=kb_for(uid))
#         return

#     zone = next((z for z in admin.get_zones(db) if z["id"] == order.get("zone")), None)
#     if not zone:
#         await message.answer("Yetkazib berish hududi topilmadi. Menyuni qayta ochib, hududni tanlang.",
#                              reply_markup=kb_for(uid))
#         return
#     subtotal = sum(i["price"] * i["qty"] for i in items)
#     delivery = zone["fee"]
#     total = subtotal + delivery
#     # Manzil so'ralmaydi: bo'sh bo'lsa, dastavchik va admin ko'rishi uchun tanlangan hudud nomi yoziladi
#     address = ("Olib ketadi (o'zi keladi)" if zone["pickup"]
#                else (order.get("address") or user["address"] or zone["name"]).strip())
#     comment = str(order.get("comment", ""))[:200]
#     by_card = order.get("pay") == "card"
#     pay = "card" if by_card else "cash"
#     items_json = json.dumps(items, ensure_ascii=False)
#     edit_id = int(order.get("edit") or 0)

#     if edit_id:
#         row = db.execute("SELECT status FROM orders WHERE id=? AND uid=?", (edit_id, uid)).fetchone()
#         if not row or row[0] != "new":
#             await message.answer("Bu buyurtmani endi o'zgartirib bo'lmaydi (tayyorlanmoqda yoki yakunlangan).",
#                                  reply_markup=kb_for(uid))
#             return
#         db.execute("UPDATE orders SET items=?, total=?, pay=?, address=?, comment=?, zone=?, zone_id=?, delivery=? WHERE id=?",
#                    (items_json, total, pay, address, comment, zone["name"], zone["id"], delivery, edit_id))
#         oid, title = edit_id, "✏️ Buyurtma o'zgartirildi"
#     else:
#         cur = db.execute(
#             "INSERT INTO orders(uid, created, items, total, pay, address, comment, zone, zone_id, delivery) "
#             "VALUES (?,?,?,?,?,?,?,?,?,?)",
#             (uid, admin.tashkent_now().strftime("%Y-%m-%d %H:%M:%S"), items_json, total, pay, address, comment,
#              zone["name"], zone["id"], delivery))
#         oid, title = cur.lastrowid, "🆕 Yangi buyurtma"
#     if by_card:
#         db.execute("INSERT OR REPLACE INTO pending VALUES (?,?)", (uid, total))
#     else:
#         db.execute("DELETE FROM pending WHERE uid=?", (uid,))
#     db.execute("UPDATE users SET zone=? WHERE id=?", (zone["id"], uid))
#     ahead = admin.queue_ahead(db, oid)
#     db.execute("UPDATE orders SET ahead=? WHERE id=?", (ahead, oid))
#     db.commit()

#     lines = "\n".join(f"• {i['name']} × {i['qty']} = {fmt(i['price'] * i['qty'])}" for i in items)
#     pay_text = "💳 Kartaga o'tkazma (chek kutilmoqda)" if by_card else "💵 Naqd"
#     fee_label = "Olib ketish" if zone["pickup"] else "Yetkazib berish"
#     fee_line = "Olib ketadi (yetkazish yo'q)" if zone["pickup"] else f"Yetkazib berish ({zone['name']}): {fmt(delivery)}"
#     if zone["pickup"]:
#         place = f"Manzil: {address}\n"
#     elif address == zone["name"]:  # manzil so'ralmagan: faqat tanlangan hudud
#         place = f"Hudud: {zone['name']}\n"
#     else:
#         place = f"Manzil: {address}\nHudud: {zone['name']}\n"
#     text = (f"{title} #{oid}\n\n{lines}\n{fee_line}\n\nJami: {fmt(total)}\nTo'lov: {pay_text}\n"
#             f"Ism: {user['name']}\nTelefon: {user['phone']}\n{place}")
#     if comment:
#         text += f"Izoh: {comment}\n"
#     text += f"Telegram: @{message.from_user.username or uid}"
#     await bot.send_message(ADMIN_CHAT_ID, text)

#     done = "Buyurtmangiz o'zgartirildi! ✏️" if edit_id else "Buyurtmangiz qabul qilindi! 🌭"
#     queue_text = ("Sizdan oldin buyurtma yo'q, navbat sizniki! 🎉" if ahead == 0
#                   else f"Sizdan oldin {ahead} ta buyurtma bor, siz {ahead + 1}-chisiz.")
#     if by_card and CARD_NUMBER:
#         await message.answer(
#             f"{done}\n{queue_text}\n\nMahsulotlar: {fmt(subtotal)}\n{fee_label}: {fmt(delivery)}\nTo'lov summasi: <b>{fmt(total)}</b>\n"
#             f"Karta raqami (bosib nusxalang):\n<code>{html.escape(CARD_NUMBER)}</code>\n"
#             f"Karta egasi: {html.escape(CARD_OWNER)}\n\n"
#             "Pulni o'tkazgach, to'lov chekini (skrinshot) shu chatga yuboring.",
#             parse_mode="HTML", reply_markup=kb_for(uid))
#     elif by_card:
#         await message.answer(f"{done}\n{queue_text}\nOperator karta raqamini yuboradi.", reply_markup=kb_for(uid))
#     else:
#         await message.answer(f"{done}\n{queue_text}\nJami: {fmt(total)}{'' if zone['pickup'] else ' (yetkazib berish bilan)'}. Tez orada bog'lanamiz. "
#                              "Tayyorlash boshlanmaguncha buyurtmani tahrirlashingiz yoki bekor qilishingiz mumkin.",
#                              reply_markup=kb_for(uid))


# # ---- Mijoz buyurtmani bekor qilishi ----
# @dp.message(F.text == "❌ Buyurtmani bekor qilish")
# async def ask_cancel(message: Message):
#     o = active_order(message.from_user.id)
#     if not o:
#         await message.answer("Bekor qilinadigan buyurtma yo'q.", reply_markup=kb_for(message.from_user.id))
#         return
#     kb = InlineKeyboardMarkup(inline_keyboard=[[
#         InlineKeyboardButton(text="Ha, bekor qilish", callback_data=f"cancel:yes:{o['id']}"),
#         InlineKeyboardButton(text="Yo'q", callback_data="cancel:no:0"),
#     ]])
#     await message.answer(f"Buyurtma #{o['id']} ({fmt(o['total'])}) bekor qilinsinmi?", reply_markup=kb)


# @dp.callback_query(F.data.startswith("cancel:"))
# async def do_cancel(cb: CallbackQuery):
#     _, answer, oid = cb.data.split(":")
#     if answer == "no":
#         await cb.message.edit_text("Buyurtma saqlab qolindi.")
#         await cb.answer()
#         return
#     uid, oid = cb.from_user.id, int(oid)
#     row = db.execute("SELECT uid, status, pay FROM orders WHERE id=?", (oid,)).fetchone()
#     if not row or row[0] != uid:
#         await cb.answer()
#         return
#     if row[1] != "new":
#         await cb.message.edit_text("Buyurtma allaqachon tayyorlanmoqda, endi bekor qilib bo'lmaydi. "
#                                    "Operator bilan bog'laning." + admin.operator_line(db))
#         await cb.answer()
#         return
#     db.execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
#     db.execute("DELETE FROM pending WHERE uid=?", (uid,))
#     db.commit()
#     await cb.message.edit_text(f"Buyurtma #{oid} bekor qilindi.")
#     await bot.send_message(uid, "Yangi buyurtma berishingiz mumkin.", reply_markup=kb_for(uid))
#     user = get_user(uid)
#     await bot.send_message(ADMIN_CHAT_ID, f"❌ Mijoz buyurtma #{oid} ni bekor qildi.\n"
#                                           f"{user['name']}, {user['phone']}\n"
#                                           f"To'lov turi: {'💳 Karta' if row[2] == 'card' else '💵 Naqd'}")
#     await admin.notify_queue(db, bot)
#     await cb.answer()


# # ---- Mijoz buyurtmani qabul qildi ----
# @dp.callback_query(F.data.startswith("recv:"))
# async def on_received(cb: CallbackQuery):
#     oid = int(cb.data.split(":")[1])
#     row = db.execute("SELECT uid, status FROM orders WHERE id=?", (oid,)).fetchone()
#     if not row or row[0] != cb.from_user.id:
#         await cb.answer()
#         return
#     await cb.message.edit_text("✅ Rahmat! Buyurtmani qabul qilganingiz tasdiqlandi.")
#     if row[1] == "done":
#         db.execute("UPDATE orders SET status='completed' WHERE id=?", (oid,))
#         db.commit()
#         await bot.send_message(cb.from_user.id, "Xizmatimizni baholang, fikringiz biz uchun muhim:",
#                                reply_markup=admin.rating_kb(oid))
#     await cb.answer()


# # ---- Baho ----
# @dp.callback_query(F.data.startswith("rate:"))
# async def on_rate(cb: CallbackQuery):
#     _, oid, n = cb.data.split(":")
#     oid, n = int(oid), int(n)
#     row = db.execute("SELECT uid, rating FROM orders WHERE id=?", (oid,)).fetchone()
#     if not row or row[0] != cb.from_user.id or not 1 <= n <= 5:
#         await cb.answer()
#         return
#     if row[1]:
#         await cb.answer("Baho allaqachon qabul qilingan.")
#         return
#     db.execute("UPDATE orders SET rating=? WHERE id=?", (n, oid))
#     db.commit()
#     await cb.message.edit_text(f"Rahmat! Bahoyingiz: {'⭐' * n}")
#     if n <= 3:
#         user = get_user(row[0])
#         await bot.send_message(ADMIN_CHAT_ID, f"⚠️ Buyurtma #{oid} uchun past baho: {'⭐' * n}\n"
#                                               f"{user['name']}, {user['phone']}")
#     await cb.answer()


# # ---- To'lov cheki ----
# @dp.message(F.photo | F.document)
# async def on_receipt(message: Message):
#     user = get_user(message.from_user.id)
#     if not user:
#         return
#     uid = message.from_user.id
#     row = db.execute("SELECT total FROM pending WHERE uid=?", (uid,)).fetchone()
#     expected = f"\nKutilgan summa: {fmt(row[0])}" if row else ""
#     caption = f"🧾 To'lov cheki\nIsm: {user['name']}\nTelefon: {user['phone']}{expected}"
#     kb = InlineKeyboardMarkup(inline_keyboard=[
#         [InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"pay:ok:{uid}")],
#         [InlineKeyboardButton(text="⚠️ Kam to'langan", callback_data=f"pay:less:{uid}"),
#          InlineKeyboardButton(text="❌ Noto'g'ri chek", callback_data=f"pay:bad:{uid}")],
#     ])
#     await message.copy_to(ADMIN_CHAT_ID, caption=caption, reply_markup=kb)
#     await message.answer("Chek qabul qilindi, rahmat! Operator to'lovni tekshirib, tasdiqlaydi.")


# REPLIES = {
#     "ok": ("✅ To'lovingiz tasdiqlandi, rahmat! Buyurtmangiz tayyorlanmoqda. 🌭", "✅ Tasdiqlandi"),
#     "less": ("⚠️ O'tkazilgan summa yetarli emas. Iltimos, yetishmayotgan qismini o'tkazib, "
#              "yangi chekni shu chatga yuboring.", "⚠️ Kam to'langan, mijozga xabar yuborildi"),
#     "bad": ("❌ Chekni tasdiqlab bo'lmadi. Iltimos, to'g'ri to'lov chekini qayta yuboring.",
#             "❌ Noto'g'ri chek, mijozga xabar yuborildi"),
# }


# @dp.callback_query(F.data.startswith("pay:"))
# async def on_pay_decision(callback: CallbackQuery):
#     if callback.message.chat.id != ADMIN_CHAT_ID:
#         await callback.answer()
#         return
#     _, action, uid = callback.data.split(":")
#     uid = int(uid)
#     to_user, status = REPLIES[action]
#     try:
#         await bot.send_message(uid, to_user)
#     except Exception:
#         await callback.answer("Mijozga xabar yuborib bo'lmadi (u botni bloklagan bo'lishi mumkin).",
#                               show_alert=True)
#         return
#     if action == "ok":
#         db.execute("DELETE FROM pending WHERE uid=?", (uid,))
#         db.commit()
#     await callback.message.edit_caption(caption=f"{callback.message.caption}\n\n{status}", reply_markup=None)
#     await callback.answer("Mijozga xabar yuborildi")


# async def main():
#     print("Bot ishga tushdi: v11 (ish vaqti va xabar yuborish)")
#     await admin.run(db, bot, kb_for)
#     await dp.start_polling(bot)


# if __name__ == "__main__":
#     asyncio.run(main())



"""
O'rinboy Hotdog buyurtma boti (aiogram 3).

Muhit o'zgaruvchilari: BOT_TOKEN, WEBAPP_URL, ADMIN_CHAT_ID, CARD_NUMBER, CARD_OWNER,
ADMIN_PASSWORD (admin panel uchun), PUBLIC_URL (ixtiyoriy: menyu API ning ochiq HTTPS manzili)
"""
import asyncio
import html
import json
import os
import re
import sqlite3
from datetime import datetime
from urllib.parse import urlencode

import admin
import courier
import zal
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (BotCommand, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
                           KeyboardButton, MenuButtonCommands, Message, ReplyKeyboardMarkup,
                           ReplyKeyboardRemove, WebAppInfo)

BOT_TOKEN = os.environ["BOT_TOKEN"]
WEBAPP_URL = os.environ["WEBAPP_URL"]
ADMIN_CHAT_ID = int(os.environ["ADMIN_CHAT_ID"])
CARD_NUMBER = os.environ.get("CARD_NUMBER", "")
CARD_OWNER = os.environ.get("CARD_OWNER", "")
PUBLIC_URL = (os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

db = sqlite3.connect(os.environ.get("DB_PATH") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "users.db"))
db.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, phone TEXT, address TEXT)")
SPLIT_MIN = 1000  # qisman to'lovda karta va naqd qismlarining eng kam summasi
db.execute("CREATE TABLE IF NOT EXISTS pending(uid INTEGER PRIMARY KEY, total INTEGER)")
db.execute("CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, created TEXT, "
           "items TEXT, total INTEGER, pay TEXT, address TEXT, comment TEXT, status TEXT DEFAULT 'new')")
for _sql in ("ALTER TABLE orders ADD COLUMN rating INTEGER", "ALTER TABLE orders ADD COLUMN zone TEXT",
             "ALTER TABLE orders ADD COLUMN zone_id TEXT", "ALTER TABLE orders ADD COLUMN delivery INTEGER DEFAULT 0", "ALTER TABLE orders ADD COLUMN ahead INTEGER",
             "ALTER TABLE orders ADD COLUMN printed INTEGER DEFAULT 0", "ALTER TABLE orders ADD COLUMN done_at TEXT",
             "ALTER TABLE orders ADD COLUMN delivery_cash INTEGER DEFAULT 0", "ALTER TABLE orders ADD COLUMN pay_note TEXT",
             "ALTER TABLE orders ADD COLUMN card_amount INTEGER DEFAULT 0",
             "ALTER TABLE users ADD COLUMN zone TEXT", "ALTER TABLE users ADD COLUMN registered TEXT"):
    try:
        db.execute(_sql)
    except sqlite3.OperationalError:
        pass
if db.execute("PRAGMA user_version").fetchone()[0] < 1:
    if os.environ.get("RENDER"):
        # Render serveri UTC vaqtida ishlagan: eski yozuvlarni Toshkent vaqtiga (+5 soat) o'tkazamiz
        db.execute("UPDATE orders SET created = strftime('%Y-%m-%d %H:%M:%S', created, '+5 hours')")
    db.execute("PRAGMA user_version = 1")
import pay
pay.init(db)
admin.init_settings(db)
admin.init_menu(db)
admin.init_zones(db)
zal.init_zal(db)
courier.init_courier(db)
db.commit()


def get_user(uid):
    row = db.execute("SELECT name, phone, address, zone FROM users WHERE id=?", (uid,)).fetchone()
    return dict(zip(("name", "phone", "address", "zone"), row)) if row else None


def save_user(uid, name, phone, address=""):
    now = admin.tashkent_now().strftime("%Y-%m-%d %H:%M:%S")
    # Manzil so'ralmaydi; /yangilash eski mijozning avvalgi manzilini o'chirib yubormasligi kerak
    db.execute("INSERT INTO users(id, name, phone, address, registered) VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
               "name=excluded.name, phone=excluded.phone, "
               "address=COALESCE(NULLIF(excluded.address, ''), users.address), "
               "registered=COALESCE(users.registered, excluded.registered)", (uid, name, phone, address, now))
    db.commit()


def fmt(n):
    return f"{n:,}".replace(",", " ") + " so'm"


def active_order(uid):
    """Hali tayyorlanishi boshlanmagan (tahrirlash va bekor qilish mumkin) buyurtma."""
    r = db.execute("SELECT id, items, total, zone_id FROM orders WHERE uid=? AND status='new' ORDER BY id DESC LIMIT 1",
                   (uid,)).fetchone()
    return {"id": r[0], "items": json.loads(r[1]), "total": r[2], "zone": r[3]} if r else None


def kb_for(uid):
    user = get_user(uid)
    if not user:
        return ReplyKeyboardRemove()
    params = {"n": user["name"].split()[0]}
    if user["address"]:  # manzil faqat eski mijozlarda bor
        params["a"] = user["address"]
    if PUBLIC_URL:
        params["api"] = PUBLIC_URL
    order = active_order(uid)
    zid = (order or {}).get("zone") or user.get("zone")
    if zid:
        params["z"] = zid
    if order:
        params["e"] = order["id"]
        cnt, pat = {}, {}
        for i in order["items"]:
            if i["id"] == "bonus":
                continue
            cnt[i["id"]] = cnt.get(i["id"], 0) + i["qty"]
            if i.get("patir"):
                pat[i["id"]] = pat.get(i["id"], 0) + i["qty"]
        params["c"] = ",".join(f"{k}:{v}" for k, v in cnt.items())
        if pat:
            params["p"] = ",".join(f"{k}:{v}" for k, v in pat.items())
    sep = "&" if "?" in WEBAPP_URL else "?"
    app = WebAppInfo(url=WEBAPP_URL + sep + urlencode(params))
    if order:
        rows = [[KeyboardButton(text="✏️ Buyurtmani tahrirlash", web_app=app)],
                [KeyboardButton(text="❌ Buyurtmani bekor qilish")]]
    else:
        rows = [[KeyboardButton(text="🌭 Buyurtma berish", web_app=app)]]
    rows.append([KeyboardButton(text="🧾 Buyurtmalarim"), KeyboardButton(text="👤 Ma'lumotlarim")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


class Reg(StatesGroup):
    name = State()
    phone = State()


async def ask_name(message: Message, state: FSMContext):
    await state.set_state(Reg.name)
    await message.answer("Ism va familiyangizni yozing:", reply_markup=ReplyKeyboardRemove())


@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    user = get_user(message.from_user.id)
    if user:
        st = admin.shop_status(db)
        extra = "" if st["bot_open"] else "\n\n" + admin.closed_message(st)
        await message.answer(f"Salom, {user['name']}! Buyurtma berish uchun tugmani bosing.{extra}",
                             reply_markup=kb_for(message.from_user.id))
    else:
        await message.answer("Salom! O'rinboy Hotdog botiga xush kelibsiz. "
                             "Buyurtma berish uchun avval qisqa ro'yxatdan o'tamiz (bir marta).")
        await ask_name(message, state)


# Telegramdagi «Menyu» tugmasi ro'yxati (main() da o'rnatiladi). Foydalanuvchi /start yozib o'tirmaydi.
MENU_COMMANDS = [
    BotCommand(command="start", description="🌭 Botni ishga tushirish"),
    BotCommand(command="buyurtma", description="🛒 Buyurtma berish"),
    BotCommand(command="bekor", description="❌ Buyurtmani bekor qilish"),
    BotCommand(command="buyurtmalarim", description="🧾 Buyurtmalarim va tarix"),
    BotCommand(command="aloqa", description="📞 Aloqa va ish vaqti"),
    BotCommand(command="profil", description="👤 Mening ma'lumotlarim"),
    BotCommand(command="yangilash", description="✏️ Ma'lumotlarni o'zgartirish"),
]


@dp.message(Command("buyurtma"))
async def order_menu(message: Message):
    """Menyudan «Buyurtma berish»: buyurtma tugmasini (mini-ilova) ko'rsatadi."""
    uid = message.from_user.id
    if not get_user(uid):
        await message.answer("Avval /start bosib, ro'yxatdan o'ting.")
        return
    st = admin.shop_status(db)
    extra = "" if st["bot_open"] else "\n\n" + admin.closed_message(st)
    await message.answer(f"Buyurtma berish uchun pastdagi tugmani bosing 👇{extra}", reply_markup=kb_for(uid))


@dp.message(Command("aloqa"))
async def contact(message: Message):
    """Hozir ochiqmi, ish vaqti va operator telefoni."""
    st = admin.shop_status(db)
    text = ("🟢 Hozir ochiq" if st["bot_open"] else "⏸ Buyurtma vaqtincha to'xtatilgan" if st["paused"] else "🔴 Hozir yopiq") + f"\n⏰ Ish vaqti: {st['hours']} (Toshkent vaqti)"
    if st["paused"] and st.get("bot_note"):
        text += f"\n{st['bot_note']}"
    elif not st["open"] and st.get("note"):
        text += f"\n{st['note']}"
    await message.answer(text + (admin.operator_line(db) or "\n📞 Operator raqami hali kiritilmagan."))


@dp.message(Command("yangilash"))
async def update_profile(message: Message, state: FSMContext):
    await ask_name(message, state)


@dp.message(Command("profil"))
@dp.message(F.text == "👤 Ma'lumotlarim")
async def my_info(message: Message):
    user = get_user(message.from_user.id)
    if not user:
        await message.answer("Avval /start bosing.")
        return
    addr = f"\nManzil: {user['address']}" if user["address"] else ""
    await message.answer(f"Ism: {user['name']}\nTelefon: {user['phone']}{addr}\n\n"
                         "O'zgartirish uchun /yangilash ni bosing.")


@dp.message(Reg.name, F.text)
async def reg_name(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) < 3:
        await message.answer("Iltimos, ism va familiyangizni to'liq yozing.")
        return
    await state.update_data(name=name)
    await state.set_state(Reg.phone)
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Raqamimni yuborish", request_contact=True)]],
        resize_keyboard=True, one_time_keyboard=True,
    )
    await message.answer("Telefon raqamingizni yuboring (tugmani bosing yoki o'zingiz yozing):", reply_markup=kb)


@dp.message(Reg.phone)
async def reg_phone(message: Message, state: FSMContext):
    raw = message.contact.phone_number if message.contact else (message.text or "")
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 9:
        digits = "998" + digits
    if len(digits) != 12 or not digits.startswith("998"):
        await message.answer("Raqam noto'g'ri. Masalan: +998 90 123 45 67")
        return
    # Manzil so'ralmaydi: yetkazish joyi buyurtma berishda hudud tanlash orqali aniqlanadi
    data = await state.get_data()
    save_user(message.from_user.id, data["name"], "+" + digits)
    await state.clear()
    await message.answer("Rahmat, ro'yxatdan o'tdingiz! Endi buyurtma berishingiz mumkin.",
                         reply_markup=kb_for(message.from_user.id))


@dp.message(F.web_app_data)
async def on_order(message: Message):
    uid = message.from_user.id
    user = get_user(uid)
    if not user:
        await message.answer("Avval /start orqali ro'yxatdan o'ting.")
        return
    st = admin.shop_status(db)
    if not st["bot_open"]:
        await message.answer(admin.closed_message(st), reply_markup=kb_for(uid))
        return
    order = json.loads(message.web_app_data.data)

    # Narx va nomlar sahifadan emas, bazadan olinadi (soxtalashtirib bo'lmaydi)
    menu = {m["id"]: m for m in admin.get_menu(db)}
    items, soldout, bad = [], [], False
    for it in order.get("items", []):
        m = menu.get(it.get("id"))
        try:
            qty = int(it.get("qty", 0))
        except (TypeError, ValueError):
            qty = 0
        if not m or not 0 < qty <= 50:
            bad = True
        elif m["sold"]:
            soldout.append(m["name"])
        else:
            items.extend(admin.bread_lines(m, qty, it.get("patir")))
    if soldout or bad or not items:
        msg = "Kechirasiz, buyurtmani qabul qilib bo'lmadi."
        if soldout:
            msg += "\nHozircha tugagan: " + ", ".join(soldout) + "."
        msg += "\nMenyuni qayta ochib, qaytadan tanlang."
        await message.answer(msg, reply_markup=kb_for(uid))
        return

    zone = next((z for z in admin.get_zones(db) if z["id"] == order.get("zone")), None)
    if not zone:
        await message.answer("Yetkazib berish hududi topilmadi. Menyuni qayta ochib, hududni tanlang.",
                             reply_markup=kb_for(uid))
        return
    subtotal = sum(i["price"] * i["qty"] for i in items)
    bonus = admin.bonus_item(db, str(order.get("bonus") or ""), subtotal)
    if bonus:
        items.append(bonus)
    delivery = zone["fee"]
    total = subtotal + delivery
    # Manzil so'ralmaydi: bo'sh bo'lsa, dastavchik va admin ko'rishi uchun tanlangan hudud nomi yoziladi
    address = ("Olib ketadi (o'zi keladi)" if zone["pickup"]
               else (order.get("address") or user["address"] or zone["name"]).strip())
    comment = str(order.get("comment", ""))[:200]
    # To'lov: naqd | karta (hammasi kartada) | split (qisman: mijoz tanlagan summa kartada, qolgani naqd)
    is_split = order.get("pay") == "split"
    by_card = order.get("pay") in ("card", "split")
    pay = "card" if by_card else "cash"
    card_amount = 0
    if is_split:
        try:
            card_amount = int(order.get("card_amount") or 0)
        except (TypeError, ValueError):
            card_amount = 0
        if card_amount < SPLIT_MIN or total - card_amount < SPLIT_MIN:
            await message.answer(f"Qisman to'lovda karta qismi {fmt(SPLIT_MIN)} dan kam bo'lmasin va jami summadan "
                                 f"({fmt(total)}) kamida {fmt(SPLIT_MIN)} kam bo'lsin. Menyuni qayta ochib, summani to'g'rilang.",
                                 reply_markup=kb_for(uid))
            return
    cash_part = total - card_amount if is_split else 0
    pay_amount = card_amount if is_split else total   # kartaga o'tkaziladigan (chek kutiladigan) summa
    items_json = json.dumps(items, ensure_ascii=False)
    edit_id = int(order.get("edit") or 0)

    # Patir ombori: admin son kiritgan bo'lsa, yetmasa buyurtma qabul qilinmaydi
    need = admin.patir_count(items)
    if need and edit_id:
        old = db.execute("SELECT items FROM orders WHERE id=? AND uid=?", (edit_id, uid)).fetchone()
        need_new = need - (admin.patir_count(json.loads(old[0])) if old else 0)
    else:
        need_new = need
    left = admin.patir_left(db)
    if left is not None and need_new > left:
        await message.answer("Kechirasiz, patir tugagan. Iltimos, oddiy bulochkada tanlang." if left == 0
                             else f"Kechirasiz, patir yetarli emas: {left} ta qoldi. Menyuni qayta ochib, kamroq tanlang.",
                             reply_markup=kb_for(uid))
        return

    if edit_id:
        row = db.execute("SELECT status FROM orders WHERE id=? AND uid=?", (edit_id, uid)).fetchone()
        if not row or row[0] != "new":
            await message.answer("Bu buyurtmani endi o'zgartirib bo'lmaydi (tayyorlanmoqda yoki yakunlangan).",
                                 reply_markup=kb_for(uid))
            return
        db.execute("UPDATE orders SET items=?, total=?, pay=?, address=?, comment=?, zone=?, zone_id=?, delivery=?, "
                   "delivery_cash=0, card_amount=? WHERE id=?",
                   (items_json, total, pay, address, comment, zone["name"], zone["id"], delivery, card_amount, edit_id))
        admin.patir_change(db, -need_new)
        oid, title = edit_id, "✏️ Buyurtma o'zgartirildi"
    else:
        cur = db.execute(
            "INSERT INTO orders(uid, created, items, total, pay, address, comment, zone, zone_id, delivery, card_amount) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (uid, admin.tashkent_now().strftime("%Y-%m-%d %H:%M:%S"), items_json, total, pay, address, comment,
             zone["name"], zone["id"], delivery, card_amount))
        admin.patir_change(db, -need)
        oid, title = cur.lastrowid, "🆕 Yangi buyurtma"
    if by_card:
        db.execute("INSERT OR REPLACE INTO pending VALUES (?,?)", (uid, pay_amount))
    else:
        db.execute("DELETE FROM pending WHERE uid=?", (uid,))
    db.execute("UPDATE users SET zone=? WHERE id=?", (zone["id"], uid))
    ahead = admin.queue_ahead(db, oid)
    db.execute("UPDATE orders SET ahead=? WHERE id=?", (ahead, oid))
    db.commit()

    lines = "\n".join(f"• {i['name']} × {i['qty']} = {fmt(i['price'] * i['qty'])}" for i in items)
    where_cash = "kassada" if zone["pickup"] else "dastavchikka"
    pay_text = (f"➗ Qisman: 💳 karta {fmt(card_amount)} (chek kutilmoqda) + 💵 naqd {fmt(cash_part)} ({where_cash})" if is_split
                else "💳 Kartaga o'tkazma (chek kutilmoqda)" if by_card else "💵 Naqd")
    fee_label = "Olib ketish" if zone["pickup"] else "Yetkazib berish"
    fee_line = "Olib ketadi (yetkazish yo'q)" if zone["pickup"] else f"Yetkazib berish ({zone['name']}): {fmt(delivery)}"
    if zone["pickup"]:
        place = f"Manzil: {address}\n"
    elif address == zone["name"]:  # manzil so'ralmagan: faqat tanlangan hudud
        place = f"Hudud: {zone['name']}\n"
    else:
        place = f"Manzil: {address}\nHudud: {zone['name']}\n"
    text = (f"{title} #{oid}\n\n{lines}\n{fee_line}\n\nJami: {fmt(total)}\nTo'lov: {pay_text}\n"
            f"Ism: {user['name']}\nTelefon: {user['phone']}\n{place}")
    if comment:
        text += f"Izoh: {comment}\n"
    text += f"Telegram: @{message.from_user.username or uid}"
    await bot.send_message(ADMIN_CHAT_ID, text)

    done = "Buyurtmangiz o'zgartirildi! ✏️" if edit_id else "Buyurtmangiz qabul qilindi! 🌭"
    mine = "🧾 Buyurtmangiz:\n" + lines + "\n"
    queue_text = ("Sizdan oldin buyurtma yo'q, navbat sizniki! 🎉" if ahead == 0
                  else f"Sizdan oldin {ahead} ta buyurtma bor, siz {ahead + 1}-chisiz.")
    if by_card and CARD_NUMBER:
        await message.answer(
            f"{done}\n{queue_text}\n\n{html.escape(mine)}\nMahsulotlar: {fmt(subtotal)}\n{fee_label}: {fmt(delivery)}\nJami: {fmt(total)}\n\n"
            + (f"➗ <b>Qisman to'lov</b>\n💳 Kartaga o'tkazing: <b>{fmt(card_amount)}</b>\n💵 Qolgan <b>{fmt(cash_part)}</b> ni {where_cash} naqd berasiz.\n"
               if is_split else f"To'lov summasi: <b>{fmt(total)}</b>\n")
            + f"Karta raqami (bosib nusxalang):\n<code>{html.escape(CARD_NUMBER)}</code>\n"
            f"Karta egasi: {html.escape(CARD_OWNER)}\n\n"
            + (f"Faqat <b>{fmt(card_amount)}</b> o'tkazib, " if is_split else "Pulni o'tkazgach, ")
            + "to'lov chekini (skrinshot) shu chatga yuboring.",
            parse_mode="HTML", reply_markup=kb_for(uid))
    elif by_card:
        await message.answer(f"{done}\n{queue_text}\n\n{mine}\n"
                             + (f"Qisman to'lov: kartaga {fmt(card_amount)}, qolgan {fmt(cash_part)} naqd ({where_cash}).\n" if is_split else "")
                             + "Operator karta raqamini yuboradi.", reply_markup=kb_for(uid))
    else:
        await message.answer(f"{done}\n{queue_text}\n\n{mine}\nJami: {fmt(total)}{'' if zone['pickup'] else ' (yetkazib berish bilan)'}. Tez orada bog'lanamiz. "
                             "Tayyorlash boshlanmaguncha buyurtmani tahrirlashingiz yoki bekor qilishingiz mumkin.",
                             reply_markup=kb_for(uid))
    if by_card and not is_split and delivery > 0 and not zone["pickup"]:
        # Mijoz faqat taom pulini kartaga o'tkazib, yetkazish pulini dastavchikka naqd bermoqchi bo'lishi mumkin
        await message.answer(
            "🚚 Yetkazib berish pulini ({}) dastavchikka naqd bermoqchimisiz? Unda kartaga faqat mahsulotlar ({}) o'tkaziladi.".format(
                fmt(delivery), fmt(subtotal)),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="💵 Yetkazishni dastavchikka naqd beraman", callback_data=f"dcash:{oid}:1")]]))


# ---- Mijozning buyurtmalari va tarixi ----
ORDER_STATUS_UZ = {"new": "🆕 Qabul qilindi", "cooking": "👨‍🍳 Tayyorlanmoqda", "delivering": "🛵 Yo'lda",
                   "done": "✅ Yetkazildi", "completed": "✅ Yakunlandi", "cancelled": "❌ Bekor qilingan"}
MON_UZ = ["yan", "fev", "mar", "apr", "may", "iyun", "iyul", "avg", "sen", "okt", "noy", "dek"]


def order_when(created):
    try:
        d = datetime.strptime(str(created)[:19], "%Y-%m-%d %H:%M:%S")
        return f"{d.day}-{MON_UZ[d.month - 1]}, {d:%H:%M}"
    except Exception:
        return str(created)[:16]


def order_card(r, full=True):
    """r: (id, created, items, total, pay, address, status, delivery, delivery_cash, card_amount)"""
    oid, created, items, total, pay, address, status, delivery, dcash, card_amount = r
    try:
        items = json.loads(items)
    except Exception:
        items = []
    head = f"🧾 Buyurtma #{oid} · {order_when(created)}\n{ORDER_STATUS_UZ.get(status, status)}"
    if full:
        body = "\n".join(f"• {i['name']} × {i['qty']} = {fmt(i['price'] * i['qty'])}" for i in items)
        if pay != "card":
            pay_t = "💵 Naqd"
        elif card_amount:
            pay_t = f"➗ Qisman: 💳 {fmt(card_amount)} + 💵 {fmt(total - card_amount)} naqd"
        else:
            pay_t = "💳 Karta (yetkazish naqd)" if dcash else "💳 Karta"
        fee = f"\nYetkazib berish: {fmt(delivery)}" if delivery else ""
        return f"{head}\n{body}{fee}\nJami: {fmt(total)} · {pay_t}"
    short = ", ".join(f"{i['name']} ×{i['qty']}" for i in items)
    return f"{head}\n{short}\nJami: {fmt(total)}"


@dp.message(Command("buyurtmalarim"))
@dp.message(F.text == "🧾 Buyurtmalarim")
async def my_orders(message: Message):
    uid = message.from_user.id
    if not get_user(uid):
        await message.answer("Avval /start bosib ro'yxatdan o'ting.")
        return
    cols = "id, created, items, total, pay, address, status, COALESCE(delivery, 0), COALESCE(delivery_cash, 0), COALESCE(card_amount, 0)"
    cur = db.execute(f"SELECT {cols} FROM orders WHERE uid=? AND status IN ('new','cooking','delivering') ORDER BY id DESC",
                     (uid,)).fetchall()
    old = db.execute(f"SELECT {cols} FROM orders WHERE uid=? AND status NOT IN ('new','cooking','delivering') "
                     "ORDER BY id DESC LIMIT 10", (uid,)).fetchall()
    if not cur and not old:
        await message.answer("Hali buyurtma bermagansiz. Pastdagi «🌭 Buyurtma berish» tugmasini bosing.", reply_markup=kb_for(uid))
        return
    if cur:
        await message.answer("📍 Hozirgi buyurtmangiz:\n\n" + "\n\n".join(order_card(r) for r in cur), reply_markup=kb_for(uid))
    else:
        await message.answer("Hozir faol buyurtmangiz yo'q.", reply_markup=kb_for(uid))
    if old:
        await message.answer("📜 Oldingi buyurtmalar (oxirgi 10 ta):\n\n" + "\n\n".join(order_card(r, full=False) for r in old))

# ---- Mijoz buyurtmani bekor qilishi ----
@dp.message(Command("bekor"))
@dp.message(F.text == "❌ Buyurtmani bekor qilish")
async def ask_cancel(message: Message):
    o = active_order(message.from_user.id)
    if not o:
        await message.answer("Bekor qilinadigan buyurtma yo'q.", reply_markup=kb_for(message.from_user.id))
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Ha, bekor qilish", callback_data=f"cancel:yes:{o['id']}"),
        InlineKeyboardButton(text="Yo'q", callback_data="cancel:no:0"),
    ]])
    await message.answer(f"Buyurtma #{o['id']} ({fmt(o['total'])}) bekor qilinsinmi?", reply_markup=kb)


@dp.callback_query(F.data.startswith("cancel:"))
async def do_cancel(cb: CallbackQuery):
    _, answer, oid = cb.data.split(":")
    if answer == "no":
        await cb.message.edit_text("Buyurtma saqlab qolindi.")
        await cb.answer()
        return
    uid, oid = cb.from_user.id, int(oid)
    row = db.execute("SELECT uid, status, pay FROM orders WHERE id=?", (oid,)).fetchone()
    if not row or row[0] != uid:
        await cb.answer()
        return
    if row[1] != "new":
        await cb.message.edit_text("Buyurtma allaqachon tayyorlanmoqda, endi bekor qilib bo'lmaydi. "
                                   "Operator bilan bog'laning." + admin.operator_line(db))
        await cb.answer()
        return
    db.execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
    old = db.execute("SELECT items FROM orders WHERE id=?", (oid,)).fetchone()
    if old:
        admin.patir_change(db, admin.patir_count(json.loads(old[0] or "[]")))  # patir omborga qaytadi
    db.execute("DELETE FROM pending WHERE uid=?", (uid,))
    db.commit()
    await cb.message.edit_text(f"Buyurtma #{oid} bekor qilindi.")
    await bot.send_message(uid, "Yangi buyurtma berishingiz mumkin.", reply_markup=kb_for(uid))
    user = get_user(uid)
    await bot.send_message(ADMIN_CHAT_ID, f"❌ Mijoz buyurtma #{oid} ni bekor qildi.\n"
                                          f"{user['name']}, {user['phone']}\n"
                                          f"To'lov turi: {'💳 Karta' if row[2] == 'card' else '💵 Naqd'}")
    await admin.notify_queue(db, bot)
    await cb.answer()


# ---- Mijoz buyurtmani qabul qildi ----
@dp.callback_query(F.data.startswith("recv:"))
async def on_received(cb: CallbackQuery):
    oid = int(cb.data.split(":")[1])
    row = db.execute("SELECT uid, status FROM orders WHERE id=?", (oid,)).fetchone()
    if not row or row[0] != cb.from_user.id:
        await cb.answer()
        return
    await cb.message.edit_text("✅ Rahmat! Buyurtmani qabul qilganingiz tasdiqlandi.")
    if row[1] == "done":
        db.execute("UPDATE orders SET status='completed' WHERE id=?", (oid,))
        db.commit()
        await bot.send_message(cb.from_user.id, "Xizmatimizni baholang, fikringiz biz uchun muhim:",
                               reply_markup=admin.rating_kb(oid))
    await cb.answer()


# ---- Baho ----
@dp.callback_query(F.data.startswith("rate:"))
async def on_rate(cb: CallbackQuery):
    _, oid, n = cb.data.split(":")
    oid, n = int(oid), int(n)
    row = db.execute("SELECT uid, rating FROM orders WHERE id=?", (oid,)).fetchone()
    if not row or row[0] != cb.from_user.id or not 1 <= n <= 5:
        await cb.answer()
        return
    if row[1]:
        await cb.answer("Baho allaqachon qabul qilingan.")
        return
    db.execute("UPDATE orders SET rating=? WHERE id=?", (n, oid))
    db.commit()
    await cb.message.edit_text(f"Rahmat! Bahoyingiz: {'⭐' * n}")
    if n <= 3:
        user = get_user(row[0])
        await bot.send_message(ADMIN_CHAT_ID, f"⚠️ Buyurtma #{oid} uchun past baho: {'⭐' * n}\n"
                                              f"{user['name']}, {user['phone']}")
    await cb.answer()


# ---- Yetkazish pulini dastavchikka naqd berish (karta to'lovida) ----
@dp.callback_query(F.data.startswith("dcash:"))
async def on_delivery_cash(cb: CallbackQuery):
    _, oid, flag = cb.data.split(":")
    oid, on = int(oid), flag == "1"
    uid = cb.from_user.id
    o = db.execute("SELECT uid, status, pay, total, delivery, COALESCE(card_amount, 0) FROM orders WHERE id=?", (oid,)).fetchone()
    if o and o[5] > 0:
        await cb.answer("Bu buyurtmada qisman to'lov tanlangan. O'zgartirish uchun buyurtmani tahrirlang.", show_alert=True)
        return
    if not o or o[0] != uid or o[2] != "card" or o[1] not in ("new", "cooking"):
        await cb.answer("Bu buyurtma uchun o'zgartirib bo'lmaydi.", show_alert=True)
        return
    total, delivery = o[3], o[4] or 0
    pay_amount = total - delivery if on else total
    db.execute("UPDATE orders SET delivery_cash=? WHERE id=?", (1 if on else 0, oid))
    db.execute("INSERT OR REPLACE INTO pending VALUES (?,?)", (uid, pay_amount))
    db.commit()
    if on:
        text = (f"✅ Yaxshi. Kartaga faqat <b>{fmt(pay_amount)}</b> (mahsulotlar) o'tkazing.\n"
                f"Yetkazib berish pulini ({fmt(delivery)}) dastavchikka naqd berasiz.")
        btn = InlineKeyboardButton(text="↩️ Hammasini kartaga o'tkazaman", callback_data=f"dcash:{oid}:0")
    else:
        text = f"Hammasi kartada: <b>{fmt(total)}</b> (yetkazib berish bilan) o'tkazing."
        btn = InlineKeyboardButton(text="💵 Yetkazishni dastavchikka naqd beraman", callback_data=f"dcash:{oid}:1")
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn]]))
    await cb.answer()
    try:
        await bot.send_message(ADMIN_CHAT_ID,
                               (f"💵 Buyurtma #{oid}: mijoz yetkazish pulini ({fmt(delivery)}) dastavchikka naqd beradi, "
                                f"kartaga faqat {fmt(pay_amount)} o'tkazadi." if on else
                                f"💳 Buyurtma #{oid}: mijoz fikrini o'zgartirdi, hammasini ({fmt(total)}) kartaga o'tkazadi."))
    except Exception:
        pass


# ---- To'lov cheki ----
@dp.message(F.photo | F.document)
async def on_receipt(message: Message):
    user = get_user(message.from_user.id)
    if not user:
        return
    uid = message.from_user.id
    row = db.execute("SELECT total FROM pending WHERE uid=?", (uid,)).fetchone()
    expected = f"\nKutilgan summa: {fmt(row[0])}" if row else ""
    note = (message.caption or "").strip()[:300]  # mijoz chek tagiga yozgan izoh (masalan: «dastavka pulini dastavchikka beraman»)
    caption = f"🧾 To'lov cheki\nIsm: {user['name']}\nTelefon: {user['phone']}{expected}"
    if note:
        caption += f"\n💬 Mijoz izohi: {note}"
        db.execute("UPDATE orders SET pay_note=? WHERE id=(SELECT MAX(id) FROM orders WHERE uid=? AND pay='card' "
                   "AND status != 'cancelled')", (note, uid))
        db.commit()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"pay:ok:{uid}")],
        [InlineKeyboardButton(text="⚠️ Kam to'langan", callback_data=f"pay:less:{uid}"),
         InlineKeyboardButton(text="❌ Noto'g'ri chek", callback_data=f"pay:bad:{uid}")],
    ])
    if message.photo:
        file_id, mime = message.photo[-1].file_id, "image/jpeg"
    else:
        file_id, mime = message.document.file_id, message.document.mime_type or "application/octet-stream"
    last = db.execute("SELECT MAX(id) FROM orders WHERE uid=? AND pay='card' AND status != 'cancelled'", (uid,)).fetchone()
    rid = pay.add_receipt(db, uid, last[0] if last else None, file_id, mime, note)
    sent = await message.copy_to(ADMIN_CHAT_ID, caption=caption, reply_markup=kb)
    pay.set_admin_message(db, rid, sent.message_id, caption)
    await message.answer("Chek qabul qilindi, rahmat! Operator to'lovni tekshirib, tasdiqlaydi.")


REPLIES = {
    "ok": ("✅ To'lovingiz tasdiqlandi, rahmat! Buyurtmangiz tayyorlanmoqda. 🌭", "✅ Tasdiqlandi"),
    "less": ("⚠️ O'tkazilgan summa yetarli emas. Iltimos, yetishmayotgan qismini o'tkazib, "
             "yangi chekni shu chatga yuboring.", "⚠️ Kam to'langan, mijozga xabar yuborildi"),
    "bad": ("❌ Chekni tasdiqlab bo'lmadi. Iltimos, to'g'ri to'lov chekini qayta yuboring.",
            "❌ Noto'g'ri chek, mijozga xabar yuborildi"),
}


@dp.callback_query(F.data.startswith("pay:"))
async def on_pay_decision(callback: CallbackQuery):
    if callback.message.chat.id != ADMIN_CHAT_ID:
        await callback.answer()
        return
    _, action, uid = callback.data.split(":")
    uid = int(uid)
    ok, status = await pay.decide(db, bot, ADMIN_CHAT_ID, uid, action, skip_msg_id=callback.message.message_id)
    if not ok:
        await callback.answer(status, show_alert=True)
        return
    await callback.message.edit_caption(caption=f"{callback.message.caption}\n\n{status}", reply_markup=None)
    await callback.answer("Mijozga xabar yuborildi")


async def main():
    print("Bot ishga tushdi: v11 (ish vaqti va xabar yuborish)")
    await admin.run(db, bot, kb_for)
    try:  # Telegramdagi «Menyu» tugmasi: buyruqlar ro'yxati
        await bot.set_my_commands(MENU_COMMANDS)
        await bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    except Exception as e:
        print("Menyu o'rnatilmadi:", e)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())