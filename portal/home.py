"""Home routes."""
from .core import NOTICE_TYPES, app, con, date, login_required, render_template

@app.route("/")
@login_required
def home():
    with con() as connection:
        latest_notices = connection.execute(
            """SELECT * FROM obavestenja
               ORDER BY CASE kind WHEN 'hitno' THEN 0 WHEN 'vazno' THEN 1 ELSE 2 END,
                        created_at DESC LIMIT 3"""
        ).fetchall()
        upcoming_events = connection.execute(
            """SELECT * FROM aktivnosti WHERE event_date >= ?
               ORDER BY event_date, COALESCE(event_time, '') LIMIT 3""",
            (date.today().isoformat(),),
        ).fetchall()
    return render_template(
        "index.html", latest_notices=latest_notices, upcoming_events=upcoming_events,
        notice_types=NOTICE_TYPES,
    )


