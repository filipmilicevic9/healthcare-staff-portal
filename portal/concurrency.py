"""Service-wide monotonic revision; callers hold a write transaction."""
class Conflict(Exception):
    pass

def install(db):
    db.execute('CREATE TABLE IF NOT EXISTS schedule_revision (service TEXT PRIMARY KEY, revision INTEGER NOT NULL)')
    for table in ('raspored_unosi','raspored_lekari'):
        for event in ('INSERT','UPDATE','DELETE'):
            refs = ('OLD','NEW') if event == 'UPDATE' else ('OLD',) if event == 'DELETE' else ('NEW',)
            body = ''.join(f'INSERT INTO schedule_revision VALUES({ref}.sluzba,1) ON CONFLICT(service) DO UPDATE SET revision=revision+1;' for ref in refs)
            db.execute(f'CREATE TRIGGER IF NOT EXISTS revision_{table}_{event.lower()} AFTER {event} ON {table} BEGIN {body} END')

def revision(db, service):
    row=db.execute('SELECT revision FROM schedule_revision WHERE service=?',(service,)).fetchone()
    return row[0] if row else 0

def check(db, service, expected):
    db.execute('BEGIN IMMEDIATE')
    if str(expected) != str(revision(db,service)):
        raise Conflict('Schedule changed. Reload before editing again.')
