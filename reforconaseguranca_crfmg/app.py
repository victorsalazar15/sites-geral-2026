import os

from flask import Flask, Response, render_template
from flask_talisman import Talisman
from werkzeug.middleware.proxy_fix import ProxyFix

from admin import bp as admin_bp
from agendamento import bp as agendamento_bp
from config import build_config
from consulta import bp as consulta_bp
from db.connection import init_app as init_db_app
from extensions import csrf, limiter
from inscricao import bp as inscricao_bp
from restrito import bp as restrito_bp

CSP = {
    "default-src": "'self'",
    "script-src": "'self'",
    "style-src": "'self' 'unsafe-inline'",
    "img-src": "'self' data:",
    "font-src": "'self' https://portal.crfmg.org.br https://cdn.jsdelivr.net",
    "connect-src": "'self'",
    "object-src": "'none'",
    "base-uri": "'self'",
    "form-action": "'self'",

    # Permite que esta aplicação seja exibida em iframe somente pelo portal.
    "frame-ancestors": [
        "'self'",
        "https://portal.crfmg.org.br",
    ],
}


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(build_config())

    app.wsgi_app = ProxyFix(
        app.wsgi_app,
        x_for=1,
        x_proto=1,
        x_host=1,
        x_port=1,
    )

    # Necessário porque o iframe está em outro domínio.
    # Sem SameSite=None, a sessão pode não funcionar dentro do iframe.
    if os.environ.get("FLASK_ENV") == "production":
        app.config.update(
            SESSION_COOKIE_SECURE=True,
            SESSION_COOKIE_SAMESITE="None",
        )

    init_db_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    force_https = os.environ.get("FLASK_ENV") == "production"

    Talisman(
        app,
        content_security_policy=CSP,
        force_https=force_https,
        strict_transport_security=force_https,
        session_cookie_secure=force_https,
        session_cookie_samesite="None" if force_https else "Lax",
        x_content_type_options=True,

        # Remove o X-Frame-Options: SAMEORIGIN.
        # O controle passa a ser feito pelo CSP frame-ancestors.
        frame_options=None,
    )

    app.register_blueprint(inscricao_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(agendamento_bp)
    app.register_blueprint(restrito_bp)
    app.register_blueprint(consulta_bp)

    limiter.limit("20 per minute")(inscricao_bp)
    limiter.limit("20 per minute")(agendamento_bp)
    limiter.limit("20 per minute")(restrito_bp)
    limiter.limit("20 per minute")(consulta_bp)

    if app.config.get("NOINDEX", True):

        @app.after_request
        def _no_index(response):
            response.headers["X-Robots-Tag"] = (
                "noindex, nofollow, noarchive"
            )
            return response

    @app.get("/robots.txt")
    def robots():
        corpo = (
            "User-agent: *\nDisallow: /\n"
            if app.config.get("NOINDEX", True)
            else "User-agent: *\nDisallow:\n"
        )
        return Response(corpo, mimetype="text/plain")

    @app.get("/")
    def index():
        from flask import redirect, url_for

        return redirect(url_for("inscricao.passo00"))

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("errors/500.html"), 500

    return app


if __name__ == "__main__":
    app = create_app()
    port = int(os.environ.get("PORT", 5000))
    app.run(
        debug=app.config.get("DEBUG", False),
        port=port,
    )