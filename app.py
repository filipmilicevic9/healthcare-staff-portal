"""Compatibility entry point; route registration is split by feature."""
from portal.core import app, init
from portal import auth, home, schedules, announcements, calendar_views, documents, settings, directory, audit_views, specialist, dental, gynecology

init()

if __name__ == "__main__":
    import os, secrets
    from portal.core import user_count
    if not user_count() and not os.environ.get("PORTAL_SETUP_TOKEN"):
        os.environ["PORTAL_SETUP_TOKEN"] = secrets.token_urlsafe(24)
        print("Initial setup token:", os.environ["PORTAL_SETUP_TOKEN"], flush=True)
    app.run(host="127.0.0.1", port=5000, debug=False)
