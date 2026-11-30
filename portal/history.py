"""Versioned schedule history, written atomically with each change."""
import sqlite3
from pathlib import Path

SCHEMA_VERSION = 1
FIELDS = ('id','sluzba','lekar_id','datum','smena','detalj1','detalj2','updated_by','updated_at')

def migrate(db):
    version = db.execute('PRAGMA user_version').fetchone()[0]
    if version > SCHEMA_VERSION:
        raise RuntimeError('Database schema is newer than this application')
    if version == SCHEMA_VERSION:
        return
    db.execute('''CREATE TABLE IF NOT EXISTS schedule_history (
        history_id INTEGER PRIMARY KEY, changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        actor TEXT NOT NULL, action TEXT NOT NULL, before_json TEXT, after_json TEXT)''')
    def snapshot(prefix):
        return 'json_object(' + ','.join(f"'{f}',{prefix}.{f}" for f in FIELDS) + ')'
    for action in ('INSERT','UPDATE','DELETE'):
        before = 'NULL' if action == 'INSERT' else snapshot('OLD')
        after = 'NULL' if action == 'DELETE' else snapshot('NEW')
        db.execute(f'''CREATE TRIGGER IF NOT EXISTS history_schedule_{action.lower()}
        AFTER {action} ON raspored_unosi BEGIN
        INSERT INTO schedule_history(actor,action,before_json,after_json)
        VALUES(audit_actor(),'{action}',{before},{after}); END''')
    db.execute(f'PRAGMA user_version={SCHEMA_VERSION}')

def backup_database(source, destination):
    """Create a new consistent SQLite snapshot, never overwrite a backup."""
    source, destination = Path(source), Path(destination)
    if not source.is_file():
        raise FileNotFoundError(source)
    with destination.open('xb'):
        pass
    try:
        src = sqlite3.connect(source.resolve().as_uri()+'?mode=ro', uri=True)
        try:
            dst = sqlite3.connect(destination)
            try:
                src.backup(dst)
                if dst.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                    raise RuntimeError('Backup integrity check failed')
            finally:
                dst.close()
        finally:
            src.close()
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
