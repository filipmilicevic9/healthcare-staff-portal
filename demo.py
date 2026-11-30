"""Launch isolated demo; never writes to the normal portal database."""
import os
from pathlib import Path
from datetime import date, timedelta
root = Path(__file__).resolve().parent / 'demo_data'
root.mkdir(exist_ok=True)
for key, value in {'PORTAL_DB':root/'demo.db','PORTAL_SECRET_FILE':root/'.secret_key','PORTAL_DOCS_DIR':root/'documents','PORTAL_LOGO_DIR':root/'logos','PORTAL_HTTPS':'0'}.items():
    os.environ[key] = str(value)
os.environ.pop('PORTAL_SECRET_KEY', None)
os.environ["PORTAL_DEMO"] = "1"
from app import app
from portal.core import con, generate_password_hash
with con() as db:
    if not db.execute('SELECT COUNT(*) FROM korisnici').fetchone()[0]:
        db.execute("INSERT INTO korisnici(username,password_hash,role) VALUES(?,?,'admin')", ('demo', generate_password_hash('Demo2026!')))
    if not db.execute('SELECT COUNT(*) FROM kontakti').fetchone()[0]:
        db.execute('INSERT INTO kontakti(ime,sluzba,lokal,lokacija) VALUES(?,?,?,?)', ('Демо рецепција','Служба опште медицине','101','Демо објекат'))
    if not db.execute('SELECT COUNT(*) FROM obavestenja').fetchone()[0]:
        db.execute('INSERT INTO obavestenja(title,body,kind) VALUES(?,?,?)', ('Демо обавештење','Измишљени подаци за презентацију.','obavestenje'))
    if not db.execute('SELECT COUNT(*) FROM aktivnosti').fetchone()[0]:
        db.execute('INSERT INTO aktivnosti(title,event_date,event_time,location) VALUES(?,?,?,?)', ('Демо састанак',date.today().isoformat(),'10:00','Демо сала'))
    if not db.execute("SELECT 1 FROM raspored_lekari WHERE sluzba='specijalisticka'").fetchone():
        monday=date.today()-timedelta(days=date.today().weekday())
        for i, (name,title) in enumerate(zip(('др Демо 1','др Демо 2','др Демо 3','Демо 4','Демо 5'),('Интерниста','Офталмолог','ОРЛ','Психолог','Нутрициониста')),1):
            cur=db.execute("INSERT INTO raspored_lekari(sluzba,ime,zvanje,redosled) VALUES('specijalisticka',?,?,?)",(name,title,i))
            for day in range(5):
                shift='Пре подне' if (i+day)%2 else 'После подне'
                duty='Саветовалиште за дијабетес' if i==1 and day==1 else ''
                db.execute("INSERT INTO raspored_unosi(sluzba,lekar_id,datum,smena,detalj1) VALUES('specijalisticka',?,?,?,?)",(cur.lastrowid,(monday+timedelta(days=day)).isoformat(),shift,duty))
print("Демо налог: demo / Demo2026!", flush=True)
app.run(host='127.0.0.1', port=5001, debug=False)
