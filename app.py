"""BOOSTORA web app (Flask). Uses tested core.py + services.py. SQLite for now; see README limits."""
import hmac, os, secrets, sys
from decimal import Decimal, InvalidOperation
from functools import wraps
from flask import Flask, g, request, session, redirect, render_template, flash, abort, send_from_directory
from markupsafe import Markup, escape
import core, services as S
from core import Err

app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32), DB=os.environ.get("DATABASE_PATH", "boostora.db"),
    UPLOADS=os.environ.get("UPLOAD_DIR", "uploads"), MAX_CONTENT_LENGTH=5 * 1024 * 1024, SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=os.environ.get("HTTPS") == "1", DEV_LINKS=os.environ.get("DEV_MODE") == "1")
CUR = os.environ.get("CURRENCY", "MAD")
CATS = [("instagram", "Instagram", "📸"), ("tiktok", "TikTok", "🎵"), ("youtube", "YouTube", "▶️"), ("facebook", "Facebook", "👍"),
 ("x", "X / Twitter", "𝕏"), ("snapchat", "Snapchat", "👻"), ("telegram", "Telegram", "✈️"), ("twitch", "Twitch", "🎮"), ("kick", "Kick", "🟢"),
 ("spotify", "Spotify", "🎧"), ("soundcloud", "SoundCloud", "☁️"), ("whatsapp", "WhatsApp", "💬"), ("discord", "Discord", "🗨️"),
 ("reddit", "Reddit", "🤖"), ("pinterest", "Pinterest", "📌"), ("linkedin", "LinkedIn", "💼"), ("threads", "Threads", "🧵"),
 ("websites", "Websites", "🌐"), ("apps", "Applications", "📱"), ("offers", "Exclusive offers", "⭐")]
AR = {"Dashboard": "لوحة التحكم", "Services": "الخدمات", "Orders": "الطلبات", "Wallet": "المحفظة", "Deposit": "إيداع", "Support": "الدعم",
 "Notifications": "الإشعارات", "Admin": "الإدارة", "Logout": "خروج", "Login": "دخول", "Register": "تسجيل", "Email": "البريد الإلكتروني",
 "Password": "كلمة المرور", "Points": "النقاط", "Balance": "الرصيد", "Order": "اطلب", "Quantity": "الكمية", "Target URL or username": "الرابط أو اسم المستخدم",
 "Amount": "المبلغ", "Transaction reference": "مرجع العملية", "Proof of payment": "إثبات الدفع", "Subject": "الموضوع", "Message": "الرسالة",
 "Status": "الحالة", "Cancel": "إلغاء", "Approve": "قبول", "Reject": "رفض", "Receipt": "إيصال", "Search services": "ابحث عن خدمة", "Forgot password?": "نسيت كلمة المرور؟",
 "Recipient name": "اسم المستلم", "Payment number": "رقم الدفع", "Save": "حفظ", "Send": "إرسال", "Price": "السعر", "Redeem points": "استبدال النقاط"}

def t(k): return AR.get(k, k) if session.get("lang") == "ar" else k
def money(m): return f"{m / 100:,.2f} {CUR}"
def db():
    if "db" not in g:
        g.db = core.connect(app.config["DB"]); S.init(g.db)
        g.db.execute("CREATE TABLE IF NOT EXISTS service_meta(service_id INTEGER PRIMARY KEY, category TEXT NOT NULL, description TEXT, eta TEXT)")
    return g.db
@app.teardown_appcontext
def close(_):
    d = g.pop("db", None)
    if d: d.close()
def txt(k, d=""):
    r = db().execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone(); return r[0] if r else d
def seed():
    with app.app_context():
        if not db().execute("SELECT 1 FROM services").fetchone():
            for slug, name, _ in CATS:
                i = db().execute("INSERT INTO services(name,price_per_1000,min_qty,max_qty) VALUES(?,?,?,?)", (f"{name} Starter", 150, 100, 10000)).lastrowid
                db().execute("INSERT INTO service_meta VALUES(?,?,?,?)", (i, slug, "Placeholder service - edit price and details in Admin > Services.", "0-24 hours"))
