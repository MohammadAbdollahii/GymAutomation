import hashlib
import hmac
import os
import secrets
import shutil
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

APP_FOLDER = "GymManager"


def _data_dir():
    """Where databases, photos and logos live.
    - The GYM_DATA_DIR environment variable wins when it is set.
    - A packaged app (.exe): one fixed per-user folder. Never the install folder (not writable, and Windows may
      silently redirect writes into AppData\\VirtualStore) and never a temporary folder (deleted when the app closes).
    - Running the .py files: next to the code, as before."""
    override = os.environ.get("GYM_DATA_DIR")
    if override:
        return Path(override)
    if getattr(sys, "frozen", False) or "__compiled__" in globals():
        root = os.environ.get("LOCALAPPDATA") or str(Path.home())
        return Path(root) / APP_FOLDER
    return Path(__file__).resolve().parent


BASE = _data_dir()
BASE.mkdir(parents=True, exist_ok=True)
DB_PATH = BASE / "gym.db"
PHOTO_DIR = BASE / "photos"

SECTIONS = {"men": "آقایان", "women": "بانوان"}
SECTION = "main"


def use_section(key):
    """Point the whole app at one section's own database and photo folder."""
    global SECTION, DB_PATH, PHOTO_DIR
    SECTION = key
    DB_PATH = BASE / f"gym-{key}.db"
    PHOTO_DIR = BASE / f"photos-{key}"


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _all(sql, args=()):
    conn = _conn()
    try:
        return conn.execute(sql, args).fetchall()
    finally:
        conn.close()


