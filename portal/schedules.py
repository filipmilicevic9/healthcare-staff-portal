from .concurrency import revision, check
"""Schedules routes."""
from .core import has_request_context, schedule_required, BytesIO, Path, abort, admin_required, app, con, date, flash, jsonify, login_required, redirect, render_template, request, send_file, session, timedelta, url_for

def _radni_dani(datum_od, datum_do):
    start = date.fromisoformat(datum_od)
    end = date.fromisoformat(datum_do)
    days = []
    current = start
    while current <= end and len(days) < 5:
        if current.weekday() < 5:
            days.append(current)
        current += timedelta(days=1)
    return days


def _deca_detalj_opcije(smena, slot):
    if smena == "преподне":
        vreme = "07-10" if slot == 1 else "10:30-13:30"
    elif smena == "поподне":
        vreme = "13:30-16:30" if slot == 1 else "16:30-20"
    else:
        return []
    return [f"здрава {vreme}", f"болесна {vreme}"]


def _normalizuj_detalj(smena, slot, vrednost):
    vrednost = str(vrednost or "").strip()
    return vrednost if vrednost in _deca_detalj_opcije(smena, slot) else ""


def _raspored_deca_payload(selected_week=None):
    with con() as connection:
        connection.execute("BEGIN")
        rev=revision(connection,"deca")
        doctors = connection.execute(
            "SELECT id, ime FROM raspored_lekari WHERE sluzba='deca' AND aktivan=1 ORDER BY redosled, id"
        ).fetchall()
        period = connection.execute(
            "SELECT datum_od, datum_do FROM raspored_period WHERE sluzba='deca'"
        ).fetchone()
        selected = selected_week or (session.get('deca_week') if has_request_context() else None)
        if selected or not period:
            today = date.fromisoformat(selected) if selected else date.today()
            monday = today - timedelta(days=today.weekday())
            friday = monday + timedelta(days=4)
            period = {"datum_od": monday.isoformat(), "datum_do": friday.isoformat()}
        days = _radni_dani(period["datum_od"], period["datum_do"])
        rows = connection.execute(
            "SELECT * FROM raspored_unosi WHERE sluzba='deca' AND datum BETWEEN ? AND ?",
            (period["datum_od"], period["datum_do"]),
        ).fetchall()
    entries = {(r["lekar_id"], r["datum"]): dict(r) for r in rows}
    day_names = ["Понедељак", "Уторак", "Среда", "Четвртак", "Петак"]
    return {
        "revision": rev, "datum_od": period["datum_od"], "datum_do": period["datum_do"],
        "lekari": [dict(d) for d in doctors],
        "dani": [{"datum": d.isoformat(), "naziv": day_names[d.weekday()]} for d in days],
        "unosi": [entries.get((d["id"], day.isoformat()), {
            "lekar_id": d["id"], "datum": day.isoformat(), "smena": "", "detalj1": "", "detalj2": ""
        }) for day in days for d in doctors],
    }


@app.route("/raspored")
@login_required
def doctor_schedule():
    return render_template("raspored.html", schedule=_raspored_deca_payload())


