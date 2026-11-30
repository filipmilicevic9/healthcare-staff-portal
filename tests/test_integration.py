import os
import tempfile
import unittest
import importlib.util
from pathlib import Path

@unittest.skipUnless(importlib.util.find_spec('flask'), 'Flask not installed')
class PortalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        root = Path(cls.temp.name)
        for key, value in {'PORTAL_DB':root/'test.db','PORTAL_DOCS_DIR':root/'docs','PORTAL_LOGO_DIR':root/'logos','PORTAL_SECRET_KEY':'test-only-secret','PORTAL_HTTPS':'0','PORTAL_SETUP_TOKEN':'test-setup-token'}.items():
            old = os.environ.get(key)
            cls.addClassCleanup(lambda k=key,v=old: os.environ.pop(k,None) if v is None else os.environ.__setitem__(k,v))
            os.environ[key] = str(value)
        from app import app
        cls.app = app
        app.config['TESTING'] = True
    def post(self, client, url, **data):
        with client.session_transaction() as session:
            token = session.get('_csrf_token','test-token')
            session['_csrf_token'] = token
        if url.endswith("/save") and "revision" not in data:
            from portal.core import con
            from portal.concurrency import revision
            with con() as db: data["revision"]=revision(db,url.split("/")[2])
        return client.post(url, data={'_csrf_token':token, **data})
    def test_workflow(self):
        c = self.app.test_client()
        self.assertEqual(c.get('/').status_code,302)
        self.assertEqual(c.post('/setup').status_code,400)
        self.assertEqual(self.post(c,'/setup',setup_token='wrong').status_code,403)
        self.assertEqual(self.post(c,'/setup',setup_token='test-setup-token',username='admin',password='test-password-123',confirmation='test-password-123').status_code,302)
        for path in ('/','/imenik','/kalendar','/dokumenti','/raspored','/admin','/admin/audit','/obavestenja'):
            self.assertEqual(c.get(path).status_code,200,path)
        from portal.core import con, init
        init()  # migration is repeatable
        week='2026-11-30'
        staff='/admin/raspored/specijalisticka/staff'
        self.assertEqual(self.post(c,staff,week=week,name='Demo Person',title='Psychologist').status_code,302)
        with con() as db:
            doctor=db.execute("SELECT id,zvanje FROM raspored_lekari WHERE ime='Demo Person'").fetchone()
            self.assertEqual(doctor['zvanje'],'Psychologist')
        self.assertIn(b'Psychologist',c.get('/raspored/specijalisticka?week='+week).data)
        self.assertEqual(self.post(c,staff,week=week,edit=doctor['id'],title='Nutritionist').status_code,302)
        self.assertIn(b'Nutritionist',c.get('/raspored/specijalisticka?week='+week).data)
        self.assertEqual(self.post(c,staff,week=week,edit=doctor['id'],title='x'*121).status_code,400)
        pdf=c.get('/raspored/specijalisticka/pdf?week='+week)
        self.assertEqual(pdf.status_code,200)
        self.assertTrue(pdf.data.startswith(b'%PDF'))
        dental='/raspored/stomatologija'
        self.assertEqual(self.post(c,'/admin'+dental+'/staff',week=week,name='Dental Demo').status_code,302)
        with con() as db:
            did=db.execute("SELECT id FROM raspored_lekari WHERE sluzba='stomatologija'").fetchone()[0]
        self.assertEqual(self.post(c,dental+'/save',week=week,**{f's_{did}_{week}':'Пре подне',f'd_{did}_{week}':'07–13'}).status_code,302)
        self.assertIn(b'Dental Demo',c.get(dental+'?week='+week).data)
        self.assertNotIn(b'Dental Demo',c.get('/raspored/specijalisticka?week='+week).data)
        self.assertTrue(c.get(dental+'/pdf?week='+week).data.startswith(b'%PDF'))
        gyn='/raspored/ginekologija'
        self.assertEqual(self.post(c,'/admin'+gyn+'/staff',week=week,name='Gyn Demo',title='Gynaecologist').status_code,302)
        with con() as db:
            gid=db.execute("SELECT id FROM raspored_lekari WHERE sluzba='ginekologija'").fetchone()[0]
        self.assertEqual(self.post(c,gyn+'/save',week=week,**{f's_{gid}_{week}':'Пре подне',f'd_{gid}_{week}':'07–13'}).status_code,302)
        self.assertIn(b'Gyn Demo',c.get(gyn+'?week='+week).data)
        self.assertNotIn(b'Gyn Demo',c.get(dental+'?week='+week).data)
        self.assertTrue(c.get(gyn+'/pdf?week='+week).data.startswith(b'%PDF'))
        response=self.post(c,'/admin/aktivnosti',title='Integration event',event_date='2026-12-15',event_time='10:00')
        self.assertEqual(response.status_code,302)
        self.assertIn(b'Integration event',c.get('/kalendar?month=2026-12').data)
        self.assertEqual(self.post(c,'/admin/aktivnosti/izmeni/1',title='Updated event',event_date='2026-12-15').status_code,302)
        self.assertIn(b'Updated event',c.get('/kalendar?month=2026-12').data)
        self.assertEqual(self.post(c,'/admin/aktivnosti/obrisi/1').status_code,302)
        self.assertNotIn(b'Updated event',c.get('/kalendar?month=2026-12').data)
        self.assertEqual(self.post(c,'/admin/korisnici',username='demo',password='test-password-123',role='technician').status_code,302)
        self.post(c,'/logout')
        self.post(c,'/login',username='demo',password='test-password-123')
        self.assertEqual(c.get(dental).status_code,200)
        self.assertEqual(self.post(c,dental+'/reset',week=week).status_code,403)
        self.assertEqual(c.get(gyn).status_code,200)
        self.assertEqual(self.post(c,gyn+'/reset',week=week).status_code,403)
        self.assertEqual(c.get('/admin').status_code,403)
        self.assertEqual(c.get('/admin/audit').status_code,403)
        self.assertEqual(c.get('/nonexistent').status_code,404)

        # A responsible technician may edit only assigned schedules.
        admin = self.app.test_client()
        self.post(admin,'/login',username='admin',password='test-password-123')
        self.assertEqual(self.post(admin,'/admin/korisnici',username='responsible',password='test-password-123',role='responsible',services='ginekologija').status_code,302)
        r = self.app.test_client()
        self.post(r,'/login',username='responsible',password='test-password-123')
        self.assertEqual(self.post(r,gyn+'/save',week=week,**{f's_{gid}_{week}':'Пре подне',f'd_{gid}_{week}':'08–12'}).status_code,302)
        self.assertEqual(self.post(r,dental+'/reset',week=week).status_code,403)
        self.assertEqual(self.post(r,dental+'/save',week=week,**{f's_{did}_{week}':'Не ради'}).status_code,403)
        self.assertIn('08–12'.encode(),r.get(gyn+'?week='+week).data)
        with con() as db:
            self.assertEqual(db.execute('SELECT detalj1 FROM raspored_unosi WHERE lekar_id=? AND datum=?',(gid,week)).fetchone()[0],'08–12')
        with self.assertRaises(__import__('sqlite3').ProgrammingError):
            db.execute('SELECT 1')
        with self.assertRaises(ValueError):
            with con() as db:
                db.execute('UPDATE raspored_unosi SET detalj1=? WHERE lekar_id=? AND datum=?',('rollback',gid,week))
                raise ValueError('test rollback')
        with con() as db:
            self.assertEqual(db.execute('SELECT detalj1 FROM raspored_unosi WHERE lekar_id=? AND datum=?',(gid,week)).fetchone()[0],'08–12')