def _exec(sql, args=()):
    conn = _conn()
    try:
        cur = conn.execute(sql, args)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def _init_db():
    PHOTO_DIR.mkdir(exist_ok=True)
    conn = _conn()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT,
                photo TEXT,
                card_id TEXT UNIQUE,
                plan TEXT NOT NULL DEFAULT '—',
                expires TEXT,
                debt INTEGER NOT NULL DEFAULT 0,
                active INTEGER NOT NULL DEFAULT 1,
                sessions_left INTEGER NOT NULL DEFAULT 0,
                is_guest INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS visits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL REFERENCES members(id),
                kind TEXT NOT NULL,
                at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                days INTEGER NOT NULL,
                sessions INTEGER NOT NULL,
                price INTEGER NOT NULL DEFAULT 0,
                active INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS adjustments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL REFERENCES members(id),
                field TEXT NOT NULL,
                old INTEGER NOT NULL,
                new INTEGER NOT NULL,
                at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL REFERENCES members(id),
                plan TEXT,
                amount INTEGER NOT NULL,
                at TEXT NOT NULL,
                discount INTEGER NOT NULL DEFAULT 0
            );
        """)
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(members)")}
        if "sessions_left" not in cols:
            conn.execute("ALTER TABLE members ADD COLUMN sessions_left INTEGER NOT NULL DEFAULT 0")
            conn.execute("UPDATE members SET sessions_left=16")
        if "is_guest" not in cols:
            conn.execute("ALTER TABLE members ADD COLUMN is_guest INTEGER NOT NULL DEFAULT 0")
        pay_cols = {r["name"] for r in conn.execute("PRAGMA table_info(payments)")}
        if "discount" not in pay_cols:
            conn.execute("ALTER TABLE payments ADD COLUMN discount INTEGER NOT NULL DEFAULT 0")
        if conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0] == 0:
            conn.execute("INSERT INTO plans (name, days, sessions, price) VALUES ('ماهانه ۱۶ جلسه', 30, 16, 0)")
            conn.execute("INSERT INTO plans (name, days, sessions, price) VALUES ('ماهانه ۲۸ جلسه', 30, 28, 0)")
        if SECTION == "main" and conn.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 0:
            today = date.today()
            demo = (
                ("رضا محمدی", "09121110001", "1024", 18, 0, 1),
                ("سعید احمدی", "09121110002", "1025", -3, 0, 1),
                ("علی کریمی", "09121110003", "1026", 40, 500000, 1),
                ("مهدی رضایی", "09121110004", "1027", 9, 0, 0),
            )
            for name, phone, card, days, debt, active in demo:
                conn.execute(
                    "INSERT INTO members (name, phone, card_id, plan, expires, debt, active, sessions_left)"
                    " VALUES (?,?,?,?,?,?,?,16)",
                    (name, phone, card, "ماهانه ۱۶ جلسه", (today + timedelta(days=days)).isoformat(), debt, active),
                )
        conn.commit()
    finally:
        conn.close()


def _member(row, with_visits=False):
    m = dict(row)
    m["expires"] = date.fromisoformat(m["expires"]) if m["expires"] else date.today() - timedelta(days=1)
    m["active"] = bool(m["active"])
    if with_visits:
        m["visits"] = visits_this_month(m["id"])
    return m


def status_of(m):
    if not m["active"]:
        return "غیرفعال", "#A1A1AA", "inactive"
    if m["expires"] < date.today():
        return "منقضی", "#f87171", "expired"
    if m["sessions_left"] <= 0:
        return "بدون جلسه", "#fb923c", "nosessions"
    if m["debt"] > 0:
        return "بدهکار", "#FB923C", "debt"
    return "فعال", "#4ADE80", "active"


def get_member(member_id):
    rows = _all("SELECT * FROM members WHERE id=?", (member_id,))
    return _member(rows[0], True) if rows else None


def get_by_card(card_id):
    rows = _all("SELECT * FROM members WHERE card_id=?", (card_id,))
    return _member(rows[0], True) if rows else None


def list_members(query="", status="all"):
    like = f"%{query}%"
    rows = _all(
        "SELECT * FROM members WHERE is_guest=0 AND (name LIKE ? OR phone LIKE ? OR card_id LIKE ?) ORDER BY name",
        (like, like, like),
    )
    members = [_member(r) for r in rows]
    if status != "all":
        members = [m for m in members if status_of(m)[2] == status]
    return members


def save_member(member_id, d):
    """d: name, phone, photo, card_id. Raises sqlite3.IntegrityError on duplicate card."""
    if member_id is None:
        expired = (date.today() - timedelta(days=1)).isoformat()
        return _exec(
            "INSERT INTO members (name, phone, photo, card_id, plan, expires, debt, sessions_left)"
            " VALUES (?,?,?,?,'—',?,0,0)",
            (d["name"], d["phone"], d["photo"], d["card_id"], expired),
        )
    _exec(
        "UPDATE members SET name=?, phone=?, photo=?, card_id=? WHERE id=?",
        (d["name"], d["phone"], d["photo"], d["card_id"], member_id),
    )
    return member_id


def set_active(member_id, active):
    _exec("UPDATE members SET active=? WHERE id=?", (int(active), member_id))


def list_plans(active_only=False):
    sql = "SELECT * FROM plans" + (" WHERE active=1" if active_only else "") + " ORDER BY sessions, id"
    return [dict(r, active=bool(r["active"])) for r in _all(sql)]


def get_plan(plan_id):
    rows = _all("SELECT * FROM plans WHERE id=?", (plan_id,))
    return dict(rows[0], active=bool(rows[0]["active"])) if rows else None


def save_plan(plan_id, name, days, sessions, price):
    if plan_id is None:
        return _exec("INSERT INTO plans (name, days, sessions, price) VALUES (?,?,?,?)", (name, days, sessions, price))
    _exec("UPDATE plans SET name=?, days=?, sessions=?, price=? WHERE id=?", (name, days, sessions, price, plan_id))
    return plan_id


def set_plan_active(plan_id, active):
    _exec("UPDATE plans SET active=? WHERE id=?", (int(active), plan_id))


def renew(member_id, plan_id, paid, discount=0):
    """Apply a plan (or None for a debt-only payment) and record the payment.
    discount (toman) is taken off the plan price and is capped at the price."""
    m = get_member(member_id)
    plan = get_plan(plan_id) if plan_id else None
    price = plan["price"] if plan else 0
    discount = max(0, min(int(discount or 0), price))
    debt = max(0, m["debt"] + price - discount - paid)
    if plan:
        today = date.today()
        valid = m["expires"] >= today
        base = m["expires"] if valid else today
        expires = base + timedelta(days=plan["days"])
        sessions = plan["sessions"] + (m["sessions_left"] if valid else 0)
        _exec(
            "UPDATE members SET plan=?, expires=?, sessions_left=?, debt=? WHERE id=?",
            (plan["name"], expires.isoformat(), sessions, debt, member_id),
        )
    else:
        _exec("UPDATE members SET debt=? WHERE id=?", (debt, member_id))
    if plan or paid > 0:
        _exec(
            "INSERT INTO payments (member_id, plan, amount, at, discount) VALUES (?,?,?,?,?)",
            (member_id, plan["name"] if plan else None, paid, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), discount),
        )


def payments_of(member_id, limit=30):
    return _all("SELECT plan, amount, at, discount FROM payments WHERE member_id=? ORDER BY id DESC LIMIT ?", (member_id, limit))


def entered_today(member_id):
    rows = _all(
        "SELECT 1 FROM visits WHERE member_id=? AND kind='in' AND at LIKE ? LIMIT 1",
        (member_id, date.today().isoformat() + "%"),
    )
    return bool(rows)


def log_visit(member_id, kind):
    """An entry costs one session, but only the first entry of the day."""
    if kind == "in" and not entered_today(member_id):
        _exec("UPDATE members SET sessions_left = MAX(sessions_left - 1, 0) WHERE id=?", (member_id,))
    _exec(
        "INSERT INTO visits (member_id, kind, at) VALUES (?,?,?)",
        (member_id, kind, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )


def visits_of(member_id, limit=8):
    return _all("SELECT kind, at FROM visits WHERE member_id=? ORDER BY id DESC LIMIT ?", (member_id, limit))


def visits_this_month(member_id):
    start = date.today().replace(day=1).isoformat()
    rows = _all("SELECT COUNT(*) AS n FROM visits WHERE member_id=? AND kind='in' AND at>=?", (member_id, start))
    return rows[0]["n"]


def _guest_cutoff():
    """Guests have no card to scan out with, so they count as inside for a limited time."""
    hours = int(get_setting("guest_hours", "2"))
    return (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")


def inside_ids():
    """Members whose latest in/out event is an entry made today (guests: within the guest window)."""
    rows = _all(
        """SELECT v.member_id FROM visits v JOIN members m ON m.id=v.member_id
           WHERE v.kind='in' AND v.at LIKE ? AND (m.is_guest=0 OR v.at >= ?)
             AND v.id = (SELECT MAX(id) FROM visits
                         WHERE member_id=v.member_id AND kind IN ('in','out'))""",
        (date.today().isoformat() + "%", _guest_cutoff()),
    )
    return {r["member_id"] for r in rows}


def get_setting(key, default=None):
    rows = _all("SELECT value FROM settings WHERE key=?", (key,))
    return rows[0]["value"] if rows else default


def set_setting(key, value):
    _exec("INSERT INTO settings (key, value) VALUES (?, ?) "
          "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def has_pin():
    return get_setting("pin_hash") is not None


def _hash_pin(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, 120_000).hex()


def set_pin(pin):
    salt = os.urandom(16)
    set_setting("pin_salt", salt.hex())
    set_setting("pin_hash", _hash_pin(pin, salt))


def check_pin(pin):
    salt, stored = get_setting("pin_salt"), get_setting("pin_hash")
    if not salt or not stored:
        return False
    return hmac.compare_digest(_hash_pin(pin, bytes.fromhex(salt)), stored)


def reset_pin():
    _exec("DELETE FROM settings WHERE key IN ('pin_salt','pin_hash')")


def inside_members():
    """Members currently inside: (id, name, entry time, is_guest), newest first."""
    return _all(
        """SELECT m.id, m.name, v.at, m.is_guest FROM visits v JOIN members m ON m.id=v.member_id
           WHERE v.kind='in' AND v.at LIKE ? AND (m.is_guest=0 OR v.at >= ?)
             AND v.id = (SELECT MAX(id) FROM visits
                         WHERE member_id=v.member_id AND kind IN ('in','out'))
           ORDER BY v.at DESC""",
        (date.today().isoformat() + "%", _guest_cutoff()),
    )


def today_counts():
    rows = _all(
        "SELECT kind, COUNT(*) AS n, COUNT(DISTINCT member_id) AS u FROM visits "
        "WHERE at LIKE ? GROUP BY kind",
        (date.today().isoformat() + "%",),
    )
    by_kind = {r["kind"]: r for r in rows}
    return {
        "entered": by_kind["in"]["u"] if "in" in by_kind else 0,
        "denied": by_kind["denied"]["n"] if "denied" in by_kind else 0,
    }


def all_payments():
    return _all(
        "SELECT p.id, p.plan, p.amount, p.at, p.discount, m.name FROM payments p "
        "JOIN members m ON m.id=p.member_id ORDER BY p.id DESC"
    )


def total_debt():
    r = _all("SELECT COALESCE(SUM(debt),0) AS s, COUNT(CASE WHEN debt>0 THEN 1 END) AS n FROM members")[0]
    return r["s"], r["n"]


def visits_between(start_iso, end_iso):
    """All visit events with start <= time < end, oldest first."""
    return _all(
        "SELECT v.at, v.kind, m.id AS member_id, m.name, m.card_id, m.is_guest FROM visits v "
        "JOIN members m ON m.id=v.member_id WHERE v.at >= ? AND v.at < ? ORDER BY v.at",
        (start_iso, end_iso),
    )


def last_visits():
    rows = _all("SELECT member_id, MAX(at) AS last FROM visits WHERE kind='in' GROUP BY member_id")
    return {r["member_id"]: r["last"] for r in rows}


def add_guest(name, phone, amount):
    """Register a one-off visitor: log the entry and, if they paid, the payment. Returns (id, name).
    A guest with a phone number is reused on later visits."""
    typed = (name or "").strip()
    phone = (phone or "").strip() or None
    existing = _all("SELECT id, name FROM members WHERE is_guest=1 AND phone=?", (phone,)) if phone else []
    if existing:
        guest_id, label = existing[0]["id"], typed or existing[0]["name"]
        if typed:
            _exec("UPDATE members SET name=? WHERE id=?", (typed, guest_id))
    else:
        label = typed or "مهمان"
        guest_id = _exec(
            "INSERT INTO members (name, phone, plan, expires, active, is_guest, sessions_left) "
            "VALUES (?,?,'مهمان',?,1,1,0)",
            (label, phone, date.today().isoformat()),
        )
    log_visit(guest_id, "in")
    if amount > 0:
        _exec(
            "INSERT INTO payments (member_id, plan, amount, at) VALUES (?,?,?,?)",
            (guest_id, "ورود مهمان", amount, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
    return guest_id, label


def init_db():
    _init_db()
    if SECTION != "main" and get_setting("section") is None:
        set_setting("section", SECTION)


def has_login():
    return get_setting("login_hash") is not None


def set_login(password):
    salt = os.urandom(16)
    set_setting("login_salt", salt.hex())
    set_setting("login_hash", _hash_pin(password, salt))


def check_login(password):
    salt, stored = get_setting("login_salt"), get_setting("login_hash")
    if not salt or not stored:
        return False
    return hmac.compare_digest(_hash_pin(password, bytes.fromhex(salt)), stored)


def reset_login():
    _exec("DELETE FROM settings WHERE key IN ('login_salt','login_hash')")


def legacy_exists():
    """The single-database layout used before sections existed."""
    return (BASE / "gym.db").exists()


def adopt_legacy():
    """Move the old gym.db and photos into the current section. Call before init_db()."""
    shutil.move(str(BASE / "gym.db"), str(DB_PATH))
    photos = BASE / "photos"
    if photos.exists():
        PHOTO_DIR.mkdir(exist_ok=True)
        for f in photos.iterdir():
            shutil.move(str(f), str(PHOTO_DIR / f.name))
        photos.rmdir()


def change_login(section, old_password, new_password):
    """Change one section's login password. Needs that section's current password and only touches
    its two login settings; nothing else from that section's database is read."""
    path = BASE / f"gym-{section}.db"
    if not path.exists():
        raise ValueError("این بخش هنوز راه‌اندازی نشده است")
    if len(new_password) < 4:
        raise ValueError("رمز جدید باید حداقل ۴ کاراکتر باشد")
    conn = sqlite3.connect(path)
    try:
        values = dict(conn.execute(
            "SELECT key, value FROM settings WHERE key IN ('login_salt','login_hash')").fetchall())
        if "login_hash" not in values or not hmac.compare_digest(
                _hash_pin(old_password, bytes.fromhex(values["login_salt"])), values["login_hash"]):
            raise ValueError("رمز فعلی اشتباه است")
        salt = os.urandom(16)
        upsert = ("INSERT INTO settings (key, value) VALUES (?, ?) "
                  "ON CONFLICT(key) DO UPDATE SET value=excluded.value")
        conn.execute(upsert, ("login_salt", salt.hex()))
        conn.execute(upsert, ("login_hash", _hash_pin(new_password, salt)))
        conn.commit()
    except sqlite3.DatabaseError as e:
        raise ValueError("تغییر رمز انجام نشد") from e
    finally:
        conn.close()


