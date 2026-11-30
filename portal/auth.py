"""Auth routes."""
from .security import reserve_attempt
import os
import secrets
import hmac

# Equal-cost password verification for unknown accounts.

from .core import abort, SCHEDULE_SERVICES, PASSWORD_MIN_LENGTH, admin_required, app, audit, check_password_hash, con, flash, generate_password_hash, login_required, redirect, render_template, request, session, sqlite3, url_for, user_count, valid_username

_DUMMY_HASH = generate_password_hash("not-a-real-account")

@app.route("/setup", methods=["GET", "POST"])
def setup():
    if user_count():
        return redirect(url_for("login"))
    if request.method == "POST":
        expected = os.environ.get("PORTAL_SETUP_TOKEN", "")
        supplied = request.form.get("setup_token", "")
        if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()):
            abort(403)
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        confirmation = request.form.get("confirmation", "")
        if not valid_username(username):
            flash("Корисничко име мора имати 3–40 слова, бројева или знакова . _ -.", "error")
        elif len(password) < PASSWORD_MIN_LENGTH:
            flash(f"Лозинка мора имати најмање {PASSWORD_MIN_LENGTH} карактера.", "error")
        elif password != confirmation:
            flash("Лозинке се не поклапају.", "error")
        else:
            try:
                with con() as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    if connection.execute("SELECT COUNT(*) FROM korisnici").fetchone()[0]:
                        flash("Администраторски налог је већ направљен. Пријавите се.", "error")
                        return redirect(url_for("login"))
                    cursor = connection.execute(
                        "INSERT INTO korisnici(username, password_hash, role) VALUES(?,?, 'admin')",
                        (username, generate_password_hash(password)),
                    )
                session.clear()
                session.permanent = True
                session.update(user_id=cursor.lastrowid, username=username, role="admin", session_version=0)
                return redirect(url_for("home"))
            except sqlite3.IntegrityError:
                flash("Овај налог је већ направљен. Пријавите се.", "error")
                return redirect(url_for("login"))
    return render_template("setup.html", min_password_length=PASSWORD_MIN_LENGTH)


