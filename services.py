"""BOOSTORA service layer (framework-independent; FastAPI routes will call these). Builds on core.py."""
import hashlib, hmac, os, secrets, sqlite3, time
from core import Err, tx, _post, approve_deposit, reject_deposit

SCHEMA = """
CREATE TABLE IF NOT EXISTS credentials(user_id INTEGER PRIMARY KEY, pw_hash TEXT NOT NULL, verified INTEGER NOT NULL DEFAULT 0,
  role TEXT NOT NULL DEFAULT 'user', failed INTEGER NOT NULL DEFAULT 0, locked_until REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tokens(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, purpose TEXT NOT NULL,
  token_hash TEXT UNIQUE NOT NULL, expires REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, text TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS receipts(id INTEGER PRIMARY KEY, deposit_id INTEGER UNIQUE NOT NULL, number TEXT NOT NULL,
  user_id INTEGER NOT NULL, amount INTEGER NOT NULL, method TEXT NOT NULL, reference TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, category TEXT NOT NULL, subject TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open', priority TEXT NOT NULL DEFAULT 'normal', assigned_to INTEGER);
CREATE TABLE IF NOT EXISTS ticket_messages(id INTEGER PRIMARY KEY, ticket_id INTEGER NOT NULL, author_id INTEGER NOT NULL,
  staff INTEGER NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS points_ledger(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, delta INTEGER NOT NULL,
  reason TEXT NOT NULL, ref TEXT NOT NULL, UNIQUE(user_id, reason, ref));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
ITER = 200_000
PERMS = {"admin": {"deposit", "tickets", "services"}, "finance": {"deposit"}, "support": {"tickets"}, "user": set()}
STATUSES = {"open", "pending", "answered", "resolved", "closed"}

def init(db): db.executescript(SCHEMA)
def _now(now): return time.time() if now is None else now

# ---- passwords / auth ----
def hash_pw(pw):
    salt = os.urandom(16)
    return f"pbkdf2${ITER}${salt.hex()}${hashlib.pbkdf2_hmac('sha256', pw.encode(), salt, ITER).hex()}"

def check_pw(pw, stored):
    _, it, salt, dk = stored.split("$")
    cand = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), int(it)).hex()
    return hmac.compare_digest(cand, dk)

def _token(db, uid, purpose, ttl, now):
    raw = secrets.token_urlsafe(32)
    db.execute("INSERT INTO tokens(user_id,purpose,token_hash,expires) VALUES(?,?,?,?)",
               (uid, purpose, hashlib.sha256(raw.encode()).hexdigest(), now + ttl))
    return raw  # only the hash is stored; raw goes in the email link

def _consume(db, raw, purpose, now):
    h = hashlib.sha256(raw.encode()).hexdigest()
    r = db.execute("SELECT id,user_id FROM tokens WHERE token_hash=? AND purpose=? AND used=0 AND expires>?", (h, purpose, now)).fetchone()
    if not r or not db.execute("UPDATE tokens SET used=1 WHERE id=? AND used=0", (r["id"],)).rowcount:
        raise Err("invalid or expired token")
    return r["user_id"]

def register(db, email, password, now=None):
    now, email = _now(now), email.strip().lower()
    if "@" not in email or len(password) < 8: raise Err("invalid email or password too short")
    with tx(db):
        try: uid = db.execute("INSERT INTO users(email) VALUES(?)", (email,)).lastrowid
        except sqlite3.IntegrityError: raise Err("email already registered")
        db.execute("INSERT INTO credentials(user_id,pw_hash) VALUES(?,?)", (uid, hash_pw(password)))
        return uid, _token(db, uid, "verify", 86400, now)

def verify_email(db, raw, now=None):
    with tx(db):
        uid = _consume(db, raw, "verify", _now(now))
        db.execute("UPDATE credentials SET verified=1 WHERE user_id=?", (uid,))

def login(db, email, password, now=None):
    now = _now(now)
    r = db.execute("SELECT u.id,c.* FROM users u JOIN credentials c ON c.user_id=u.id WHERE u.email=?", (email.strip().lower(),)).fetchone()
    if not r: raise Err("invalid credentials")
    if r["locked_until"] > now: raise Err("account temporarily locked")
    if not check_pw(password, r["pw_hash"]):
        f = r["failed"] + 1
        db.execute("UPDATE credentials SET failed=?, locked_until=? WHERE user_id=?", (0 if f >= 5 else f, now + 900 if f >= 5 else 0, r["id"]))
        raise Err("invalid credentials")
    if not r["verified"]: raise Err("email not verified")
    db.execute("UPDATE credentials SET failed=0 WHERE user_id=?", (r["id"],))
    return r["id"], r["role"]

def request_reset(db, email, now=None):
    r = db.execute("SELECT id FROM users WHERE email=?", (email.strip().lower(),)).fetchone()
    return _token(db, r["id"], "reset", 3600, _now(now)) if r else None  # caller always shows the same message

def reset_password(db, raw, new_pw, now=None):
    if len(new_pw) < 8: raise Err("password too short")
    with tx(db):
        uid = _consume(db, raw, "reset", _now(now))
        db.execute("UPDATE credentials SET pw_hash=?, failed=0, locked_until=0 WHERE user_id=?", (hash_pw(new_pw), uid))

def need(db, uid, perm):
    r = db.execute("SELECT role FROM credentials WHERE user_id=?", (uid,)).fetchone()
    if not r or perm not in PERMS.get(r["role"], set()): raise Err("forbidden")

# ---- notifications ----
def notify(db, uid, text): db.execute("INSERT INTO notifications(user_id,text) VALUES(?,?)", (uid, text))
def unread(db, uid): return db.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read=0", (uid,)).fetchone()[0]
def mark_read(db, uid): db.execute("UPDATE notifications SET read=1 WHERE user_id=?", (uid,))

# ---- Cash Plus review (admin) + receipts ----
def admin_approve(db, admin_id, dep_id):
    need(db, admin_id, "deposit")
    approve_deposit(db, dep_id, f"user:{admin_id}")
    d = db.execute("SELECT * FROM deposits WHERE id=?", (dep_id,)).fetchone()
    db.execute("INSERT OR IGNORE INTO receipts(deposit_id,number,user_id,amount,method,reference) VALUES(?,?,?,?,?,?)",
               (dep_id, f"BST-{dep_id:08d}", d["user_id"], d["amount"], d["method"], d["reference"]))
    notify(db, d["user_id"], f"Deposit approved. Receipt BST-{dep_id:08d}")

def admin_reject(db, admin_id, dep_id):
    need(db, admin_id, "deposit")
    reject_deposit(db, dep_id, f"user:{admin_id}")
    notify(db, db.execute("SELECT user_id FROM deposits WHERE id=?", (dep_id,)).fetchone()[0], "Deposit rejected")

# ---- tickets ----
def open_ticket(db, uid, category, subject, body):
    with tx(db):
        t = db.execute("INSERT INTO tickets(user_id,category,subject) VALUES(?,?,?)", (uid, category, subject)).lastrowid
        db.execute("INSERT INTO ticket_messages(ticket_id,author_id,staff,body) VALUES(?,?,0,?)", (t, uid, body))
        return t

def reply(db, uid, ticket_id, body):
    t = db.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
    if not t: raise Err("not found")
    r = db.execute("SELECT role FROM credentials WHERE user_id=?", (uid,)).fetchone()
    staff = bool(r) and "tickets" in PERMS.get(r["role"], set())
    if not staff and t["user_id"] != uid: raise Err("forbidden")
    if t["status"] == "closed": raise Err("ticket closed")
    with tx(db):
        db.execute("INSERT INTO ticket_messages(ticket_id,author_id,staff,body) VALUES(?,?,?,?)", (ticket_id, uid, int(staff), body))
        db.execute("UPDATE tickets SET status=? WHERE id=?", ("answered" if staff else "pending", ticket_id))
        if staff: notify(db, t["user_id"], f"Support replied to ticket #{ticket_id}")

def set_ticket_status(db, staff_id, ticket_id, status):
    need(db, staff_id, "tickets")
    if status not in STATUSES: raise Err("bad status")
    db.execute("UPDATE tickets SET status=? WHERE id=?", (status, ticket_id))
    notify(db, db.execute("SELECT user_id FROM tickets WHERE id=?", (ticket_id,)).fetchone()[0], f"Ticket #{ticket_id} is now {status}")

# ---- settings + points (separate from wallet until redeemed) ----
def set_setting(db, admin_id, k, v): need(db, admin_id, "services"); db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, str(v)))
def setting(db, k, default):
    r = db.execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone(); return int(r[0]) if r else default
def points(db, uid): return db.execute("SELECT COALESCE(SUM(delta),0) FROM points_ledger WHERE user_id=?", (uid,)).fetchone()[0]

def award_points(db, uid, pts, reason, ref):
    if pts <= 0: raise Err("bad points")
    try: db.execute("INSERT INTO points_ledger(user_id,delta,reason,ref) VALUES(?,?,?,?)", (uid, pts, reason, str(ref)))
    except sqlite3.IntegrityError: raise Err("already awarded")

def redeem_points(db, uid, pts):
    if pts < setting(db, "redeem_min_points", 500): raise Err("below minimum redemption")
    credit = pts * setting(db, "redeem_minor_per_100_points", 100) // 100
    with tx(db):
        if points(db, uid) < pts: raise Err("insufficient points")
        pid = db.execute("INSERT INTO points_ledger(user_id,delta,reason,ref) VALUES(?,?,?,?)", (uid, -pts, "redeem", secrets.token_hex(8))).lastrowid
        _post(db, uid, credit, "points_redeem", "points", pid)

# ---- payment webhooks ----
def verify_signature(secret: bytes, body: bytes, header: str, now=None, tol=300):
    try:
        p = dict(x.split("=", 1) for x in header.split(","))
        t, sig = int(p["t"]), p["v1"]
    except (ValueError, KeyError): return False
    if abs(_now(now) - t) > tol: return False
    return hmac.compare_digest(hmac.new(secret, f"{t}.".encode() + body, hashlib.sha256).hexdigest(), sig)

def credit_gateway_deposit(db, provider, event_id, uid, amount):
    """Call only after verify_signature (or the provider's own verification API) succeeds. Replays are rejected."""
    with tx(db):
        try: d = db.execute("INSERT INTO deposits(user_id,method,amount,reference,proof_path,status,reviewed_by) VALUES(?,?,?,?,?,'approved',?)",
                            (uid, provider, amount, event_id, "gateway", f"webhook:{provider}")).lastrowid
        except sqlite3.IntegrityError: raise Err("duplicate event")
        _post(db, uid, amount, "deposit", "deposit", d)
        return d
