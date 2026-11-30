"""Documents routes."""
from .core import ALLOWED_DOCUMENT_EXTENSIONS, DOCS_DIR, MAX_DOCUMENT_BYTES, Path, abort, admin_required, app, con, flash, login_required, mimetypes, redirect, render_template, request, secrets, send_from_directory, session, url_for

from .file_validation import valid_document

DOCUMENT_CATEGORIES = ["Упутства за рад", "Процедуре", "Обрасци", "Остало"]


@app.route("/dokumenti")
@login_required
def documents():
    with con() as connection:
        rows = connection.execute(
            """SELECT * FROM dokumenti
               ORDER BY category, title COLLATE NOCASE"""
        ).fetchall()
    return render_template(
        "dokumenti.html", rows=rows, categories=DOCUMENT_CATEGORIES
    )


@app.get("/dokumenti/<int:i>/preuzmi")
@login_required
def download_document(i):
    with con() as connection:
        document = connection.execute(
            "SELECT * FROM dokumenti WHERE id = ?", (i,)
        ).fetchone()
    if document is None:
        abort(404)
    return send_from_directory(
        DOCS_DIR,
        document["stored_filename"],
        as_attachment=True,
        download_name=document["original_filename"],
        mimetype=mimetypes.guess_type(document["original_filename"])[0],
    )


@app.post("/admin/dokumenti/dodaj")
@admin_required
def upload_document():
    uploaded = request.files.get("file")
    original = (uploaded.filename or "").replace("\\", "/").rsplit("/", 1)[-1] if uploaded else ""
    extension = Path(original).suffix.lower().lstrip(".")
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    category = request.form.get("category", "Остало").strip()

    if not uploaded or not original:
        flash("Изабери документ за постављање.", "error")
        return redirect(url_for("documents"))
    if extension not in ALLOWED_DOCUMENT_EXTENSIONS:
        flash("Дозвољени су PDF, Office, ODT/ODS, TXT, JPG и PNG документи.", "error")
        return redirect(url_for("documents"))
    if category not in DOCUMENT_CATEGORIES:
        flash("Изабрана категорија није исправна.", "error")
        return redirect(url_for("documents"))
    content = uploaded.read(MAX_DOCUMENT_BYTES + 1)
    if len(content) > MAX_DOCUMENT_BYTES:
        flash("Документ може бити величине до 25 MB.", "error")
        return redirect(url_for("documents"))

    if not valid_document(extension, content):
        flash("Садржај документа не одговара формату.", "error")
        return redirect(url_for("documents"))

    stored_name = f"{secrets.token_hex(16)}.{extension}"
    target = DOCS_DIR / stored_name
    target.write_bytes(content)
    display_title = title or Path(original).stem
    try:
        with con() as connection:
            connection.execute(
                """INSERT INTO dokumenti(title, description, category, original_filename,
                   stored_filename, uploaded_by) VALUES(?,?,?,?,?,?)""",
                (display_title, description, category, original, stored_name, session["username"]),
            )
    except Exception:
        target.unlink(missing_ok=True)
        raise
    flash("Документ је постављен.", "success")
    return redirect(url_for("documents"))


@app.post("/admin/dokumenti/obrisi/<int:i>")
@admin_required
def delete_document(i):
    with con() as connection:
        document = connection.execute(
            "SELECT stored_filename FROM dokumenti WHERE id = ?", (i,)
        ).fetchone()
        if document:
            connection.execute("DELETE FROM dokumenti WHERE id = ?", (i,))
    if document:
        safe_name = Path(document["stored_filename"]).name
        (DOCS_DIR / safe_name).unlink(missing_ok=True)
        flash("Документ је обрисан.", "success")
    return redirect(url_for("documents"))


