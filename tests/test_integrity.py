import sqlite3
import unittest
from portal.integrity import install_guards

class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript('''CREATE TABLE korisnici(id INTEGER PRIMARY KEY, role TEXT, active INTEGER);
        CREATE TABLE raspored_lekari(id INTEGER PRIMARY KEY, sluzba TEXT);
        CREATE TABLE raspored_unosi(lekar_id INTEGER, sluzba TEXT, datum TEXT);
        INSERT INTO korisnici VALUES(1,'admin',1),(2,'admin',0);
        INSERT INTO raspored_lekari VALUES(1,'deca');''')
        install_guards(self.db)
    def test_last_admin(self):
        for sql in ('DELETE FROM korisnici WHERE id=1', 'UPDATE korisnici SET active=0 WHERE id=1', "UPDATE korisnici SET role='korisnik' WHERE id=1"):
            with self.assertRaises(sqlite3.IntegrityError): self.db.execute(sql)
        self.db.execute('UPDATE korisnici SET active=1 WHERE id=2')
        self.db.execute('DELETE FROM korisnici WHERE id=1')
    def test_schedule(self):
        for row in [(9,'deca','2026-11-30'),(1,'other','2026-11-30'),(1,'deca','2026-02-30')]:
            with self.assertRaises(sqlite3.IntegrityError): self.db.execute('INSERT INTO raspored_unosi VALUES(?,?,?)',row)
        self.db.execute("INSERT INTO raspored_unosi VALUES(1,'deca','2026-11-30')")
        with self.assertRaises(sqlite3.IntegrityError): self.db.execute("UPDATE raspored_unosi SET datum='bad'")