@app.post("/api/raspored/deca/unosi")
@schedule_required("deca")
def schedule_deca_entry():
    data = request.get_json(silent=True) or {}
    try:
        doctor_id = int(data.get("lekar_id"))
        work_date = date.fromisoformat(str(data.get("datum", ""))).isoformat()
    except (TypeError, ValueError):
        return jsonify(ok=False, error="Неисправан лекар или датум."), 400
    shift = str(data.get("smena", "")).strip()
    allowed = {"", "преподне", "поподне", "ОДСУТНА", "ПРАЗНИК"}
    if shift not in allowed:
        return jsonify(ok=False, error="Неисправна смена."), 400

    with con() as connection:
        check(connection,"deca",data.get("revision"))
        doctor = connection.execute(
            "SELECT id FROM raspored_lekari WHERE id=? AND sluzba='deca' AND aktivan=1", (doctor_id,)
        ).fetchone()
        if not doctor:
            return jsonify(ok=False, error="Лекар није пронађен."), 404
        old = connection.execute(
            "SELECT detalj1, detalj2 FROM raspored_unosi WHERE sluzba='deca' AND lekar_id=? AND datum=?",
            (doctor_id, work_date),
        ).fetchone()
        # Promena smene ne bira automatski zdrava/bolesna. Samo određuje ponuđene satnice.
        detail1 = _normalizuj_detalj(shift, 1, old["detalj1"] if old else "")
        detail2 = _normalizuj_detalj(shift, 2, old["detalj2"] if old else "")
        if shift in ("ОДСУТНА", "ПРАЗНИК", ""):
            detail1 = detail2 = ""
        connection.execute(
            """INSERT INTO raspored_unosi(sluzba, lekar_id, datum, smena, detalj1, detalj2, updated_by)
               VALUES('deca',?,?,?,?,?,?)
               ON CONFLICT(sluzba, lekar_id, datum) DO UPDATE SET
               smena=excluded.smena, detalj1=excluded.detalj1, detalj2=excluded.detalj2,
               updated_by=excluded.updated_by, updated_at=CURRENT_TIMESTAMP""",
            (doctor_id, work_date, shift, detail1, detail2, session.get("username")),
        )
        rev=revision(connection,"deca")
    return jsonify(ok=True, revision=rev, lekar_id=doctor_id, datum=work_date, smena=shift,
                   detalj1=detail1, detalj2=detail2,
                   opcije1=_deca_detalj_opcije(shift, 1), opcije2=_deca_detalj_opcije(shift, 2))


@app.post("/api/raspored/deca/detalj")
@schedule_required("deca")
def schedule_deca_detail():
    data = request.get_json(silent=True) or {}
    try:
        doctor_id = int(data.get("lekar_id"))
        work_date = date.fromisoformat(str(data.get("datum", ""))).isoformat()
        slot = int(data.get("slot"))
    except (TypeError, ValueError):
        return jsonify(ok=False, error="Неисправан унос."), 400
    if slot not in (1, 2):
        return jsonify(ok=False, error="Неисправно поље."), 400
    value = str(data.get("vrednost", "")).strip()
    with con() as connection:
        check(connection,"deca",data.get("revision"))
        row = connection.execute(
            "SELECT smena FROM raspored_unosi WHERE sluzba='deca' AND lekar_id=? AND datum=?",
            (doctor_id, work_date),
        ).fetchone()
        if not row or row["smena"] not in ("преподне", "поподне"):
            return jsonify(ok=False, error="Прво изабери смену."), 400
        allowed = [""] + _deca_detalj_opcije(row["smena"], slot)
        if value not in allowed:
            return jsonify(ok=False, error="Неисправан избор."), 400
        column = "detalj1" if slot == 1 else "detalj2"
        connection.execute(
            f"UPDATE raspored_unosi SET {column}=?, updated_by=?, updated_at=CURRENT_TIMESTAMP WHERE sluzba='deca' AND lekar_id=? AND datum=?",
            (value, session.get("username"), doctor_id, work_date),
        )
        rev=revision(connection,"deca")
    return jsonify(ok=True, revision=rev, vrednost=value)


@app.post("/api/raspored/deca/datumi")
@login_required
def schedule_deca_dates():
    data = request.get_json(silent=True) or {}
    try:
        selected = date.fromisoformat(str(data.get("datum_od", "")))
    except ValueError:
        return jsonify(ok=False, error="Изабери исправан датум."), 400
    # Који год датум корисник кликне, приказује се цела његова радна недеља пон-пет.
    monday = selected - timedelta(days=selected.weekday())
    friday = monday + timedelta(days=4)
    session['deca_week'] = monday.isoformat()
    return jsonify(ok=True, schedule=_raspored_deca_payload())


