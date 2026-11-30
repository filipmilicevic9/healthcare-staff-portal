"""Announcements routes."""
from .core import NOTICE_TYPES, admin_required, app, con, flash, login_required, redirect, render_template, request, url_for

@app.route("/obavestenja")
@login_required
def announcements():
    with con() as connection:
        rows = connection.execute(
            """SELECT * FROM obavestenja
               ORDER BY CASE kind WHEN 'hitno' THEN 0 WHEN 'vazno' THEN 1 ELSE 2 END,
                        created_at DESC"""
        ).fetchall()
    return render_template("obavestenja.html", rows=rows, notice_types=NOTICE_TYPES)


@app.route("/admin/obavestenja", methods=["GET", "POST"])
@admin_required
def manage_announcements():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        kind = request.form.get("kind", "obavestenje").strip()
        if not title or not body or kind not in NOTICE_TYPES:
            flash("Унеси наслов, текст и исправну врсту обавештења.", "error")
        else:
            with con() as connection:
                connection.execute(
                    "INSERT INTO obavestenja(title, body, kind) VALUES(?,?,?)",
                    (title, body, kind),
                )
            flash("Обавештење је објављено.", "success")
            return redirect(url_for("manage_announcements"))
    with con() as connection:
        rows = connection.execute(
            """SELECT * FROM obavestenja
               ORDER BY CASE kind WHEN 'hitno' THEN 0 WHEN 'vazno' THEN 1 ELSE 2 END,
                        created_at DESC"""
        ).fetchall()
    return render_template(
        "admin_obavestenja.html", rows=rows, notice_types=NOTICE_TYPES
    )


@app.route("/admin/obavestenja/izmeni/<int:i>", methods=["GET", "POST"])
@admin_required
def edit_announcement(i):
    with con() as connection:
        row = connection.execute("SELECT * FROM obavestenja WHERE id = ?", (i,)).fetchone()
        if row is None:
            return redirect(url_for("manage_announcements"))
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            body = request.form.get("body", "").strip()
            kind = request.form.get("kind", "obavestenje").strip()
            if title and body and kind in NOTICE_TYPES:
                connection.execute(
                    """UPDATE obavestenja SET title=?, body=?, kind=?,
                       updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                    (title, body, kind, i),
                )
                flash("Обавештење је измењено.", "success")
            else:
                flash("Унеси наслов, текст и исправну врсту обавештења.", "error")
            return redirect(url_for("manage_announcements"))
    return render_template("edit_obavestenje.html", row=row, notice_types=NOTICE_TYPES)


@app.post("/admin/obavestenja/obrisi/<int:i>")
@admin_required
def delete_announcement(i):
    with con() as connection:
        connection.execute("DELETE FROM obavestenja WHERE id = ?", (i,))
    flash("Обавештење је обрисано.", "success")
    return redirect(url_for("manage_announcements"))


