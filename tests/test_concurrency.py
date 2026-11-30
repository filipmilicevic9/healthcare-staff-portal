import sqlite3, tempfile, unittest
from pathlib import Path
from portal.concurrency import install, revision, check, Conflict
class RevisionTests(unittest.TestCase):
    def test_two_connections(self):
        with tempfile.TemporaryDirectory() as folder:
            a=sqlite3.connect(Path(folder)/'test.db'); b=sqlite3.connect(Path(folder)/'test.db')
            try:
                with a:
                    for table in ('raspored_unosi','raspored_lekari'): a.execute(f'CREATE TABLE {table}(sluzba TEXT, value TEXT)')
                    install(a)
                old=revision(b,'deca')
                with a:
                    check(a,'deca',old); a.execute("INSERT INTO raspored_unosi VALUES('deca','first')")
                with self.assertRaises(Conflict):
                    with b: check(b,'deca',old)
                self.assertEqual(b.execute('SELECT value FROM raspored_unosi').fetchone()[0],'first')
                current=revision(b,'deca')
                with b:
                    check(b,'deca',current); b.execute('DELETE FROM raspored_unosi')
                self.assertGreater(revision(a,'deca'),current)
                self.assertEqual(revision(a,'other'),0)
            finally: a.close(); b.close()