def make_admin(email, pw):
    with app.app_context():
        uid, tok = S.register(db(), email, pw); S.verify_email(db(), tok)
        db().execute("UPDATE credentials SET role='admin' WHERE user_id=?", (uid,)); return uid

@app.before_request
def pre():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and not hmac.compare_digest(request.form.get("csrf", ""), session["csrf"]): abort(400)
    g.user = None
    if "uid" in session:
        g.user = db().execute("SELECT u.id,u.email,u.balance,c.role FROM users u JOIN credentials c ON c.user_id=u.id WHERE u.id=?", (session["uid"],)).fetchone()
        if not g.user: session.pop("uid")
@app.after_request
def hdr(r):
    r.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin"}); return r
@app.context_processor
def ctx():
    return dict(t=t, money=money, rtl=session.get("lang") == "ar", user=g.get("user"), csrf=session["csrf"], cats=CATS,
        perms=S.PERMS.get(g.user["role"], set()) if g.get("user") else set(), unread=S.unread(db(), g.user["id"]) if g.get("user") else 0)

def login_required(f):
    @wraps(f)
    def w(*a, **k): return f(*a, **k) if g.user else redirect("/login")
    return w
def staff(perm):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            if not g.user: return redirect("/login")
            if perm not in S.PERMS.get(g.user["role"], set()): abort(403)
            return f(*a, **k)
        return w
    return deco
def form(title, fields, btn, **kw): return render_template("form.html", title=title, fields=fields, btn=btn, **kw)
def table(title, head, rows, **kw): return render_template("table.html", title=title, head=head, rows=rows, **kw)
def btn(url, label, **hid):
    h = "".join(f'<input type=hidden name="{escape(k)}" value="{escape(v)}">' for k, v in hid.items())
    return Markup(f'<form method=post action="{escape(url)}" class=inl><input type=hidden name=csrf value="{session["csrf"]}">{h}<button class=sm>{escape(t(label))}</button></form>')
def minor(s):
    try: v = int((Decimal(s) * 100).to_integral_value())
    except (InvalidOperation, ValueError): raise Err("invalid amount")
    if v <= 0: raise Err("invalid amount")
    return v
def notice(link):
    if app.config["DEV_LINKS"]: flash("DEV link: " + link, "ok")
    else: print("EMAIL-LINK", link, flush=True)  # TODO: send via SMTP provider

@app.route("/lang/<code>")
def lang(code):
    session["lang"] = "ar" if code == "ar" else "en"
    return redirect(request.referrer if request.referrer and request.referrer.startswith(request.host_url) else "/")

# ---- auth ----
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        try: uid, tok = S.register(db(), request.form.get("email", ""), request.form.get("password", ""))
        except Err as e: flash(str(e), "err")
        else:
            notice(request.host_url + "verify/" + tok); flash("Check your email to verify your account.", "ok"); return redirect("/login")
    return form("Register", [("email", "email", "Email"), ("password", "password", "Password")], "Register", links=[("/login", "Login")])
@app.route("/verify/<tok>")
def verify(tok):
    try: S.verify_email(db(), tok); flash("Email verified. You can log in.", "ok")
    except Err as e: flash(str(e), "err")
    return redirect("/login")
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        try: uid, _ = S.login(db(), request.form.get("email", ""), request.form.get("password", ""))
        except Err as e: flash(str(e), "err")
        else:
            lang_ = session.get("lang"); session.clear(); session.update(uid=uid, csrf=secrets.token_hex(16), lang=lang_); return redirect("/")
    return form("Login", [("email", "email", "Email"), ("password", "password", "Password")], "Login", links=[("/register", "Register"), ("/forgot", "Forgot password?")])
@app.route("/logout", methods=["POST"])
def logout(): session.clear(); return redirect("/login")
@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        tok = S.request_reset(db(), request.form.get("email", ""))
        if tok: notice(request.host_url + "reset/" + tok)
        flash("If the email exists, a reset link was sent.", "ok"); return redirect("/login")
    return form("Forgot password?", [("email", "email", "Email")], "Send")
@app.route("/reset/<tok>", methods=["GET", "POST"])
def reset(tok):
    if request.method == "POST":
        try: S.reset_password(db(), tok, request.form.get("password", "")); flash("Password updated.", "ok"); return redirect("/login")
        except Err as e: flash(str(e), "err")
    return form("Password", [("password", "password", "Password")], "Save")

