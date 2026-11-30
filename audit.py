"""Transactional change metadata; never stores row contents or passwords."""
TABLE_KEYS = {'kontakti':'id','korisnici':'id','obavestenja':'id','aktivnosti':'id','dokumenti':'id','podesavanja':'key','raspored_lekari':'id','raspored_period':'sluzba','raspored_unosi':'id'}

def install(connection):
    connection.execute('''CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        actor_id INTEGER, actor TEXT NOT NULL, action TEXT NOT NULL,
        entity TEXT NOT NULL, entity_id TEXT NOT NULL)''')
    for table, key in TABLE_KEYS.items():
        for action, row in [('INSERT','NEW'),('UPDATE','NEW'),('DELETE','OLD')]:
            connection.execute(f'''CREATE TRIGGER IF NOT EXISTS audit_{table}_{action.lower()}
                AFTER {action} ON {table} BEGIN
                INSERT INTO audit_log(actor_id,actor,action,entity,entity_id)
                VALUES(audit_actor_id(),audit_actor(),'{action}','{table}',CAST({row}.{key} AS TEXT)); END''')

def record(connection, actor_id, actor, action, entity, entity_id=''):
    connection.execute('INSERT INTO audit_log(actor_id,actor,action,entity,entity_id) VALUES(?,?,?,?,?)',
                       (actor_id,actor,action,entity,str(entity_id)))
