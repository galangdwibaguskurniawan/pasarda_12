import secrets
from flask import Flask, abort, render_template, request, session

import db
from config import Config
import utils
from routes.public import bp as public_bp
from routes.auth import bp as auth_bp
from routes.admin import bp as admin_bp


def create_app():
    app = Flask(__name__, template_folder="../frontend/templates", static_folder="../frontend/static")
    app.config.from_object(Config)
    db.init_app(app)

    app.jinja_env.filters["rupiah"] = utils.rupiah
    app.jinja_env.filters["per"] = utils.label_periode          # Minggu 1 Oktober 2026
    app.jinja_env.filters["per_pendek"] = utils.label_pendek    # Minggu 1 Okt 2026
    app.jinja_env.globals.update(
        BULAN=utils.BULAN, BULAN_PENDEK=utils.BULAN_PENDEK, MINGGU_MAX=utils.MINGGU_MAX,
        tahun_opsi=utils.tahun_opsi, periode_sekarang=utils.periode_sekarang)

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")

    @app.before_request
    def csrf_protect():
        if request.method == "POST":
            token = session.get("_csrf")
            if not token or token != request.form.get("_csrf"):
                abort(400)

    @app.context_processor
    def inject_globals():
        if "_csrf" not in session:
            session["_csrf"] = secrets.token_hex(16)
        return {"csrf_token": session["_csrf"], "admin_nama": session.get("nama")}

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(500)
    def error_page(e):
        return render_template("error.html", e=e), getattr(e, "code", 500)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