# ---- user area ----
@app.route("/")
@login_required
def home():
    u = g.user["id"]; one = lambda q: db().execute(q, (u,)).fetchone()[0]
    cards = [("Balance", money(g.user["balance"])), ("Points", S.points(db(), u)), ("Notifications", S.unread(db(), u)), ("Orders", one("SELECT COUNT(*) FROM orders WHERE user_id=?"))]
    return render_template("cards.html", title="Dashboard", cards=cards, home=True)
@app.route("/services")
@login_required
def services():
    cat, q = request.args.get("cat", ""), request.args.get("q", "").strip()
    rows = db().execute("SELECT s.*,m.category,m.description,m.eta FROM services s JOIN service_meta m ON m.service_id=s.id WHERE s.active=1 AND (?='' OR m.category=?) AND (?='' OR s.name LIKE ?)", (cat, cat, q, f"%{q}%")).fetchall()
    return render_template("services.html", rows=rows, cat=cat, q=q)
@app.route("/order/<int:sid>", methods=["GET", "POST"])
@login_required
def order(sid):
    s = db().execute("SELECT s.*,m.description,m.eta FROM services s JOIN service_meta m ON m.service_id=s.id WHERE s.id=? AND s.active=1", (sid,)).fetchone() or abort(404)
    if request.method == "POST":
        try:
            core.place_order(db(), g.user["id"], sid, request.form.get("target", ""), int(request.form.get("qty", "0")))
            S.notify(db(), g.user["id"], f"Order placed: {s['name']}"); flash("Order placed.", "ok"); return redirect("/orders")
        except (Err, ValueError) as e: flash(str(e), "err")
    return form(s["name"], [("target", "text", "Target URL or username"), ("qty", "number", "Quantity")], "Order", calc=s["price_per_1000"],
        info=[(f"#{s['id']}", s["description"] or ""), ("Price", f"{money(s['price_per_1000'])} / 1000"), ("Min / Max", f"{s['min_qty']} / {s['max_qty']}"), ("ETA", s["eta"] or "")])
@app.route("/orders")
@login_required
def orders():
    rows = db().execute("SELECT o.*,s.name FROM orders o JOIN services s ON s.id=o.service_id WHERE o.user_id=? ORDER BY o.id DESC", (g.user["id"],)).fetchall()
    return table("Orders", ["#", "Services", "Target", "Quantity", "Price", "Status", ""], [[o["id"], o["name"], o["target"], o["qty"], money(o["cost"]), o["status"], btn(f"/orders/{o['id']}/cancel", "Cancel") if o["status"] == "pending" else ""] for o in rows])
@app.route("/orders/<int:oid>/cancel", methods=["POST"])
@login_required
def cancel(oid):
    o = db().execute("SELECT user_id FROM orders WHERE id=?", (oid,)).fetchone()
    if not o or o["user_id"] != g.user["id"]: abort(403)
    try: core.cancel_order(db(), oid); flash("Order cancelled and refunded.", "ok")
    except Err as e: flash(str(e), "err")
    return redirect("/orders")
@app.route("/wallet")
@login_required
def wallet():
    rows = db().execute("SELECT * FROM ledger WHERE user_id=? ORDER BY id DESC", (g.user["id"],)).fetchall()
    return table(f"Wallet: {money(g.user['balance'])}", ["#", "Type", "Amount", "Balance"], [[r["id"], r["kind"], money(r["delta"]), money(r["balance_after"])] for r in rows], links=[("/deposit", "Deposit"), ("/points", "Points"), ("/deposits", "Receipt")])
@app.route("/points", methods=["GET", "POST"])
@login_required
def points():
    if request.method == "POST":
        try: S.redeem_points(db(), g.user["id"], int(request.form.get("pts", "0"))); flash("Points redeemed.", "ok"); return redirect("/wallet")
        except (Err, ValueError) as e: flash(str(e), "err")
    return form("Redeem points", [("pts", "number", "Points")], "Redeem points", info=[("Points", S.points(db(), g.user["id"])), ("Min", S.setting(db(), "redeem_min_points", 500))])
