# Internal Healthcare Portal

A web-based application designed to streamline the internal operations of healthcare institutions, including physician scheduling, staff directories, announcements, calendars, document management, and user roles.

## Running the Demo

Python 3.10 or later is required.

On Windows, double-click `POKRENI_DEMO.bat`.

On other operating systems, run:

```bash
python -m pip install -r requirements.txt
python demo.py
```

Open the application in your browser:

http://127.0.0.1:5001

### Demo Credentials

| Field | Value |
|---|---|
| Username | `demo` |
| Password | `Demo2026!` |
| Role | Administrator |

The administrator account is intended exclusively for local demonstration purposes.

The demo environment uses a separate database populated with fictional data. Do not expose the demo environment to the public internet.

To reset the demo, stop the application and delete only the `demo_data` directory.

## Technologies

- Python
- Flask
- SQLite
- Jinja2
- HTML5
- CSS3
- JavaScript
- ReportLab

## Key Features

- Physician scheduling
- Staff directory
- Internal announcements
- Calendar management
- Document management
- Role-based access control
- Audit logging
- Schedule history
- Database backups
- Concurrent modification detection
- Department-level version control

## Architecture

The application follows a modular architecture designed to improve maintainability and support future development.

- `portal/` — Application modules and routes
- `templates/` — Jinja2 HTML templates
- `tests/` — Automated tests
- `demo.py` — Demo environment entry point
- `demo_data/` — Isolated demonstration data
- `requirements.txt` — Python dependencies

The system supports access control, audit trails, schedule history, backups, and version checks to prevent conflicting concurrent modifications.

Schedule versioning is managed at the department level.

## Running Tests

Run the automated test suite using:

```bash
python -m unittest discover -s tests -v
```

The V27 baseline successfully passed 13 automated tests on Windows.

The updated demo startup configuration requires additional verification.

## Security and Data Privacy

- The demonstration environment uses fictional data.
- Demo data is stored separately from regular application data.
- Access is managed through user roles.
- Audit logs provide traceability of system changes.
- Version checks help prevent conflicting modifications.
- The demo must not be exposed to the public internet.

## Project Status

**Active Development — Prototype**

This project is currently a development prototype intended for internal healthcare administration and workflow organization.

It is not certified medical software and should not be considered production-ready without further testing, security validation, and deployment assessment.
