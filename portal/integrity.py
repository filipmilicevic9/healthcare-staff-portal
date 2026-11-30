"""Database guards for new writes; legacy records are not silently deleted."""
def install_guards(db):
    for event in ('INSERT', 'UPDATE'):
        db.execute(f'''CREATE TRIGGER IF NOT EXISTS guard_schedule_{event.lower()}
        BEFORE {event} ON raspored_unosi
        WHEN NOT EXISTS (SELECT 1 FROM raspored_lekari WHERE id=NEW.lekar_id AND sluzba=NEW.sluzba)
          OR NEW.datum IS NULL OR length(NEW.datum)!=10
          OR date(NEW.datum,'+0 days') IS NULL OR date(NEW.datum,'+0 days')!=NEW.datum
        BEGIN SELECT RAISE(ABORT,'Invalid schedule reference or date'); END''')
    for event in ('UPDATE','DELETE'):
        condition = " AND (NEW.role!='admin' OR NEW.active!=1)" if event=='UPDATE' else ''
        db.execute(f'''CREATE TRIGGER IF NOT EXISTS guard_last_admin_{event.lower()}
        BEFORE {event} ON korisnici WHEN OLD.role='admin' AND OLD.active=1 {condition}
        AND NOT EXISTS (SELECT 1 FROM korisnici WHERE role='admin' AND active=1 AND id!=OLD.id)
        BEGIN SELECT RAISE(ABORT,'Last active administrator'); END''')
