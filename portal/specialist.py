from .concurrency import revision, check
"""Independent specialist schedule, sharing the existing audited tables."""
from .core import schedule_required, app, con, date, timedelta, request, session, render_template, redirect, url_for, login_required, admin_required, abort
from flask import jsonify
from .schedules import _radni_dani
SERVICE='specijalisticka'
SHIFTS=('', 'Пре подне','После подне','Пре и после подне','Не ради','Празник')
DUTIES=('', 'Саветовалиште за дијабетес','Медицина рада','Педијатрија')
DAYS=('Понедељак','Уторак','Среда','Четвртак','Петак')

def week(value):
    try:
        d=date.fromisoformat(value)
        m=d-timedelta(days=d.weekday()); f=m+timedelta(days=4)
        return m.isoformat(),f.isoformat()
    except (ValueError,TypeError,OverflowError): abort(400)

@app.get('/raspored/specijalisticka')
@login_required
def specialist():
    start,end=week(request.args.get('week') or session.get('specialist_week') or date.today().isoformat())
    session['specialist_week']=start
    with con() as db:
        db.execute("BEGIN")
        rev=revision(db,SERVICE)
        doctors=db.execute('SELECT * FROM raspored_lekari WHERE sluzba=? AND aktivan=1 ORDER BY redosled,id',(SERVICE,)).fetchall()
        entries=db.execute('SELECT * FROM raspored_unosi WHERE sluzba=? AND datum BETWEEN ? AND ?',(SERVICE,start,end)).fetchall()
    return render_template('specialist.html',start=start,end=end,revision=rev,doctors=doctors,days=[(d.isoformat(),DAYS[d.weekday()]) for d in _radni_dani(start,end)],entries={(r['lekar_id'],r['datum']):r for r in entries},shifts=SHIFTS,duties=DUTIES)

@app.post('/raspored/specijalisticka/save')
@schedule_required(SERVICE)
def specialist_save():
    start,end=week(request.form.get('week'))
    with con() as db:
        check(db,SERVICE,request.form.get("revision"))
        doctors=db.execute('SELECT id FROM raspored_lekari WHERE sluzba=? AND aktivan=1',(SERVICE,)).fetchall()
        for doctor in doctors:
            for day in _radni_dani(start,end):
                key=f"{doctor['id']}_{day.isoformat()}"
                if 's_'+key not in request.form: continue
                shift=request.form['s_'+key]; duty=request.form.get('d_'+key,'')
                if shift not in SHIFTS or duty not in DUTIES: abort(400)
                if shift in ('Не ради','Празник'): duty=''
                old=db.execute('SELECT smena,detalj1 FROM raspored_unosi WHERE sluzba=? AND lekar_id=? AND datum=?',(SERVICE,doctor['id'],day.isoformat())).fetchone()
                if old and (old['smena'],old['detalj1'])==(shift,duty): continue
                if not shift and not duty:
                    if old: db.execute('DELETE FROM raspored_unosi WHERE sluzba=? AND lekar_id=? AND datum=?',(SERVICE,doctor['id'],day.isoformat()))
                    continue
                db.execute('''INSERT INTO raspored_unosi(sluzba,lekar_id,datum,smena,detalj1,updated_by) VALUES(?,?,?,?,?,?) ON CONFLICT(sluzba,lekar_id,datum) DO UPDATE SET smena=excluded.smena,detalj1=excluded.detalj1,updated_by=excluded.updated_by,updated_at=CURRENT_TIMESTAMP''',(SERVICE,doctor['id'],day.isoformat(),shift,duty,session.get('username')))
        rev=revision(db,SERVICE)
    if request.headers.get('X-Schedule-Autosave') == '1':
        return jsonify(ok=True,revision=rev)
    return redirect(url_for('specialist',week=start))

@app.post('/admin/raspored/specijalisticka/staff')
@schedule_required(SERVICE)
def specialist_staff():
    start,_=week(request.form.get('week'))
    with con() as db:
        if request.form.get('remove'):
            db.execute('UPDATE raspored_lekari SET aktivan=0 WHERE sluzba=? AND id=?',(SERVICE,request.form['remove']))
        elif request.form.get('edit'):
            title=request.form.get('title','').strip()
            if len(title)>120: abort(400)
            cur=db.execute('UPDATE raspored_lekari SET zvanje=? WHERE sluzba=? AND id=? AND aktivan=1',(title,SERVICE,request.form['edit']))
            if not cur.rowcount: abort(404)
        else:
            name=request.form.get('name','').strip()
            title=request.form.get('title','').strip()
            if not name or len(name)>150 or len(title)>120: abort(400)
            if db.execute('SELECT 1 FROM raspored_lekari WHERE sluzba=? AND aktivan=1 AND ime=?',(SERVICE,name)).fetchone(): abort(400)
            db.execute('INSERT INTO raspored_lekari(sluzba,ime,zvanje,redosled) VALUES(?,?,?,(SELECT COALESCE(MAX(redosled),0)+1 FROM raspored_lekari WHERE sluzba=?))',(SERVICE,name,title,SERVICE))
    return redirect(url_for('specialist',week=start))

@app.post('/raspored/specijalisticka/reset')
@schedule_required(SERVICE)
def specialist_reset():
    start,end=week(request.form.get('week'))
    with con() as db:
        check(db,SERVICE,request.form.get("revision"))
        db.execute('DELETE FROM raspored_unosi WHERE sluzba=? AND datum BETWEEN ? AND ?',(SERVICE,start,end))
    return redirect(url_for('specialist',week=start))

@app.get('/raspored/specijalisticka/pdf')
@login_required
def specialist_pdf():
    from flask import send_file
    from .specialist_pdf import build_pdf
    start,end=week(request.args.get('week') or session.get('specialist_week') or date.today().isoformat())
    with con() as db:
        doctors=db.execute('SELECT * FROM raspored_lekari WHERE sluzba=? AND aktivan=1 ORDER BY redosled,id',(SERVICE,)).fetchall()
        entries=db.execute('SELECT * FROM raspored_unosi WHERE sluzba=? AND datum BETWEEN ? AND ?',(SERVICE,start,end)).fetchall()
    days=[(d.isoformat(),DAYS[d.weekday()]) for d in _radni_dani(start,end)]
    buf=build_pdf(start,end,doctors,days,{(r['lekar_id'],r['datum']):r for r in entries},'ЗДРАВСТВЕНА УСТАНОВА')
    response=send_file(buf,mimetype='application/pdf',download_name=f'Specijalisticka_{start}_{end}.pdf')
    response.headers['Cache-Control']='no-store'
    return response