@app.route("/notifications")
@login_required
def notifications():
    rows = db().execute("SELECT text FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 100", (g.user["id"],)).fetchall(); S.mark_read(db(), g.user["id"])
    return table("Notifications", ["Message"], [[r["text"]] for r in rows])

# ---- Cash Plus ----
def sniff(b): return b[:4] == b"\x89PNG" and ".png" or b[:2] == b"\xff\xd8" and ".jpg" or b[:4] == b"%PDF" and ".pdf"
@app.route("/deposit", methods=["GET", "POST"])
@login_required
def deposit():
    if request.method == "POST":
        try:
            f = request.files.get("proof"); data = f.read() if f else b""; ext = sniff(data)
            if not ext: raise Err("proof must be PNG, JPG or PDF")
            amt = minor(request.form.get("amount", ""))
            if not int(txt("cashplus_enabled", "1")): raise Err("Cash Plus is disabled")
            name = secrets.token_hex(16) + ext; os.makedirs(app.config["UPLOADS"], exist_ok=True)
            dep = core.request_cashplus_deposit(db(), g.user["id"], amt, request.form.get("reference", ""), name)
            open(os.path.join(app.config["UPLOADS"], name), "wb").write(data)
            S.open_ticket(db(), g.user["id"], "Deposit", f"Cash Plus deposit #{dep}", f"Amount {money(amt)}, reference {request.form['reference']}")
            flash("Deposit submitted. It is pending admin verification.", "ok"); return redirect("/deposits")
        except Err as e: flash(str(e), "err")
    return form("Deposit", [("amount", "text", "Amount"), ("reference", "text", "Transaction reference"), ("proof", "file", "Proof of payment")], "Send",
        info=[("Recipient name", txt("cashplus_name", "(not configured)")), ("Payment number", txt("cashplus_number", "(not configured)")), ("Instructions", txt("cashplus_instructions", ""))])
@app.route("/deposits")
@login_required
def deposits():
    rows = db().execute("SELECT d.*,r.number FROM deposits d LEFT JOIN receipts r ON r.deposit_id=d.id WHERE d.user_id=? ORDER BY d.id DESC", (g.user["id"],)).fetchall()
    return table("Deposit", ["#", "Method", "Amount", "Transaction reference", "Status", "Receipt"], [[d["id"], d["method"], money(d["amount"]), d["reference"], d["status"], Markup(f'<a href="/receipt/{d["id"]}">{escape(d["number"])}</a>') if d["number"] else ""] for d in rows])
@app.route("/receipt/<int:dep>")
@login_required
def receipt(dep):
    r = db().execute("SELECT r.*,u.email FROM receipts r JOIN users u ON u.id=r.user_id WHERE r.deposit_id=?", (dep,)).fetchone() or abort(404)
    if r["user_id"] != g.user["id"] and "deposit" not in S.PERMS[g.user["role"]]: abort(403)
    return render_template("receipt.html", r=r)

# ---- tickets ----
@app.route("/tickets")
@login_required
def tickets():
    rows = db().execute("SELECT * FROM tickets WHERE user_id=? ORDER BY id DESC", (g.user["id"],)).fetchall()
    return table("Support", ["#", "Subject", "Status"], [[Markup(f'<a href="/tickets/{r["id"]}">{r["id"]}</a>'), r["subject"], r["status"]] for r in rows], links=[("/tickets/new", "Support")])
@app.route("/tickets/new", methods=["GET", "POST"])
@login_required
def ticket_new():
    if request.method == "POST":
        tid = S.open_ticket(db(), g.user["id"], request.form.get("category", "General"), request.form.get("subject", "")[:200], request.form.get("body", "")[:5000]); return redirect(f"/tickets/{tid}")
    return form("Support", [("category", "text", "Category"), ("subject", "text", "Subject"), ("body", "textarea", "Message")], "Send")