@app.post("/api/raspored/deca/restart")
@schedule_required("deca")
def schedule_deca_restart():
    try:
        selected = date.fromisoformat((request.get_json(silent=True) or {}).get('week', ''))
        if selected.weekday() != 0: raise ValueError()
        period = _raspored_deca_payload(selected.isoformat())
    except (ValueError, TypeError, OverflowError):
        return jsonify(ok=False, error="Invalid week"), 400
    with con() as connection:
        check(connection,"deca",(request.get_json(silent=True) or {}).get("revision"))
        connection.execute("DELETE FROM raspored_unosi WHERE sluzba='deca' AND datum BETWEEN ? AND ?", (period['datum_od'], period['datum_do']))
    return jsonify(ok=True, schedule=_raspored_deca_payload(selected.isoformat()))


@app.get("/raspored/deca/pdf")
@login_required
def schedule_deca_pdf():
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    except ImportError:
        abort(500, description="PDF модул није инсталиран. Покрени POKRENI.bat поново.")

    font_candidates = [
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    bold_candidates = [
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    regular = next((p for p in font_candidates if Path(p).is_file()), None)
    bold = next((p for p in bold_candidates if Path(p).is_file()), regular)
    if not regular:
        abort(500, description="Није пронађен фонт за PDF.")
    pdfmetrics.registerFont(TTFont("PortalPDF", regular))
    pdfmetrics.registerFont(TTFont("PortalPDFBold", bold))

    from xml.sax.saxutils import escape
    from reportlab.lib.enums import TA_LEFT
    data = _raspored_deca_payload()
    entry_map = {(e["lekar_id"], e["datum"]): e for e in data["unosi"]}
    buffer = BytesIO()
    paper = landscape(A4)
    margin_x = 30
    doc = SimpleDocTemplate(buffer, pagesize=paper, rightMargin=margin_x, leftMargin=margin_x,
                            topMargin=24, bottomMargin=22, title="Распоред рада лекара — Деца")
    navy = colors.HexColor("#18354B")
    line = colors.HexColor("#DCE5EB")
    muted = colors.HexColor("#5D7080")
    green = "#147A4A"
    red = "#B42332"
    normal = ParagraphStyle("cell", fontName="PortalPDF", fontSize=8, leading=11, alignment=TA_CENTER,
                            textColor=navy, spaceAfter=0, spaceBefore=0)
    name_style = ParagraphStyle("name", parent=normal, fontName="PortalPDFBold", fontSize=8.2,
                                leading=11.2, alignment=TA_LEFT)
    head_style = ParagraphStyle("head", parent=normal, fontName="PortalPDFBold", fontSize=9.5,
                                leading=13, textColor=colors.white)
    subtitle = ParagraphStyle("subtitle", parent=normal, fontSize=9, leading=13, textColor=muted)
    title = ParagraphStyle("title", parent=normal, fontName="PortalPDFBold", fontSize=17,
                           leading=22, textColor=navy)
    fmt = lambda d: f"{d[8:10]}.{d[5:7]}.{d[:4]}."
    story = [Paragraph("ДОМ ЗДРАВЉА ВРАЧАР", subtitle), Spacer(1, 4),
             Paragraph("РАСПОРЕД РАДА ЛЕКАРА", title), Spacer(1, 3),
             Paragraph("Служба за заштиту деце", subtitle), Spacer(1, 7),
             Paragraph(f"{fmt(data['datum_od'])} — {fmt(data['datum_do'])}",
                       ParagraphStyle("period", parent=normal, fontName="PortalPDFBold", fontSize=10, leading=13)),
             Spacer(1, 16)]
    headers = [Paragraph("ЛЕКАР", head_style)] + [Paragraph(f"{escape(d['naziv'])}<br/><font size='8'>{fmt(d['datum'])}</font>", head_style) for d in data["dani"]]
    rows = [headers]
    for doctor in data["lekari"]:
        row = [Paragraph(escape(doctor["ime"]), name_style)]
        for day in data["dani"]:
            e = entry_map.get((doctor["id"], day["datum"]), {})
            shift = e.get("smena", "")
            if shift in ("ОДСУТНА", "ПРАЗНИК"):
                cell_text = f'<font color="#4D5964"><b>{escape(shift)}</b></font>'
            else:
                parts = []
                if shift:
                    label = "Пре подне" if shift == "преподне" else "После подне" if shift == "поподне" else shift
                    parts.append(f'<font color="#41596D"><b>{escape(label)}</b></font>')
                for key in ("detalj1", "detalj2"):
                    detail = e.get(key, "") or ""
                    if detail:
                        col = green if detail.startswith("здрава") else red if detail.startswith("болесна") else "#18354B"
                        parts.append(f'<font color="{col}"><b>{escape(detail)}</b></font>')
                cell_text = "<br/>".join(parts)
            row.append(Paragraph(cell_text, normal))
        rows.append(row)
    available = paper[0] - 2 * margin_x
    first = 167
    other = (available - first) / 5
    table = Table(rows, colWidths=[first] + [other] * 5, rowHeights=[44] + [48] * len(data["lekari"]), repeatRows=1,
                  hAlign="CENTER")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 1), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, 0), (-1, 0), 1, navy),
        ("LINEBELOW", (0, 1), (-1, -1), 0.45, line),
        ("LINEAFTER", (0, 0), (-2, -1), 0.45, line),
        ("BOX", (0, 0), (-1, -1), 0.8, line),
    ]
    for row_idx in range(1, len(rows)):
        commands.append(("BACKGROUND", (0, row_idx), (-1, row_idx), colors.white if row_idx % 2 else colors.HexColor("#F4F8FA")))
    table.setStyle(TableStyle(commands))
    story.append(table)
    story.extend([Spacer(1, 13), Paragraph("Зелено — здрава деца    •    Црвено — болесна деца", subtitle)])
    doc.build(story)
    buffer.seek(0)
    filename = f"Deca_{data['datum_od']}_{data['datum_do']}.pdf"
    response = send_file(buffer, mimetype="application/pdf", as_attachment=False, download_name=filename)
    response.headers["Content-Disposition"] = f'inline; filename="{filename}"'
    response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/admin/raspored/deca/lekari")
