import sqlite3
import unittest
from portal.security import reserve_attempt, LIMIT, WINDOW

class ThrottleTests(unittest.TestCase):
    def test_limit_and_expiry(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        for _ in range(LIMIT):
            with db: self.assertTrue(reserve_attempt(db,'peer',1000))
        with db: self.assertFalse(reserve_attempt(db,'peer',1001))
        with db: self.assertTrue(reserve_attempt(db,'other',1001))
        with db: self.assertTrue(reserve_attempt(db,'peer',1000+WINDOW))