def data_counts():
    def one(sql):
        return _all(sql)[0][0]
    return {
        "members": one("SELECT COUNT(*) FROM members WHERE is_guest=0"),
        "guests": one("SELECT COUNT(*) FROM members WHERE is_guest=1"),
        "visits": one("SELECT COUNT(*) FROM visits"),
        "payments": one("SELECT COUNT(*) FROM payments"),
    }


def reset_data():
    """Delete members, guests, visits, payments and photos of the CURRENT section.
    Plans, settings, logo and passwords are kept. Callers must make a backup first."""
    conn = _conn()
    try:
        conn.execute("DELETE FROM visits")
        conn.execute("DELETE FROM adjustments")
        conn.execute("DELETE FROM payments")
        conn.execute("DELETE FROM members")
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('members','visits','payments')")
        conn.commit()
        conn.execute("VACUUM")
    finally:
        conn.close()
    if PHOTO_DIR.exists():
        for f in PHOTO_DIR.iterdir():
            if f.is_file():
                f.unlink()
    set_setting("last_reset", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"      # no 0/O/1/I: easy to copy from paper


def _normalize_code(code):
    return "".join(ch for ch in code.upper() if ch.isalnum())


def make_recovery_code():
    """Create (and store the hash of) a new recovery key for the current section. Returns it once."""
    raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(16))
    salt = os.urandom(16)
    set_setting("recovery_salt", salt.hex())
    set_setting("recovery_hash", _hash_pin(raw, salt))
    return "-".join(raw[i:i + 4] for i in range(0, 16, 4))


