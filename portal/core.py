from contextlib import contextmanager
from functools import wraps
import calendar
import hmac
import mimetypes
import os
from pathlib import Path
import re
import secrets
import sqlite3
from io import BytesIO
from datetime import date, timedelta, datetime, timezone
from zoneinfo import ZoneInfo
import csv
from io import StringIO
from urllib.parse import urlparse

from flask import (
    Flask,
    has_request_context,
    abort,
    jsonify,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    send_file,
    session,
    url_for,
)
import audit
from werkzeug.security import check_password_hash, generate_password_hash

from .config import ROOT, DB, SECRET_FILE, DOCS_DIR, LOGO_DIR, MAX_DOCUMENT_BYTES, MAX_LOGO_BYTES, ALLOWED_DOCUMENT_EXTENSIONS, ALLOWED_LOGO_EXTENSIONS, NOTICE_TYPES, DEPARTMENTS, PASSWORD_MIN_LENGTH, USERNAME_PATTERN, load_secret_key

app = Flask(__name__, template_folder=str(ROOT / "templates"), static_folder=str(ROOT / "static"))
app.secret_key = load_secret_key()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("PORTAL_HTTPS") == "1",
    MAX_CONTENT_LENGTH=MAX_DOCUMENT_BYTES,
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)
@contextmanager
def con():
    connection = sqlite3.connect(DB)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.create_function("audit_actor_id", 0, lambda: session.get("user_id") if has_request_context() else None)
        connection.create_function("audit_actor", 0, lambda: session.get("username", "system") if has_request_context() else "system")
        with connection:
            yield connection
    finally:
        connection.close()


