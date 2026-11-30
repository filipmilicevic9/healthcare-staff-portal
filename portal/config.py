import os, re, secrets
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DB = Path(os.environ.get("PORTAL_DB", ROOT / "portal.db"))
SECRET_FILE = Path(os.environ.get("PORTAL_SECRET_FILE", ROOT / ".secret_key"))
DOCS_DIR = Path(os.environ.get("PORTAL_DOCS_DIR", ROOT / "uploads" / "documents"))
LOGO_DIR = Path(os.environ.get("PORTAL_LOGO_DIR", ROOT / "static" / "uploads"))
MAX_DOCUMENT_BYTES = 25 * 1024 * 1024
MAX_LOGO_BYTES = 3 * 1024 * 1024
ALLOWED_DOCUMENT_EXTENSIONS = {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt", "ods", "txt", "jpg", "jpeg", "png"}
ALLOWED_LOGO_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
NOTICE_TYPES = {"obavestenje": "Обавештење", "vazno": "Важно", "hitno": "Хитно", "podsetnik": "Подсетник"}


def load_secret_key():
    configured = os.environ.get("PORTAL_SECRET_KEY")
    if configured:
        return configured
    if SECRET_FILE.exists():
        return SECRET_FILE.read_text(encoding="utf-8").strip()
    key = secrets.token_hex(32)
    SECRET_FILE.write_text(key, encoding="utf-8")
    try:
        SECRET_FILE.chmod(0o600)
    except OSError:
        pass
    return key

DEPARTMENTS = [
    "Служба заједничких послова",
    "Служба кућног лечења",
    "Служба за заштиту деце",
    "Специјалистичко-консултативна служба — интерно одељење",
    "Специјалистичко-консултативна служба — ушно одељење",
    "Специјалистичко-консултативна служба — очно одељење",
    "Служба опште медицине",
    "Стоматолошка служба",
    "Физикална медицина и рехабилитација",
    "Ментално здравље",
    "Служба медицинске дијагностике",
    "Служба медицине рада",
    "Служба социјалне медицине, статистике и информатике",
    "Служба поливалентне патронаже",
    "Служба за заштиту жена",
]
PASSWORD_MIN_LENGTH = 10
USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9._-]{3,40}$")