def has_recovery():
    return get_setting("recovery_hash") is not None


def check_recovery(code):
    salt, stored = get_setting("recovery_salt"), get_setting("recovery_hash")
    if not salt or not stored:
        return False
    return hmac.compare_digest(_hash_pin(_normalize_code(code), bytes.fromhex(salt)), stored)


def recover_login(code, new_password):
    """Forgot the section password: the recovery key sets a new one. All data stays.
    The key is single-use, so a fresh one is returned and must be written down."""
    if not check_recovery(code):
        raise ValueError("کلید بازیابی اشتباه است")
    if len(new_password) < 4:
        raise ValueError("رمز جدید باید حداقل ۴ کاراکتر باشد")
    set_login(new_password)
    return make_recovery_code()


def debt_limit():
    """Members may enter while their debt is at or below this amount (toman)."""
    return int(get_setting("debt_limit", "2000000"))


def entry_denied_reason(m):
    """Why this member may not enter right now, or None if they may."""
    if not m["active"]:
        return "کارت غیرفعال شده است"
    if m["expires"] < date.today():
        return "عضویت منقضی شده است"
    if m["sessions_left"] <= 0 and not entered_today(m["id"]):
        return "جلسه‌های پلن تمام شده است"
    if m["debt"] > debt_limit():
        return "بدهی بیشتر از سقف مجاز است"
    return None


