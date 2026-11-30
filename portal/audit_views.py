"""Audit views routes."""
from .core import BytesIO, StringIO, ZoneInfo, abort, admin_required, app, audit, con, csv, date, datetime, render_template, request, send_file, timedelta, timezone

AUDIT_ACTIONS = {"INSERT":"Креирање", "UPDATE":"Измена", "DELETE":"Брисање", "LOGIN":"Пријава", "LOGOUT":"Одјава", "LOGIN_FAILED":"Неуспешна пријава"}
AUDIT_ENTITIES = dict(zip(audit.TABLE_KEYS, ["Контакти", "Корисници", "Обавештења", "Активности", "Документи", "Подешавања", "Лекари", "Период распореда", "Уноси распореда"]))
AUDIT_ENTITIES["session"] = "Сесија"

@app.template_filter("local_audit_time")
def local_audit_time(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc).astimezone(ZoneInfo("Europe/Belgrade")).strftime("%d.%m.%Y. %H:%M:%S")

def audit_filters():
    filters = {k: request.args.get(k, "").strip()[:100] for k in ("actor", "action", "entity", "day")}
    clauses, params = [], []
    for k in ("actor", "action", "entity"):
        if filters[k]:
            clauses.append(k + " = ?")
            params.append(filters[k])
    if filters["day"]:
        try:
            day = date.fromisoformat(filters["day"])
            start = datetime.combine(day, datetime.min.time(), ZoneInfo("Europe/Belgrade"))
            end = start + timedelta(days=1)
            clauses.append("occurred_at >= ? AND occurred_at < ?")
            params.extend(d.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S") for d in (start,end))
        except (ValueError, OverflowError):
            abort(400)
    return filters, (" WHERE " + " AND ".join(clauses) if clauses else ""), params

@app.get("/admin/audit")
@admin_required
def audit_view():
    page = max(1, min(request.args.get("page", 1, type=int), 1000000))
    filters, where, params = audit_filters()
    with con() as connection:
        rows = connection.execute("SELECT * FROM audit_log" + where + " ORDER BY id DESC LIMIT 101 OFFSET ?", (*params,(page-1)*100)).fetchall()
    return render_template("audit.html", rows=rows[:100], page=page, has_next=len(rows)>100, filters=filters, actions=AUDIT_ACTIONS, entities=AUDIT_ENTITIES)

@app.get("/admin/audit/csv")
@admin_required
def audit_csv():
    _, where, params = audit_filters()
    with con() as connection:
        rows = connection.execute("SELECT * FROM audit_log" + where + " ORDER BY id DESC LIMIT 50001", params).fetchall()
    if len(rows)>50000:
        abort(400, description="Filter audit export to 50000 records or fewer.")
    out = StringIO()
    writer = csv.writer(out)
    writer.writerow(["UTC", "Actor", "Actor ID", "Action", "Entity", "Entity ID"])
    def safe(v):
        v = str(v if v is not None else "")
        return "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) or v.startswith(("\t", "\r", "\n")) else v
    for r in rows:
        writer.writerow([safe(r[k]) for k in ("occurred_at", "actor", "actor_id", "action", "entity", "entity_id")])
    return send_file(BytesIO(out.getvalue().encode("utf-8-sig")), mimetype="text/csv", as_attachment=True, download_name="audit.csv")