def init():
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    with con() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS kontakti (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ime TEXT NOT NULL,
                sluzba TEXT NOT NULL,
                lokal TEXT,
                telefon TEXT,
                lokacija TEXT
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS korisnici (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'korisnik')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        # Preserve the legacy role constraint: non-admin subtype lives in access_profile.
        columns = {r[1] for r in connection.execute('PRAGMA table_info(korisnici)')}
        for name, definition in [('access_profile', "TEXT NOT NULL DEFAULT 'technician'"), ('services', "TEXT NOT NULL DEFAULT ''"), ('active', 'INTEGER NOT NULL DEFAULT 1'), ('session_version', 'INTEGER NOT NULL DEFAULT 0')]:
            if name not in columns:
                connection.execute(f'ALTER TABLE korisnici ADD COLUMN {name} {definition}')
        connection.execute(
            """CREATE TABLE IF NOT EXISTS obavestenja (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                kind TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS aktivnosti (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                event_date TEXT NOT NULL,
                event_time TEXT,
                location TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS dokumenti (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                category TEXT NOT NULL,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL UNIQUE,
                uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                uploaded_by TEXT NOT NULL
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS podesavanja (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS raspored_lekari (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sluzba TEXT NOT NULL,
                ime TEXT NOT NULL,
                redosled INTEGER NOT NULL DEFAULT 0,
                aktivan INTEGER NOT NULL DEFAULT 1
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS raspored_period (
                sluzba TEXT PRIMARY KEY,
                datum_od TEXT NOT NULL,
                datum_do TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS raspored_unosi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sluzba TEXT NOT NULL,
                lekar_id INTEGER NOT NULL,
                datum TEXT NOT NULL,
                smena TEXT NOT NULL DEFAULT '',
                detalj1 TEXT NOT NULL DEFAULT '',
                detalj2 TEXT NOT NULL DEFAULT '',
                updated_by TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(sluzba, lekar_id, datum),
                FOREIGN KEY(lekar_id) REFERENCES raspored_lekari(id) ON DELETE CASCADE
            )"""
        )
        if 'zvanje' not in {r[1] for r in connection.execute('PRAGMA table_info(raspored_lekari)')}:
            connection.execute("ALTER TABLE raspored_lekari ADD COLUMN zvanje TEXT NOT NULL DEFAULT ''")
        if connection.execute("SELECT COUNT(*) FROM raspored_lekari WHERE sluzba='deca'").fetchone()[0] == 0:
            connection.executemany(
                "INSERT INTO raspored_lekari(sluzba, ime, redosled) VALUES('deca', ?, ?)",
                [(f"Лекар {i}", i) for i in range(1, 8)],
            )
        from .integrity import install_guards
        install_guards(connection)
        audit.install(connection)
        from .history import migrate
        migrate(connection)
        from .concurrency import install
        install(connection)


def get_setting(key, default=""):
    with con() as connection:
        row = connection.execute(
            "SELECT value FROM podesavanja WHERE key = ?", (key,)
        ).fetchone()
    return row["value"] if row else default


def set_setting(key, value):
    with con() as connection:
        connection.execute(
            "INSERT INTO podesavanja(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def valid_sheets_url(value):
    parsed = urlparse(value)
    return (
        parsed.scheme == "https"
        and parsed.hostname == "docs.google.com"
        and parsed.path.startswith("/spreadsheets/")
    )


def user_count():
    with con() as connection:
        return connection.execute("SELECT COUNT(*) FROM korisnici").fetchone()[0]


def valid_username(username):
    return bool(USERNAME_PATTERN.fullmatch(username))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user_id = session.get("user_id")
        if not user_id:
            return redirect(url_for("login"))
        with con() as connection:
            user = connection.execute(
                "SELECT username, role, access_profile, services, active, session_version FROM korisnici WHERE id = ?", (user_id,)
            ).fetchone()
        if user is None or not user["active"] or session.get("session_version") != user["session_version"]:
            session.clear()
            return redirect(url_for("login"))
        session["username"] = user["username"]
        session["role"] = user["role"]
        session["access_profile"] = user["access_profile"]
        session["services"] = user["services"].split(",")
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if session.get("role") != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


SCHEDULE_SERVICES = {'deca':'Дечја служба', 'specijalisticka':'Специјалистичка служба', 'opsta':'Општа медицина', 'skola':'Школска медицина', 'stomatologija':'Стоматологија', 'ginekologija':'Гинекологија', 'kneginja':'Кнегиња Зорка'}

def can_edit_schedule(service):
    return session.get('role') == 'admin' or (session.get('access_profile') == 'responsible' and service in session.get('services', []))

def schedule_required(service):
    def decorate(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if not can_edit_schedule(service):
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorate

@app.context_processor
def template_values():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    logo = get_setting("portal_logo")
    logo_path = LOGO_DIR / logo if logo else None
    if logo_path and not logo_path.is_file():
        logo = ""
    return {
        "can_edit_schedule": can_edit_schedule,
        "csrf_token": session["_csrf_token"],
        "demo_mode": os.environ.get("PORTAL_DEMO") == "1",
        "portal_logo": logo,
        "schedule_sheet_url": get_setting("schedule_sheet_url"),
    }


@app.before_request
def verify_csrf():
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("_csrf_token", "")
        submitted = request.form.get("_csrf_token", "") or request.headers.get("X-CSRF-Token", "")
        if not expected or not hmac.compare_digest(expected, submitted):
            abort(400, description="Захтев није валидан. Освежите страницу и покушајте поново.")


@app.errorhandler(413)
def request_too_large(_error):
    return render_template(
        "error.html",
        title="Фајл је превелик",
        message="Дозвољена величина отпремања је до 25 MB.",
    ), 413



@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(500)
def portal_error(error):
    messages = {403: "Немате дозволу за приступ.", 404: "Страница није пронађена.", 500: "Дошло је до грешке. Покушајте поново."}
    # Standalone template avoids database access during error handling.
    return app.jinja_env.get_template("standalone_error.html").render(code=error.code, message=messages[error.code]), error.code


@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    if app.config["SESSION_COOKIE_SECURE"]:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response


from .concurrency import Conflict
@app.errorhandler(Conflict)
def schedule_conflict(error):
    if request.is_json or request.headers.get("X-Schedule-Autosave") == "1":
        return jsonify(ok=False,error=str(error)),409
    return str(error),409