def adjust_member(member_id, sessions=None, days=None, debt=None):
    """Manually correct remaining sessions, remaining days (from today) and/or debt.
    Only real changes are applied, and each one is logged. Returns [(field, old, new)]."""
    for value in (sessions, days, debt):
        if value is not None and value < 0:
            raise ValueError("مقدار نمی‌تواند منفی باشد")
    m = get_member(member_id)
    today = date.today()
    sets, args, changes = [], [], []
    if sessions is not None and sessions != m["sessions_left"]:
        sets.append("sessions_left=?")
        args.append(sessions)
        changes.append(("sessions", m["sessions_left"], sessions))
    if days is not None:
        old_days = (m["expires"] - today).days
        if days != old_days:
            sets.append("expires=?")
            args.append((today + timedelta(days=days)).isoformat())
            changes.append(("days", old_days, days))
    if debt is not None and debt != m["debt"]:
        sets.append("debt=?")
        args.append(debt)
        changes.append(("debt", m["debt"], debt))
    if not changes:
        return []
    _exec(f"UPDATE members SET {', '.join(sets)} WHERE id=?", (*args, member_id))
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for field, old, new in changes:
        _exec("INSERT INTO adjustments (member_id, field, old, new, at) VALUES (?,?,?,?,?)",
              (member_id, field, old, new, now))
    return changes


def adjustments_of(member_id, limit=30):
    return _all("SELECT field, old, new, at FROM adjustments WHERE member_id=? ORDER BY id DESC LIMIT ?",
                (member_id, limit))