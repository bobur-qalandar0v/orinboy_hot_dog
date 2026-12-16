"""
Dastavchiklar (kuryerlar) tizimi: ro'yxatdan o'tish, kirish, navbatdagi yetkazishlar ro'yxati,
holatlarni o'zgartirish (Tayyorlanmoqda → Yo'lda → Yetkazildi). admin.py ichidan ulanadi.
"""
import hmac
import json
import os
import re
import secrets
import sqlite3
import time

from aiohttp import web

import zal

BASE = os.path.dirname(os.path.abspath(__file__))
COURIER_HTML = os.path.join(BASE, "courier.html")
SESSION_SECONDS = 30 * 24 * 3600
fails = {}
# Dastavchik faqat shu o'tishlarni qila oladi (bekor qilish va orqaga qaytish yo'q)
STEPS = {"new": "cooking", "cooking": "delivering", "delivering": "done"}


def init_courier(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS couriers(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, phone TEXT,
        login TEXT UNIQUE, salt TEXT, pwhash TEXT, pw_plain TEXT, car_number TEXT, car_model TEXT,
        status TEXT DEFAULT 'pending', created TEXT);
    CREATE TABLE IF NOT EXISTS courier_sessions(token TEXT PRIMARY KEY, courier_id INTEGER, created INTEGER);
    """)
    for _sql in ("ALTER TABLE orders ADD COLUMN courier_id INTEGER", "ALTER TABLE orders ADD COLUMN done_at TEXT",
                 "ALTER TABLE orders ADD COLUMN delivery_cash INTEGER DEFAULT 0", "ALTER TABLE orders ADD COLUMN pay_note TEXT",
                 "ALTER TABLE orders ADD COLUMN card_amount INTEGER DEFAULT 0",
                 "ALTER TABLE couriers ADD COLUMN lat REAL", "ALTER TABLE couriers ADD COLUMN lng REAL",
                 "ALTER TABLE couriers ADD COLUMN acc REAL", "ALTER TABLE couriers ADD COLUMN loc_at INTEGER"):
        try:
            db.execute(_sql)
        except sqlite3.OperationalError:
            pass
    db.commit()


def err(msg, status=400):
    return web.json_response({"error": msg}, status=status)


def add_routes(app, db, now, change_status, guard):
    def rows(sql, args=()):
        cur = db.execute(sql, args)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    def courier_from(request):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise web.HTTPUnauthorized()
        r = db.execute("SELECT c.id, c.name, c.phone, c.car_model, c.car_number, c.status, s.created "
                       "FROM courier_sessions s JOIN couriers c ON c.id = s.courier_id WHERE s.token=?",
                       (header[7:],)).fetchone()
        if not r or r[5] != "approved" or time.time() - r[6] > SESSION_SECONDS:
            raise web.HTTPUnauthorized()
        return {"id": r[0], "name": r[1], "phone": r[2], "car": f"{r[3]} {r[4]}".strip()}

    # ------------------------- dastavchik tomoni -------------------------
    async def page(request):
        return web.FileResponse(COURIER_HTML)

    async def register(request):
        d = await request.json()
        name = str(d.get("name", "")).strip()[:60]
        digits = re.sub(r"\D", "", str(d.get("phone", "")))
        if len(digits) == 9:
            digits = "998" + digits
        login = str(d.get("login", "")).strip().lower()
        pw = str(d.get("password", ""))
        car_number = re.sub(r"\s+", " ", str(d.get("car_number", "")).strip().upper())[:15]
        car_model = str(d.get("car_model", "")).strip()[:40]
        if len(name) < 3:
            return err("Ism va familiyangizni to'liq yozing.")
        if len(digits) != 12 or not digits.startswith("998"):
            return err("Telefon raqami noto'g'ri. Masalan: +998 90 123 45 67")
        if not re.fullmatch(r"[a-z0-9_.]{3,20}", login):
            return err("Login 3–20 ta belgi bo'lsin: kichik lotin harflari, raqam, nuqta yoki pastki chiziq.")
        if len(pw) < 6:
            return err("Parol kamida 6 ta belgidan iborat bo'lsin.")
        if len(car_number) < 4:
            return err("Mashina davlat raqamini yozing. Masalan: 01 A 123 BC")
        if len(car_model) < 2:
            return err("Mashina rusumini yozing. Masalan: Chevrolet Nexia")
        if db.execute("SELECT COUNT(*) FROM couriers WHERE status='pending'").fetchone()[0] >= 30:
            return err("Hozircha ro'yxatdan o'tish yopiq. Admin bilan bog'laning.", 429)
        if db.execute("SELECT 1 FROM couriers WHERE login=?", (login,)).fetchone():
            return err("Bu login band. Boshqasini tanlang.", 409)
        salt, h = zal.hash_pw(pw)
        db.execute("INSERT INTO couriers(name, phone, login, salt, pwhash, pw_plain, car_number, car_model, created) "
                   "VALUES (?,?,?,?,?,?,?,?,?)",
                   (name, "+" + digits, login, salt, h, pw, car_number, car_model, now().strftime("%Y-%m-%d %H:%M:%S")))
        db.commit()
        return web.json_response({"ok": True})

    async def login(request):
        d = await request.json()
        login_, pw = str(d.get("login", "")).strip().lower(), str(d.get("password", ""))
        recent = [t for t in fails.get(login_, []) if time.time() - t < 600]
        if len(recent) >= 5:
            return err("Juda ko'p urinish. 10 daqiqadan keyin qayta urinib ko'ring.", 429)
        r = db.execute("SELECT id, name, salt, pwhash, status FROM couriers WHERE login=?", (login_,)).fetchone()
        if not r or not hmac.compare_digest(zal.hash_pw(pw, r[2])[1], r[3]):
            fails[login_] = recent + [time.time()]
            return err("Login yoki parol noto'g'ri.", 401)
        if r[4] == "pending":
            return err("Hisobingiz hali admin tomonidan tasdiqlanmagan.", 403)
        if r[4] != "approved":
            return err("Hisobingiz bloklangan. Admin bilan bog'laning.", 403)
        fails.pop(login_, None)
        db.execute("DELETE FROM courier_sessions WHERE created < ?", (int(time.time()) - SESSION_SECONDS,))
        token = secrets.token_urlsafe(32)
        db.execute("INSERT INTO courier_sessions VALUES (?,?,?)", (token, r[0], int(time.time())))
        db.commit()
        return web.json_response({"token": token, "name": r[1]})

    SELECT = ("SELECT o.id, o.created, o.items, o.total, o.delivery, o.pay, COALESCE(o.delivery_cash, 0) AS delivery_cash, COALESCE(o.card_amount, 0) AS card_amount, o.pay_note, o.address, o.zone, o.comment, o.status, "
              "o.courier_id, u.name AS customer, u.phone AS phone, c.name AS courier, "
              "TRIM(COALESCE(c.car_model,'') || ' ' || COALESCE(c.car_number,'')) AS car "
              "FROM orders o LEFT JOIN users u ON u.id = o.uid LEFT JOIN couriers c ON c.id = o.courier_id "
              "LEFT JOIN zones z ON z.id = o.zone_id ")

    def pay_split(total, fee, pay, dcash, card_amount=0):
        """(tur, dastavchik naqd olgan summa, naqd olingan yetkazish haqi).
        Naqd buyurtma: hammasi naqd. Karta: pul restoranga tushgan; faqat mijoz yetkazish pulini
        dastavchikka naqd bergan bo'lsa (delivery_cash), shu summa dastavchikning qo'lida.
        Qisman to'lov (card_amount > 0): jami - karta qismi dastavchikda naqd; u avval yetkazish haqini qoplaydi."""
        if pay != "card":
            return "cash", total, fee
        if card_amount and 0 < card_amount < total:
            cash = total - card_amount
            return "card", cash, min(fee, cash)
        if dcash:
            return "card", fee, fee
        return "card", 0, 0

    def c_stats(cid):
        """Dastavchik yetkazgan (done/completed) barcha buyurtmalar: soni, umumiy summa, shundan yetkazish haqi."""
        out = {"count": 0, "total": 0, "fees": 0,
               "cash": {"count": 0, "total": 0, "fees": 0}, "card": {"count": 0, "total": 0, "fees": 0}}
        # To'lov turi bo'yicha: naqd (mijozdan dastavchik oladi) va Click/karta (pul restoranga tushgan, yetkazish haqi keyin hisob-kitob qilinadi)
        for total, fee, pay, dcash, camt in db.execute(
                "SELECT total, COALESCE(delivery, 0), pay, COALESCE(delivery_cash, 0), COALESCE(card_amount, 0) FROM orders "
                "WHERE courier_id=? AND status IN ('done','completed')", (cid,)).fetchall():
            kind, cash_part, fee_cash = pay_split(total or 0, fee, pay, dcash, camt)
            b = out[kind]
            b["count"] += 1
            b["total"] += total or 0
            b["fees"] += fee
            b["cash"] = b.get("cash", 0) + cash_part                    # dastavchik mijozdan naqd olgan summa
            b["fees_card"] = b.get("fees_card", 0) + (fee - fee_cash)  # Click orqali to'langan yetkazish haqi (hisob-kitob)
            out["count"] += 1
            out["total"] += total or 0
            out["fees"] += fee
        return out

    async def c_history(request):
        """Dastavchikning kunlar bo'yicha tarixi: har kun nechta buyurtma, umumiy summa, yetkazish haqi. Hech narsa o'chmaydi."""
        me = courier_from(request)
        rs = db.execute(
            "SELECT o.id, COALESCE(o.done_at, o.created) AS t, COALESCE(o.zone, ''), o.total, COALESCE(o.delivery, 0), "
            "CASE WHEN o.pay='card' THEN 'card' ELSE 'cash' END, COALESCE(o.delivery_cash, 0), COALESCE(o.card_amount, 0) "
            "FROM orders o WHERE o.courier_id=? AND o.status IN ('done','completed') "
            "ORDER BY COALESCE(o.done_at, o.created) DESC, o.id DESC LIMIT 3000", (me["id"],)).fetchall()
        days, idx = [], {}
        for oid, t, zone, total, fee, pay, dcash, camt in rs:
            d = str(t)[:10]
            if d not in idx:
                idx[d] = {"date": d, "count": 0, "total": 0, "fees": 0, "orders": [],
                          "cash": {"count": 0, "total": 0, "fees": 0}, "card": {"count": 0, "total": 0, "fees": 0}}
                days.append(idx[d])
            x = idx[d]
            x["count"] += 1
            x["total"] += total or 0
            x["fees"] += fee or 0
            _, cash_part, fee_cash = pay_split(total or 0, fee or 0, pay, dcash, camt)
            b = x[pay]
            b["count"] += 1
            b["total"] += total or 0
            b["fees"] += fee or 0
            b["cash"] = b.get("cash", 0) + cash_part
            b["fees_card"] = b.get("fees_card", 0) + (fee or 0) - fee_cash
            x["orders"].append({"id": oid, "time": str(t)[11:16], "zone": zone, "total": total or 0, "fee": fee or 0,
                                "pay": pay, "dcash": dcash, "card_amount": camt, "cash": cash_part})
        return web.json_response({"today": now().strftime("%Y-%m-%d"), "days": days})

    async def c_orders(request):
        me = courier_from(request)
        active = rows(SELECT + "WHERE o.status IN ('new','cooking','delivering') AND COALESCE(z.pickup,0)=0 ORDER BY o.id")
        mine = rows(SELECT + "WHERE o.courier_id=? AND o.status IN ('done','completed') ORDER BY o.id DESC LIMIT 20", (me["id"],))
        for o in active + mine:
            o["items"] = json.loads(o["items"])
        return web.json_response({"courier": me, "active": active, "mine": mine, "stats": c_stats(me["id"])})

    async def c_status(request):
        me = courier_from(request)
        oid = int(request.match_info["id"])
        status = (await request.json()).get("status")
        row = db.execute("SELECT status, courier_id FROM orders WHERE id=?", (oid,)).fetchone()
        if not row:
            return err("Buyurtma topilmadi.", 404)
        if STEPS.get(row[0]) != status:
            return err("Bu buyurtma holati allaqachon o'zgargan. Ro'yxat yangilanadi.", 409)
        if row[1] not in (None, me["id"]):
            return err("Bu buyurtmani boshqa dastavchik olgan.", 409)
        db.execute("UPDATE orders SET courier_id=? WHERE id=?", (me["id"], oid))  # birinchi bosgan dastavchikka tegadi
        db.commit()
        try:
            await change_status(oid, status)
        except ValueError as e:
            return err(str(e), 409)
        return web.json_response({"ok": True})

    async def c_me(request):
        me = courier_from(request)
        return web.json_response(rows(
            "SELECT name, phone, login, car_model, car_number, created, status, "
            "(SELECT COUNT(*) FROM orders o WHERE o.courier_id = couriers.id AND o.status IN ('done','completed')) "
            "AS delivered FROM couriers WHERE id=?", (me["id"],))[0])

    async def c_location(request):
        """Dastavchik sayti (ochiq turganda) joylashuvini yuboradi. Admin xaritada ko'radi."""
        me = courier_from(request)
        d = await request.json()
        try:
            lat, lng = float(d.get("lat")), float(d.get("lng"))
            acc = float(d.get("acc") or 0)
        except (TypeError, ValueError):
            return err("Joylashuv noto'g'ri.")
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            return err("Joylashuv noto'g'ri.")
        db.execute("UPDATE couriers SET lat=?, lng=?, acc=?, loc_at=? WHERE id=?", (lat, lng, acc, int(time.time()), me["id"]))
        db.commit()
        return web.json_response({"ok": True})

    async def c_me_update(request):
        me = courier_from(request)
        d = await request.json()
        digits = re.sub(r"\D", "", str(d.get("phone", "")))
        if len(digits) == 9:
            digits = "998" + digits
        car_number = re.sub(r"\s+", " ", str(d.get("car_number", "")).strip().upper())[:15]
        car_model = str(d.get("car_model", "")).strip()[:40]
        if len(digits) != 12 or not digits.startswith("998"):
            return err("Telefon raqami noto'g'ri. Masalan: +998 90 123 45 67")
        if len(car_number) < 4:
            return err("Mashina davlat raqamini yozing. Masalan: 01 A 123 BC")
        if len(car_model) < 2:
            return err("Mashina rusumini yozing. Masalan: Chevrolet Nexia")
        db.execute("UPDATE couriers SET phone=?, car_number=?, car_model=? WHERE id=?",
                   ("+" + digits, car_number, car_model, me["id"]))
        db.commit()
        return web.json_response({"ok": True})

    async def c_password(request):
        me = courier_from(request)
        d = await request.json()
        old, new = str(d.get("old", "")), str(d.get("new", ""))
        salt, h = db.execute("SELECT salt, pwhash FROM couriers WHERE id=?", (me["id"],)).fetchone()
        if not hmac.compare_digest(zal.hash_pw(old, salt)[1], h):
            return err("Joriy parol noto'g'ri.", 403)
        if len(new) < 6:
            return err("Yangi parol kamida 6 ta belgidan iborat bo'lsin.")
        salt, h = zal.hash_pw(new)
        db.execute("UPDATE couriers SET salt=?, pwhash=?, pw_plain=? WHERE id=?", (salt, h, new, me["id"]))
        db.execute("DELETE FROM courier_sessions WHERE courier_id=? AND token != ?",
                   (me["id"], request.headers["Authorization"][7:]))
        db.commit()
        return web.json_response({"ok": True})

    # ------------------------- admin tomoni -------------------------
    def courier_orders(cid):
        """Dastavchikning faol buyurtmalari va bugun yetkazganlari (admin kuzatuvi uchun)."""
        out = []
        for r in rows(SELECT + "WHERE o.courier_id=? AND (o.status IN ('new','cooking','delivering') "
                      "OR (o.status IN ('done','completed') AND DATE(COALESCE(o.done_at, o.created)) = DATE('now','+5 hours'))) "
                      "ORDER BY o.id DESC LIMIT 20", (cid,)):
            try:
                items = json.loads(r["items"] or "[]")
            except Exception:
                items = []
            out.append({"id": r["id"], "status": r["status"], "created": r["created"], "address": r["address"],
                        "zone": r["zone"], "customer": r["customer"], "phone": r["phone"], "total": r["total"],
                        "pay": r["pay"], "delivery_cash": r["delivery_cash"], "card_amount": r["card_amount"], "delivery": r["delivery"],
                        "comment": r["comment"], "pay_note": r["pay_note"],
                        "items": ", ".join(f"{i.get('name', '')} ×{i.get('qty', 1)}" for i in items)})
        return out

    async def a_couriers(request):
        data = rows(
            "SELECT c.id, c.name, c.phone, c.login, c.pw_plain AS password, c.car_number, c.car_model, c.status, "
            "c.created, c.lat, c.lng, c.acc, c.loc_at, "
            "(SELECT group_concat(o.id || ':' || o.status) FROM orders o WHERE o.courier_id = c.id "
            "AND o.status IN ('new','cooking','delivering')) AS active, "
            "(SELECT COUNT(*) FROM orders o WHERE o.courier_id = c.id AND o.status IN ('done','completed')) "
            "AS delivered, (SELECT COALESCE(SUM(o.total), 0) FROM orders o WHERE o.courier_id = c.id "
            "AND o.status IN ('done','completed')) AS earned, "
            "(SELECT COALESCE(SUM(CASE WHEN COALESCE(o.card_amount, 0) > 0 THEN MAX(COALESCE(o.delivery, 0) - (o.total - o.card_amount), 0) "
            "WHEN COALESCE(o.delivery_cash, 0) = 0 THEN COALESCE(o.delivery, 0) ELSE 0 END), 0) "
            "FROM orders o WHERE o.courier_id = c.id AND o.pay = 'card' "
            "AND o.status IN ('done','completed')) AS card_fees, "
            "(SELECT COALESCE(SUM(CASE WHEN COALESCE(o.pay, '') != 'card' THEN o.total WHEN COALESCE(o.card_amount, 0) > 0 THEN o.total - o.card_amount "
            "ELSE COALESCE(o.delivery, 0) END), 0) "
            "FROM orders o WHERE o.courier_id = c.id AND (COALESCE(o.pay, '') != 'card' OR COALESCE(o.delivery_cash, 0) = 1 OR COALESCE(o.card_amount, 0) > 0) "
            "AND o.status IN ('done','completed')) AS cash_total FROM couriers c ORDER BY c.id DESC")
        for c in data:
            c["orders"] = courier_orders(c["id"])
        return web.json_response(data)

    async def a_status(request):
        guard(request)
        cid, status = int(request.match_info["id"]), (await request.json()).get("status")
        if status not in ("approved", "pending", "blocked"):
            raise web.HTTPBadRequest()
        db.execute("UPDATE couriers SET status=? WHERE id=?", (status, cid))
        if status != "approved":
            db.execute("DELETE FROM courier_sessions WHERE courier_id=?", (cid,))
        db.commit()
        return web.json_response({"ok": True})

    async def a_password(request):
        guard(request)
        cid = int(request.match_info["id"])
        try:
            pw = str((await request.json()).get("password", "")).strip()
        except Exception:
            pw = ""
        if pw and len(pw) < 6:
            return err("Parol kamida 6 ta belgidan iborat bo'lsin.")
        if not pw:
            pw = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(8))
        salt, h = zal.hash_pw(pw)
        db.execute("UPDATE couriers SET salt=?, pwhash=?, pw_plain=? WHERE id=?", (salt, h, pw, cid))
        db.execute("DELETE FROM courier_sessions WHERE courier_id=?", (cid,))
        db.commit()
        return web.json_response({"password": pw})

    async def a_delete(request):
        guard(request)
        cid = int(request.match_info["id"])
        db.execute("DELETE FROM courier_sessions WHERE courier_id=?", (cid,))
        db.execute("DELETE FROM couriers WHERE id=?", (cid,))
        db.commit()
        return web.json_response({"ok": True})

    app.add_routes([
        web.get("/courier", page),
        web.post("/api/c/register", register),
        web.post("/api/c/login", login),
        web.get("/api/c/orders", c_orders),
        web.get("/api/c/history", c_history),
        web.post("/api/c/orders/{id}/status", c_status),
        web.get("/api/c/me", c_me),
        web.post("/api/c/me", c_me_update),
        web.post("/api/c/location", c_location),
        web.post("/api/c/password", c_password),
        web.get("/api/couriers", a_couriers),
        web.post("/api/couriers/{id}/status", a_status),
        web.post("/api/couriers/{id}/password", a_password),
        web.delete("/api/couriers/{id}", a_delete),
    ])