import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from portal.history import migrate, backup_database

class HistoryTests(unittest.TestCase):
    def test_history_and_rollback(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.create_function('audit_actor',0,lambda:'tester')
        db.execute('CREATE TABLE raspored_unosi(id INTEGER PRIMARY KEY, sluzba TEXT, lekar_id INTEGER, datum TEXT, smena TEXT, detalj1 TEXT, detalj2 TEXT, updated_by TEXT, updated_at TEXT)')
        with db:
            db.execute('BEGIN')
            migrate(db)
        migrate(db)
        with db:
            db.execute("INSERT INTO raspored_unosi VALUES(1,'deca',2,'2026-11-30','AM','','','tester','now')")
        with self.assertRaises(ValueError):
            with db:
                db.execute("UPDATE raspored_unosi SET smena='PM'")
                raise ValueError()
        with db:
            db.execute('DELETE FROM raspored_unosi')
        rows = db.execute('SELECT action,before_json,after_json FROM schedule_history ORDER BY history_id').fetchall()
        self.assertEqual([r[0] for r in rows],['INSERT','DELETE'])
        self.assertEqual(json.loads(rows[1][1])['smena'],'AM')
        self.assertIsNone(rows[1][2])
    def test_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder)/'source.db', Path(folder)/'backup.db'
            db = sqlite3.connect(source)
            db.execute('CREATE TABLE sample(value TEXT)')
            db.execute("INSERT INTO sample VALUES('preserved')")
            db.commit(); db.close()
            backup_database(source,target)
            db = sqlite3.connect(target)
            try: self.assertEqual(db.execute('SELECT value FROM sample').fetchone()[0],'preserved')
            finally: db.close()
            with self.assertRaises(FileExistsError): backup_database(source,target)