@app.route("/tickets/<int:tid>", methods=["GET", "POST"])
@login_required
def ticket(tid):
    tk = db().execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone() or abort(404)
    is_staff = "tickets" in S.PERMS[g.user["role"]]
    if tk["user_id"] != g.user["id"] and not is_staff: abort(403)
    if request.method == "POST":
        try: S.reply(db(), g.user["id"], tid, request.form.get("body", "")[:5000])
        except Err as e: flash(str(e), "err")
        return redirect(f"/tickets/{tid}")
    msgs = db().execute("SELECT m.*,u.email FROM ticket_messages m JOIN users u ON u.id=m.author_id WHERE ticket_id=? ORDER BY m.id", (tid,)).fetchall()
    return render_template("ticket.html", tk=tk, msgs=msgs, is_staff=is_staff, sbtn=lambda s: btn(f"/tickets/{tid}/status", s, status=s))
@app.route("/tickets/<int:tid>/status", methods=["POST"])
@staff("tickets")
def ticket_status(tid):
    try: S.set_ticket_status(db(), g.user["id"], tid, request.form.get("status", ""))
    except Err as e: flash(str(e), "err")
    return redirect(f"/tickets/{tid}")

# ---- admin ----
@app.route("/admin")
@staff("tickets")
def admin():
    one = lambda q: db().execute(q).fetchone()[0]
    return render_template("cards.html", title="Admin", cards=[("Users", one("SELECT COUNT(*) FROM users")), ("Pending deposits", one("SELECT COUNT(*) FROM deposits WHERE status='pending'")),
        ("Open tickets", one("SELECT COUNT(*) FROM tickets WHERE status IN ('open','pending')")), ("Orders", one("SELECT COUNT(*) FROM orders"))], home=False)
@app.route("/admin/deposits")
@staff("deposit")
def admin_deposits():
    rows = db().execute("SELECT d.*,u.email FROM deposits d JOIN users u ON u.id=d.user_id ORDER BY d.status='pending' DESC, d.id DESC").fetchall()
    return table("Deposit", ["#", "Email", "Amount", "Transaction reference", "Status", "Proof", ""],
        [[d["id"], d["email"], money(d["amount"]), d["reference"], d["status"], Markup(f'<a href="/admin/proof/{d["id"]}" target=_blank>Proof</a>') if d["method"] == "cashplus" else "",
          btn(f"/admin/deposits/{d['id']}/approve", "Approve") + btn(f"/admin/deposits/{d['id']}/reject", "Reject") if d["status"] == "pending" else ""] for d in rows])
@app.route("/admin/deposits/<int:i>/<act>", methods=["POST"])
@staff("deposit")
def admin_dep_act(i, act):
    try: (S.admin_approve if act == "approve" else S.admin_reject if act == "reject" else abort(404))(db(), g.user["id"], i); flash("Done.", "ok")
    except Err as e: flash(str(e), "err")
    return redirect("/admin/deposits")
@app.route("/admin/proof/<int:i>")
@staff("deposit")
def proof(i):
    d = db().execute("SELECT proof_path FROM deposits WHERE id=? AND method='cashplus'", (i,)).fetchone() or abort(404)
    return send_from_directory(os.path.abspath(app.config["UPLOADS"]), d["proof_path"])
@app.route("/admin/tickets")
@staff("tickets")
def admin_tickets():
    rows = db().execute("SELECT t.*,u.email FROM tickets t JOIN users u ON u.id=t.user_id ORDER BY t.id DESC").fetchall()
    return table("Support", ["#", "Email", "Subject", "Status"], [[Markup(f'<a href="/tickets/{r["id"]}">{r["id"]}</a>'), r["email"], r["subject"], r["status"]] for r in rows])
@app.route("/admin/users")
@staff("services")
def admin_users():
    rows = db().execute("SELECT u.id,u.email,u.balance,c.role FROM users u JOIN credentials c ON c.user_id=u.id ORDER BY u.id").fetchall()
    sel = lambda r: Markup(f'<form method=post action="/admin/users/{r["id"]}/role" class=inl><input type=hidden name=csrf value="{session["csrf"]}"><select name=role>' + "".join(f'<option{" selected" if k == r["role"] else ""}>{k}</option>' for k in S.PERMS) + f'</select><button class=sm>{escape(t("Save"))}</button></form>')
    return table("Admin", ["#", "Email", "Balance", "Role"], [[r["id"], r["email"], money(r["balance"]), sel(r)] for r in rows])
