"""Calendar views routes."""
from .core import admin_required, app, calendar, con, date, flash, login_required, re, redirect, render_template, request, url_for

def activity_values(form):
    title = form.get("title", "").strip()
    description = form.get("description", "").strip()
    event_date = form.get("event_date", "").strip()
    event_time = form.get("event_time", "").strip()
    location = form.get("location", "").strip()
    try:
        parsed = date.fromisoformat(event_date)
        if not 1900 <= parsed.year <= 9998:
            return None
        event_date = parsed.isoformat()
    except ValueError:
        return None
    if event_time and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", event_time):
        return None
    if not title or len(title) > 180 or len(location) > 180 or len(description) > 5000:
        return None
    return title, description, event_date, event_time, location


@app.route("/kalendar")
@login_required
def calendar_view():
    today = date.today()
    try:
        year_text, month_text = request.args.get("month", "").split("-", 1)
        year, month = int(year_text), int(month_text)
        if not 1 <= month <= 12 or not 1900 <= year <= 9998:
            raise ValueError
    except (ValueError, TypeError):
        year, month = today.year, today.month

    first = date(year, month, 1)
    if month == 12:
        last = date(year, 12, 31)
        following = date(year + 1, 1, 1)
    else:
        following = date(year, month + 1, 1)
        last = date.fromordinal(following.toordinal() - 1)
    previous = date(year - 1, 12, 1) if month == 1 else date(year, month - 1, 1)

    with con() as connection:
        event_rows = connection.execute(
            """SELECT * FROM aktivnosti WHERE event_date BETWEEN ? AND ?
               ORDER BY event_date, COALESCE(event_time, '')""",
            (first.isoformat(), last.isoformat()),
        ).fetchall()
    events_by_day = {}
    for event in event_rows:
        events_by_day.setdefault(event["event_date"], []).append(event)

    weeks = []
    for week in calendar.Calendar(firstweekday=calendar.MONDAY).monthdatescalendar(year, month):
        days = []
        for day in week:
            days.append({
                "date": day.isoformat(),
                "number": day.day,
                "in_month": day.month == month,
                "is_today": day == today,
                "events": events_by_day.get(day.isoformat(), []),
            })
        weeks.append(days)

    month_names = [
        "", "јануар", "фебруар", "март", "април", "мај", "јун",
        "јул", "август", "септембар", "октобар", "новембар", "децембар",
    ]
    return render_template(
        "kalendar.html",
        weeks=weeks,
        month_label=f"{month_names[month].capitalize()} {year}",
        previous_month=f"{previous.year:04d}-{previous.month:02d}",
        next_month=f"{following.year:04d}-{following.month:02d}",
    )


@app.route("/admin/aktivnosti", methods=["GET", "POST"])
@admin_required
def manage_activities():
    if request.method == "POST":
        values = activity_values(request.form)
        if not values:
            flash("Унеси назив и исправан датум и време активности.", "error")
        else:
            with con() as connection:
                connection.execute(
                    """INSERT INTO aktivnosti(title, description, event_date, event_time, location)
                       VALUES(?,?,?,?,?)""",
                    values,
                )
            flash("Активност је додата у календар.", "success")
            return redirect(url_for("calendar_view", month=values[2][:7]) + "#day-" + values[2])
    with con() as connection:
        rows = connection.execute(
            """SELECT * FROM aktivnosti
               ORDER BY event_date DESC, COALESCE(event_time, '') DESC"""
        ).fetchall()
    return render_template("admin_aktivnosti.html", rows=rows)


@app.route("/admin/aktivnosti/izmeni/<int:i>", methods=["GET", "POST"])
@admin_required
def edit_activity(i):
    with con() as connection:
        row = connection.execute("SELECT * FROM aktivnosti WHERE id = ?", (i,)).fetchone()
        if row is None:
            return redirect(url_for("manage_activities"))
        if request.method == "POST":
            values = activity_values(request.form)
            if values:
                connection.execute(
                    """UPDATE aktivnosti SET title=?, description=?, event_date=?,
                       event_time=?, location=? WHERE id=?""",
                    (*values, i),
                )
                flash("Активност је измењена.", "success")
                return redirect(url_for("calendar_view", month=values[2][:7]) + "#day-" + values[2])
            else:
                flash("Унеси назив и исправан датум и време активности.", "error")
            return redirect(url_for("manage_activities"))
    return render_template("edit_aktivnost.html", row=row)


@app.post("/admin/aktivnosti/obrisi/<int:i>")
@admin_required
def delete_activity(i):
    with con() as connection:
        connection.execute("DELETE FROM aktivnosti WHERE id = ?", (i,))
    flash("Активност је обрисана.", "success")
    return redirect(url_for("manage_activities"))