@schedule_required("deca")
def schedule_deca_doctors():
    # Broj lekara nije fiksan. Prazna polja se ignorišu, a prikazuju se samo aktivni lekari.
    names = [str(n).strip() for n in request.form.getlist("lekari") if str(n).strip()]
    if not names:
        flash("Унеси бар једног лекара.", "error")
        return redirect(url_for("doctor_schedule"))
    if len(names) > 20:
        flash("Максималан број лекара за једну службу је 20.", "error")
        return redirect(url_for("doctor_schedule"))
    if len({n.casefold() for n in names}) != len(names):
        flash("Исто презиме је унето више пута.", "error")
        return redirect(url_for("doctor_schedule"))

    with con() as connection:
        connection.execute("BEGIN IMMEDIATE")
        doctors = connection.execute("SELECT id, ime FROM raspored_lekari WHERE sluzba='deca' AND aktivan=1").fetchall()
        by_name = {d['ime'].casefold(): d['id'] for d in doctors}
        retained = set()
        for idx, name in enumerate(names, 1):
            doctor_id = by_name.get(name.casefold())
            if doctor_id is None:
                cursor = connection.execute("INSERT INTO raspored_lekari(sluzba, ime, redosled, aktivan) VALUES('deca', ?, ?, 1)", (name, idx))
                doctor_id = cursor.lastrowid
            else:
                connection.execute("UPDATE raspored_lekari SET redosled=? WHERE id=?", (idx, doctor_id))
            retained.add(doctor_id)
        for doctor in doctors:
            if doctor['id'] not in retained:
                connection.execute("UPDATE raspored_lekari SET aktivan=0 WHERE id=?", (doctor['id'],))
    flash("Списак лекара је сачуван.", "success")
    return redirect(url_for("doctor_schedule"))


