"""Settings routes."""
from .core import ALLOWED_LOGO_EXTENSIONS, LOGO_DIR, MAX_LOGO_BYTES, Path, admin_required, app, flash, get_setting, redirect, render_template, request, secrets, set_setting, url_for, valid_sheets_url

@app.route("/admin/podesavanja", methods=["GET", "POST"])
@admin_required
def settings():
    if request.method == "POST":
        sheet_url = request.form.get("schedule_sheet_url", "").strip()
        if sheet_url and not valid_sheets_url(sheet_url):
            flash("Унеси важећи Google Sheets линк који почиње са https://docs.google.com/spreadsheets/.", "error")
        else:
            set_setting("schedule_sheet_url", sheet_url)
            flash("Линк распореда је сачуван." if sheet_url else "Линк распореда је уклоњен.", "success")

        logo = request.files.get("logo")
        original = (logo.filename or "").replace("\\", "/").rsplit("/", 1)[-1] if logo else ""
        extension = Path(original).suffix.lower().lstrip(".")
        if original and extension not in ALLOWED_LOGO_EXTENSIONS:
            flash("Лого мора бити PNG, JPG или WebP слика.", "error")
        elif original:
            content = logo.read(MAX_LOGO_BYTES + 1)
            if len(content) > MAX_LOGO_BYTES:
                flash("Лого може бити величине до 3 MB.", "error")
            else:
                old_logo = get_setting("portal_logo")
                filename = f"logo_{secrets.token_hex(12)}.{extension}"
                (LOGO_DIR / filename).write_bytes(content)
                set_setting("portal_logo", filename)
                if old_logo and Path(old_logo).name == old_logo:
                    (LOGO_DIR / old_logo).unlink(missing_ok=True)
                flash("Лого је постављен.", "success")
        elif request.form.get("remove_logo") == "1":
            old_logo = get_setting("portal_logo")
            if old_logo and Path(old_logo).name == old_logo:
                (LOGO_DIR / old_logo).unlink(missing_ok=True)
            set_setting("portal_logo", "")
            flash("Лого је уклоњен.", "success")
        return redirect(url_for("settings"))

    return render_template(
        "podesavanja.html", sheet_url=get_setting("schedule_sheet_url")
    )


