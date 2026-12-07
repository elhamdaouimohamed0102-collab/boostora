"""BOOSTORA core: wallet ledger, Cash Plus manual deposits, orders.
Money = integer minor units (cents/centimes). Stdlib only (sqlite3); schema ports to PostgreSQL."""
import sqlite3, contextlib

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL,
  balance INTEGER NOT NULL DEFAULT 0 CHECK(balance>=0));
CREATE TABLE IF NOT EXISTS services(id INTEGER PRIMARY KEY, name TEXT NOT NULL,
  price_per_1000 INTEGER NOT NULL, min_qty INTEGER NOT NULL, max_qty INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, service_id INTEGER NOT NULL,
  target TEXT NOT NULL, qty INTEGER NOT NULL, cost INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending');
CREATE TABLE IF NOT EXISTS deposits(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, method TEXT NOT NULL,
  amount INTEGER NOT NULL CHECK(amount>0), reference TEXT NOT NULL, proof_path TEXT,
  status TEXT NOT NULL DEFAULT 'pending', reviewed_by TEXT, UNIQUE(method, reference));
CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, delta INTEGER NOT NULL,
  kind TEXT NOT NULL, ref_type TEXT NOT NULL, ref_id INTEGER NOT NULL, balance_after INTEGER NOT NULL,
  UNIQUE(kind, ref_type, ref_id));
"""

class Err(Exception): pass

def connect(path=":memory:"):
    db = sqlite3.connect(path, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db

@contextlib.contextmanager
def tx(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK"); raise

def _post(db, uid, delta, kind, ref_type, ref_id):
    """Only way balances change. UNIQUE(kind,ref_type,ref_id) blocks double posting."""
    bal = db.execute("SELECT balance FROM users WHERE id=?", (uid,)).fetchone()["balance"] + delta
    if bal < 0: raise Err("insufficient balance")
    try:
        db.execute("INSERT INTO ledger(user_id,delta,kind,ref_type,ref_id,balance_after) VALUES(?,?,?,?,?,?)",
                   (uid, delta, kind, ref_type, ref_id, bal))
    except sqlite3.IntegrityError:
        raise Err("already posted")
    db.execute("UPDATE users SET balance=? WHERE id=?", (bal, uid))

def request_cashplus_deposit(db, uid, amount, reference, proof_path):
    """User submits ticket data + proof. Creates PENDING only; never credits."""
    if amount <= 0 or not reference.strip() or not proof_path: raise Err("amount, reference and proof required")
    with tx(db):
        try:
            c = db.execute("INSERT INTO deposits(user_id,method,amount,reference,proof_path) VALUES(?,?,?,?,?)",
                           (uid, "cashplus", amount, reference.strip(), proof_path))
        except sqlite3.IntegrityError:
            raise Err("duplicate transaction reference")
        return c.lastrowid

def approve_deposit(db, dep_id, admin):
    with tx(db):
        d = db.execute("SELECT * FROM deposits WHERE id=?", (dep_id,)).fetchone()
        if not d: raise Err("not found")
        if d["status"] != "pending": raise Err("deposit not pending")
        db.execute("UPDATE deposits SET status='approved', reviewed_by=? WHERE id=?", (admin, dep_id))
        _post(db, d["user_id"], d["amount"], "deposit", "deposit", dep_id)

def reject_deposit(db, dep_id, admin):
    with tx(db):
        n = db.execute("UPDATE deposits SET status='rejected', reviewed_by=? WHERE id=? AND status='pending'",
                       (admin, dep_id)).rowcount
        if not n: raise Err("deposit not pending")

def place_order(db, uid, service_id, target, qty):
    with tx(db):
        s = db.execute("SELECT * FROM services WHERE id=? AND active=1", (service_id,)).fetchone()
        if not s: raise Err("service unavailable")
        if not (s["min_qty"] <= qty <= s["max_qty"]): raise Err("quantity out of range")
        if not target.strip(): raise Err("target required")
        cost = -(-qty * s["price_per_1000"] // 1000)  # ceil, integer math
        oid = db.execute("INSERT INTO orders(user_id,service_id,target,qty,cost) VALUES(?,?,?,?,?)",
                         (uid, service_id, target.strip(), qty, cost)).lastrowid
        _post(db, uid, -cost, "order", "order", oid)
        return oid

def cancel_order(db, oid):
    with tx(db):
        o = db.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not o or o["status"] != "pending": raise Err("not cancellable")
        db.execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
        _post(db, o["user_id"], o["cost"], "refund", "order", oid)
