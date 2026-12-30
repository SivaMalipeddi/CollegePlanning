"""Local SQLite storage and account access."""

from contextlib import contextmanager
from datetime import UTC, datetime
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time

from .content import QUESTIONS, ROOT


DATA = ROOT / "data"
DATABASE = DATA / "college_planning.sqlite3"
HARSHA_DATA = DATA / "profiles" / "harsha"
SEED_FILE = HARSHA_DATA / "seed.json"
LEGACY_SEED_FILE = DATA / "harsha_seed.json"
SESSION_AGE = 7 * 24 * 60 * 60
SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY, fields TEXT NOT NULL, seed INTEGER NOT NULL DEFAULT 0 CHECK (seed IN (0, 1)),
    revision INTEGER NOT NULL DEFAULT 1, updated TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_seed_profile ON profiles(seed) WHERE seed = 1;
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY, profile_id INTEGER NOT NULL REFERENCES profiles(id),
    username TEXT NOT NULL UNIQUE, name TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('parent', 'student')),
    password TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_account_per_role ON accounts(profile_id, role);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id), expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS drafts (
    account_id INTEGER PRIMARY KEY REFERENCES accounts(id), answers TEXT NOT NULL, position INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY, profile_id INTEGER NOT NULL REFERENCES profiles(id), account_id INTEGER REFERENCES accounts(id),
    role TEXT NOT NULL, answers TEXT NOT NULL, created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS submission_lookup ON submissions(profile_id, role, id DESC);
CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY, profile_id INTEGER NOT NULL REFERENCES profiles(id), module TEXT NOT NULL,
    fields TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0, updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS record_lookup ON records(profile_id, module);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY, profile_id INTEGER NOT NULL REFERENCES profiles(id),
    profile_revision INTEGER NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS major_exploration_drafts (
    profile_id INTEGER PRIMARY KEY REFERENCES profiles(id),
    answers TEXT NOT NULL, position INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS act_sessions (
    id INTEGER PRIMARY KEY, profile_id INTEGER NOT NULL REFERENCES profiles(id),
    source_key TEXT, fields TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0,
    updated TEXT NOT NULL, UNIQUE(profile_id, source_key)
);
"""


class InputError(ValueError):
    """An actionable validation message for a form."""


def stamp():
    return datetime.now(UTC).isoformat(timespec="seconds")


def act_sessions(conn, profile_id, *, archived=False):
    rows = conn.execute("SELECT * FROM act_sessions WHERE profile_id = ? AND archived = ? ORDER BY id",
                        (profile_id, int(archived)))
    return [dict(row) | {"fields": decode(row["fields"])} for row in rows]


def act_session(conn, profile_id, session_id):
    row = conn.execute("SELECT * FROM act_sessions WHERE profile_id = ? AND id = ?", (profile_id, session_id)).fetchone()
    return dict(row) | {"fields": decode(row["fields"])} if row else None


def add_act_session(conn, profile_id, fields, source_key=None):
    saved = conn.execute("""INSERT INTO act_sessions(profile_id, source_key, fields, updated) VALUES (?, ?, ?, ?)
                            ON CONFLICT(profile_id, source_key) DO NOTHING""",
                         (profile_id, source_key, encode(fields), stamp()))
    return saved.rowcount


def encode(value):
    return json.dumps(value, ensure_ascii=False)


def decode(value):
    return json.loads(value)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def connect():
    conn = sqlite3.connect(DATABASE, timeout=8)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def database(*, write=False):
    conn = connect()
    try:
        if write:
            conn.execute("BEGIN IMMEDIATE")
        with conn:
            yield conn
    finally:
        conn.close()


def initialize():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with database() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        conn.execute("INSERT OR IGNORE INTO settings VALUES ('csrf', ?)", (secrets.token_hex(32),))
        return conn.execute("SELECT value FROM settings WHERE key = 'csrf'").fetchone()[0]


def password_hash(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)
    result = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000)
    return salt + ":" + result.hex()


def new_password_hash(password):
    if not 10 <= len(password) <= 200:
        raise InputError("Use a password of 10–200 characters.")
    return password_hash(password)


def add_family_account(username, name, password, role):
    username = username.strip().lower()
    name = name.strip()
    if not re.fullmatch(r"[a-z0-9_.-]{3,60}", username):
        raise InputError("Use a username of 3–60 letters, numbers, dots, underscores, or hyphens.")
    if not name or len(name) > 80:
        raise InputError("Enter a display name of up to 80 characters.")
    if role not in ("parent", "student"):
        raise InputError("Choose a parent or student account.")
    saved_password = new_password_hash(password)
    with database(write=True) as conn:
        if conn.execute("SELECT 1 FROM accounts WHERE username = ?", (username,)).fetchone():
            raise InputError("That username is already in use on this computer.")
        profile = conn.execute("SELECT id FROM profiles WHERE seed = 1").fetchone()
        if profile:
            profile_id = profile["id"]
        else:
            source = SEED_FILE if SEED_FILE.is_file() else LEGACY_SEED_FILE
            if not source.is_file():
                raise InputError("Restore Harsha’s private data folder or starting profile before adding an account.")
            seed = decode(source.read_text(encoding="utf-8-sig"))
            profile_id = conn.execute("INSERT INTO profiles(fields, seed, updated) VALUES (?, 1, ?)", (encode(seed["profile"]), stamp())).lastrowid
            conn.execute("INSERT INTO submissions(profile_id, role, answers, created) VALUES (?, 'parent', ?, ?)", (profile_id, encode(seed["parent_answers"]), stamp()))
            for title, owner, notes in seed["tasks"]:
                add_record(conn, profile_id, "junior", {"title": title, "owner": owner, "notes": notes, "status": "To explore"})
        if conn.execute("SELECT 1 FROM accounts WHERE profile_id = ? AND role = ?", (profile_id, role)).fetchone():
            raise InputError("That family role already has an account. Sign in with the existing username.")
        conn.execute("INSERT INTO accounts(profile_id, username, name, role, password) VALUES (?, ?, ?, ?, ?)",
                     (profile_id, username, name, role, saved_password))


def reset_family_password(role, password):
    saved_password = new_password_hash(password)
    with database(write=True) as conn:
        account = conn.execute("""SELECT a.id, a.username FROM accounts a
            JOIN profiles p ON p.id = a.profile_id WHERE p.seed = 1 AND a.role = ?""", (role,)).fetchone()
        if account is None:
            raise InputError(f"Harsha’s workspace has no {role} account to reset.")
        conn.execute("UPDATE accounts SET password = ? WHERE id = ?", (saved_password, account["id"]))
        conn.execute("DELETE FROM sessions WHERE account_id = ?", (account["id"],))
        return account["username"]


def create_session(conn, account_id):
    token = secrets.token_urlsafe(32)
    conn.execute("DELETE FROM sessions WHERE expires <= ?", (int(time.time()),))
    conn.execute("INSERT INTO sessions VALUES (?, ?, ?)", (digest(token), account_id, int(time.time()) + SESSION_AGE))
    return token


def authenticate(username, password):
    if len(password) > 200:
        return None
    with database() as conn:
        row = conn.execute("SELECT id, password FROM accounts WHERE username = ?", (username.strip().lower(),)).fetchone()
    recorded = row["password"] if row else "0" * 32 + ":" + "0" * 64
    actual = password_hash(password, recorded.split(":", 1)[0])
    if row is None or not hmac.compare_digest(recorded, actual):
        return None
    with database(write=True) as conn:
        if not conn.execute("SELECT 1 FROM accounts WHERE id = ? AND password = ?", (row["id"], recorded)).fetchone():
            return None
        return create_session(conn, row["id"])


def current_account(conn, token):
    if not token:
        return None
    return conn.execute("""SELECT a.id, a.profile_id, a.username, a.name, a.role FROM accounts a
        JOIN sessions s ON a.id = s.account_id WHERE s.token = ? AND s.expires > ?""", (digest(token), int(time.time()))).fetchone()


def get_profile(conn, profile_id):
    row = conn.execute("SELECT * FROM profiles WHERE id = ?", (profile_id,)).fetchone()
    return dict(row) | {"fields": decode(row["fields"])}


def version_profile(conn, profile_id):
    conn.execute("UPDATE profiles SET revision = revision + 1, updated = ? WHERE id = ?", (stamp(), profile_id))


def submitted_answers(conn, profile_id):
    history = {}
    for role in QUESTIONS:
        row = conn.execute("""SELECT s.id, s.answers, s.created, a.name FROM submissions s
            LEFT JOIN accounts a ON s.account_id = a.id WHERE s.profile_id = ? AND s.role = ? ORDER BY s.id DESC LIMIT 1""",
                           (profile_id, role)).fetchone()
        if row:
            history[role] = dict(row) | {"answers": decode(row["answers"])}
    return history


def get_draft(conn, account, history=None):
    row = conn.execute("SELECT answers, position FROM drafts WHERE account_id = ?", (account["id"],)).fetchone()
    if row:
        return decode(row["answers"]), row["position"]
    history = history if history is not None else submitted_answers(conn, account["profile_id"])
    return dict(history.get(account["role"], {}).get("answers", {})), 0


def save_draft(conn, account, answers, position):
    conn.execute("""INSERT INTO drafts VALUES (?, ?, ?) ON CONFLICT(account_id)
        DO UPDATE SET answers = excluded.answers, position = excluded.position""", (account["id"], encode(answers), position))


def submit_draft(conn, account):
    latest = submitted_answers(conn, account["profile_id"])
    answers, _ = get_draft(conn, account, latest)
    if not any(answers.values()):
        raise InputError("Answer at least one question before updating the profile.")
    previous = latest.get(account["role"], {})
    if previous.get("answers") != answers or previous.get("name") is None:
        conn.execute("INSERT INTO submissions(profile_id, account_id, role, answers, created) VALUES (?, ?, ?, ?, ?)",
                     (account["profile_id"], account["id"], account["role"], encode(answers), stamp()))
        version_profile(conn, account["profile_id"])
    conn.execute("DELETE FROM drafts WHERE account_id = ?", (account["id"],))


def list_records(conn, profile_id, module=None, *, include_archived=False):
    sql = "SELECT * FROM records WHERE profile_id = ?"
    parameters = [profile_id]
    if module:
        sql += " AND module = ?"
        parameters.append(module)
    if not include_archived:
        sql += " AND archived = 0"
    rows = conn.execute(sql + " ORDER BY id DESC", parameters)
    return [dict(row) | {"fields": decode(row["fields"])} for row in rows]


def add_record(conn, profile_id, module, fields, record_id=None):
    if record_id is not None:
        updated = conn.execute("UPDATE records SET fields = ?, updated = ? WHERE id = ? AND profile_id = ? AND module = ?",
                               (encode(fields), stamp(), record_id, profile_id, module))
        if not updated.rowcount:
            raise InputError("That record is unavailable in this profile.")
        return record_id
    return conn.execute("INSERT INTO records(profile_id, module, fields, updated) VALUES (?, ?, ?, ?)",
                        (profile_id, module, encode(fields), stamp())).lastrowid