@app.route("/login", methods=["GET", "POST"])
def login():
    if not user_count():
        return redirect(url_for("setup"))
    if session.get("user_id"):
        return redirect(url_for("home"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with con() as connection:
            user = connection.execute(
                "SELECT * FROM korisnici WHERE username = ? COLLATE NOCASE", (username,)
            ).fetchone()
        with con() as connection:
            allowed = reserve_attempt(connection, request.remote_addr or "unknown")
        if not allowed:
            return render_template("login.html"), 429, {"Retry-After": "300"}
        valid = check_password_hash(user["password_hash"] if user else _DUMMY_HASH, password)
        if user and user["active"] and valid:
            with con() as connection:
                audit.record(connection, user["id"], user["username"], "LOGIN", "session")
            session.clear()
            session.permanent = True
            session.update(
                user_id=user["id"], username=user["username"], role=user["role"], session_version=user["session_version"]
            )
            return redirect(url_for("home"))
        with con() as connection:
            audit.record(connection, user["id"] if user else None, user["username"] if user else "anonymous", "LOGIN_FAILED", "session")
        flash("Корисничко име или лозинка нису исправни.", "error")
    return render_template("login.html")


@app.post("/logout")
@login_required
def logout():
    with con() as connection:
        audit.record(connection, session.get("user_id"), session["username"], "LOGOUT", "session")
    session.clear()
    return redirect(url_for("login"))


@app.route("/admin/korisnici", methods=["GET", "POST"])
@admin_required
def users_admin():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "technician")
        services = request.form.getlist("services")
        if not valid_username(username):
            flash("Корисничко име мора имати 3–40 слова, бројева или знакова . _ -.", "error")
        elif len(password) < PASSWORD_MIN_LENGTH:
            flash(f"Лозинка мора имати најмање {PASSWORD_MIN_LENGTH} карактера.", "error")
        elif not valid_access(role, services):
            flash("Изабрана улога није исправна.", "error")
        else:
            try:
                with con() as connection:
                    connection.execute(
                        "INSERT INTO korisnici(username, password_hash, role, access_profile, services) VALUES(?,?,?,?,?)",
                        (username, generate_password_hash(password), *access_values(role, services)),
                    )
                flash("Налог је направљен.", "success")
                return redirect(url_for("users_admin"))
            except sqlite3.IntegrityError:
                flash("Корисничко име већ постоји.", "error")

    with con() as connection:
        users = connection.execute(
            "SELECT id, username, role, created_at, access_profile, services, active FROM korisnici ORDER BY username"
        ).fetchall()
    return render_template("korisnici.html", users=users, services=SCHEDULE_SERVICES, min_password_length=PASSWORD_MIN_LENGTH)


def valid_access(role, services):
    return role in ('admin','technician','responsible') and all(x in SCHEDULE_SERVICES for x in services) and (role != 'responsible' or bool(services))

def access_values(role, services):
    return ('admin' if role == 'admin' else 'korisnik', 'responsible' if role == 'responsible' else 'technician', ','.join(sorted(set(services))) if role == 'responsible' else '')

@app.post('/admin/korisnici/izmeni/<int:i>')
@admin_required
def edit_user(i):
    role = request.form.get('role','')
    services = request.form.getlist('services')
    active = int(request.form.get('active') == '1')
    if not valid_access(role, services) or i == session.get('user_id'):
        flash('Измена није дозвољена или подаци нису исправни.', 'error')
        return redirect(url_for('users_admin'))
    with con() as db:
        db.execute('BEGIN IMMEDIATE')
        target = db.execute("SELECT role, active FROM korisnici WHERE id=?", (i,)).fetchone()
        if not target:
            abort(404)
        if target['role']=='admin' and target['active'] and (role!='admin' or not active):
            if db.execute("SELECT COUNT(*) FROM korisnici WHERE role='admin' AND active=1").fetchone()[0] <= 1:
                flash('Мора остати бар један активан администратор.', 'error')
                return redirect(url_for('users_admin'))
        db.execute('UPDATE korisnici SET role=?, access_profile=?, services=?, active=?, session_version=session_version+1 WHERE id=?', (*access_values(role, services), active, i))
    flash('Права приступа су сачувана.', 'success')
    return redirect(url_for('users_admin'))

@app.post("/admin/korisnici/obrisi/<int:i>")
@admin_required
def delete_user(i):
    if i == session.get("user_id"):
        flash("Не можете обрисати налог са ког сте пријављени.", "error")
        return redirect(url_for("users_admin"))
    with con() as connection:
        connection.execute("BEGIN IMMEDIATE")
        target = connection.execute(
            "SELECT id, role, active FROM korisnici WHERE id = ?", (i,)
        ).fetchone()
        if target is None:
            return redirect(url_for("users_admin"))
        if target["role"] == "admin" and target["active"]:
            admin_count = connection.execute(
                "SELECT COUNT(*) FROM korisnici WHERE role = 'admin' AND active=1"
            ).fetchone()[0]
            if admin_count <= 1:
                flash("Мора остати бар један администратор.", "error")
                return redirect(url_for("users_admin"))
        connection.execute("DELETE FROM korisnici WHERE id = ?", (i,))
    flash("Налог је обрисан.", "success")
    return redirect(url_for("users_admin"))


@app.route("/lozinka", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        confirmation = request.form.get("confirmation", "")
        with con() as connection:
            user = connection.execute(
                "SELECT password_hash FROM korisnici WHERE id = ?",
                (session["user_id"],),
            ).fetchone()
            if not user or not check_password_hash(user["password_hash"], current):
                flash("Тренутна лозинка није исправна.", "error")
            elif len(new) < PASSWORD_MIN_LENGTH:
                flash(f"Нова лозинка мора имати најмање {PASSWORD_MIN_LENGTH} карактера.", "error")
            elif new != confirmation:
                flash("Нове лозинке се не поклапају.", "error")
            else:
                connection.execute(
                    "UPDATE korisnici SET password_hash = ?, session_version=session_version+1 WHERE id = ? AND password_hash=?",
                    (generate_password_hash(new), session["user_id"], user["password_hash"]),
                )
                session.clear()
                flash("Пријавите се поново.", "success")
                return redirect(url_for("login"))
    return render_template("lozinka.html", min_password_length=PASSWORD_MIN_LENGTH)