@app.route("/admin/users/<int:i>/role", methods=["POST"])
@staff("services")
def admin_role(i):
    r = request.form.get("role", "")
    if r in S.PERMS and i != g.user["id"]: db().execute("UPDATE credentials SET role=? WHERE user_id=?", (r, i))
    return redirect("/admin/users")
@app.route("/admin/orders")
@staff("services")
def admin_orders():
    rows = db().execute("SELECT o.*,s.name,u.email FROM orders o JOIN services s ON s.id=o.service_id JOIN users u ON u.id=o.user_id ORDER BY o.id DESC").fetchall()
    return table("Orders", ["#", "Email", "Services", "Target", "Status", ""], [[o["id"], o["email"], o["name"], o["target"], o["status"], "".join(str(btn(f"/admin/orders/{o['id']}", s, status=s)) for s in ("processing", "completed", "partial", "cancelled")) and Markup("".join(str(btn(f"/admin/orders/{o['id']}", s, status=s)) for s in ("processing", "completed", "partial", "cancelled")))] for o in rows])
@app.route("/admin/orders/<int:i>", methods=["POST"])
@staff("services")
def admin_order(i):
    s = request.form.get("status", "")
    try:
        if s == "cancelled": core.cancel_order(db(), i)
        elif s in ("processing", "completed", "partial"):
            if not db().execute("UPDATE orders SET status=? WHERE id=? AND status IN ('pending','processing')", (s, i)).rowcount: raise Err("order is final")
            S.notify(db(), db().execute("SELECT user_id FROM orders WHERE id=?", (i,)).fetchone()[0], f"Order #{i} is now {s}")
    except Err as e: flash(str(e), "err")
    return redirect("/admin/orders")
@app.route("/admin/services", methods=["GET", "POST"])
@staff("services")
def admin_services():
    if request.method == "POST":
        try:
            cat = request.form.get("category", "")
            if cat not in [c[0] for c in CATS]: raise Err("unknown category")
            with core.tx(db()):
                i = db().execute("INSERT INTO services(name,price_per_1000,min_qty,max_qty) VALUES(?,?,?,?)", (request.form["name"], minor(request.form["price"]), int(request.form["min"]), int(request.form["max"]))).lastrowid
                db().execute("INSERT INTO service_meta VALUES(?,?,?,?)", (i, cat, request.form.get("description", ""), request.form.get("eta", "")))
            flash("Service added.", "ok")
        except (Err, ValueError, KeyError) as e: flash(str(e), "err")
    rows = db().execute("SELECT s.*,m.category FROM services s JOIN service_meta m ON m.service_id=s.id ORDER BY s.id").fetchall()
    return table("Services", ["#", "Services", "Category", "Price", "Status", ""], [[r["id"], r["name"], r["category"], money(r["price_per_1000"]), "on" if r["active"] else "off", btn(f"/admin/services/{r['id']}/toggle", "Save")] for r in rows],
        addform=[("name", "text", "Services"), ("category", "text", "Category (slug)"), ("price", "text", "Price per 1000"), ("min", "number", "Min"), ("max", "number", "Max"), ("eta", "text", "ETA"), ("description", "text", "Description")])
@app.route("/admin/services/<int:i>/toggle", methods=["POST"])
@staff("services")
def toggle(i): db().execute("UPDATE services SET active=1-active WHERE id=?", (i,)); return redirect("/admin/services")
@app.route("/admin/settings", methods=["GET", "POST"])
@staff("services")
def admin_settings():
    keys = [("cashplus_name", "Recipient name"), ("cashplus_number", "Payment number"), ("cashplus_instructions", "Instructions"), ("cashplus_enabled", "Cash Plus enabled (1/0)"), ("redeem_min_points", "Min points"), ("redeem_minor_per_100_points", "Minor units per 100 points")]
    if request.method == "POST":
        for k, _ in keys:
            if k in request.form and request.form[k].strip(): S.set_setting(db(), g.user["id"], k, request.form[k].strip()[:500])
        flash("Saved.", "ok")
    return form("Admin", [(k, "text", l) for k, l in keys], "Save", values={k: txt(k) for k, _ in keys})

if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "create-admin": make_admin(sys.argv[2], sys.argv[3]); print("admin created")
    else: seed(); app.run(debug=False)
