"""Directory routes."""
from .core import DEPARTMENTS, admin_required, app, con, login_required, redirect, render_template, request, url_for

@app.route("/imenik")
@login_required
def imenik():
    query = request.args.get("q", "").strip()
    with con() as connection:
        if query:
            pattern = f"%{query}%"
            rows = connection.execute(
                """SELECT * FROM kontakti
                   WHERE ime LIKE ? OR sluzba LIKE ? OR lokal LIKE ?
                      OR telefon LIKE ? OR lokacija LIKE ?
                   ORDER BY sluzba, ime""",
                (pattern, pattern, pattern, pattern, pattern),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM kontakti ORDER BY sluzba, ime"
            ).fetchall()

    contacts_by_department = {department: [] for department in DEPARTMENTS}
    other_contacts = []
    for row in rows:
        if row["sluzba"] in contacts_by_department:
            contacts_by_department[row["sluzba"]].append(row)
        else:
            other_contacts.append(row)

    groups = [
        {"name": department, "contacts": contacts_by_department[department]}
        for department in DEPARTMENTS
    ]
    if other_contacts:
        groups.append({"name": "Остали уноси", "contacts": other_contacts})
    return render_template("imenik.html", groups=groups, q=query)


@app.route("/admin")
@admin_required
def admin():
    return render_template("admin.html")


@app.route("/admin/kontakti")
@admin_required
def admin_contacts():
    with con() as connection:
        rows = connection.execute(
            "SELECT * FROM kontakti ORDER BY sluzba, ime"
        ).fetchall()
    return render_template("admin_contacts.html", rows=rows, departments=DEPARTMENTS)


@app.post("/admin/dodaj")
@admin_required
def add():
    name = request.form.get("ime", "").strip()
    department = request.form.get("sluzba", "").strip()
    if name and department in DEPARTMENTS:
        values = [
            name,
            department,
            request.form.get("lokal", "").strip(),
            request.form.get("telefon", "").strip(),
            request.form.get("lokacija", "").strip(),
        ]
        with con() as connection:
            connection.execute(
                "INSERT INTO kontakti(ime, sluzba, lokal, telefon, lokacija) VALUES(?,?,?,?,?)",
                values,
            )
    return redirect(url_for("admin_contacts"))


@app.route("/admin/izmeni/<int:i>", methods=["GET", "POST"])
@admin_required
def edit(i):
    with con() as connection:
        row = connection.execute(
            "SELECT * FROM kontakti WHERE id = ?", (i,)
        ).fetchone()
        if row is None:
            return redirect(url_for("admin_contacts"))
        if request.method == "POST":
            name = request.form.get("ime", "").strip()
            department = request.form.get("sluzba", "").strip()
            if name and department in DEPARTMENTS:
                values = [
                    name,
                    department,
                    request.form.get("lokal", "").strip(),
                    request.form.get("telefon", "").strip(),
                    request.form.get("lokacija", "").strip(),
                    i,
                ]
                connection.execute(
                    """UPDATE kontakti SET ime=?, sluzba=?, lokal=?, telefon=?,
                       lokacija=? WHERE id=?""",
                    values,
                )
            return redirect(url_for("admin_contacts"))
    return render_template("edit.html", r=row, departments=DEPARTMENTS)


@app.post("/admin/obrisi/<int:i>")
@admin_required
def delete(i):
    with con() as connection:
        connection.execute("DELETE FROM kontakti WHERE id = ?", (i,))
    return redirect(url_for("admin_contacts"))


