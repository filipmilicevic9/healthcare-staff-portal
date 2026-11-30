import sqlite3
import unittest
import audit

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.create_function('audit_actor_id',0,lambda: 7)
        self.db.create_function('audit_actor',0,lambda: 'demo')
        for table,key in audit.TABLE_KEYS.items():
            self.db.execute(f'CREATE TABLE {table} ({key} TEXT PRIMARY KEY, value TEXT)')
        audit.install(self.db)
        self.db.commit()
    def test_changes(self):
        for table,key in audit.TABLE_KEYS.items():
            self.db.execute(f'INSERT INTO {table} VALUES (?,?)',('1','secret'))
            self.db.execute(f'UPDATE {table} SET value=?',('new secret',))
            self.db.execute(f'DELETE FROM {table}')
        rows=self.db.execute('SELECT actor_id,actor,action,entity_id FROM audit_log ORDER BY id').fetchall()
        self.assertEqual(rows,[(7,'demo',a,'1') for _ in audit.TABLE_KEYS for a in ('INSERT','UPDATE','DELETE')])
    def test_rollback(self):
        self.db.execute("INSERT INTO kontakti VALUES ('1','x')")
        self.db.rollback()
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM audit_log').fetchone()[0],0)
    def test_idempotent(self):
        audit.install(self.db)
        self.db.execute("INSERT INTO kontakti VALUES ('1','x')")
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM audit_log').fetchone()[0],1)
    def test_session(self):
        audit.record(self.db,7,'demo','LOGIN','session')
        self.assertEqual(self.db.execute('SELECT action FROM audit_log').fetchone()[0],'LOGIN')
