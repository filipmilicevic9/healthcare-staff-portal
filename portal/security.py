"""Persistent, transaction-safe login throttling (per direct peer)."""
import time
WINDOW = 300
LIMIT = 8

def reserve_attempt(db, peer, now=None):
    now = int(time.time() if now is None else now)
    db.execute('BEGIN IMMEDIATE')
    db.execute('CREATE TABLE IF NOT EXISTS login_attempts(peer TEXT NOT NULL, attempted_at INTEGER NOT NULL)')
    db.execute('CREATE INDEX IF NOT EXISTS login_attempts_time ON login_attempts(attempted_at)')
    db.execute('DELETE FROM login_attempts WHERE attempted_at <= ?', (now-WINDOW,))
    count = db.execute('SELECT COUNT(*) FROM login_attempts WHERE peer=?', (peer,)).fetchone()[0]
    if count >= LIMIT:
        return False
    db.execute('INSERT INTO login_attempts VALUES (?,?)', (peer, now))
    return True
