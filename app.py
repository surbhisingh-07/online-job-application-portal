import os
from flask import Flask, render_template

from config import Config
from db import DatabaseConnectionError, close_db, init_db
from routes import admin_bp, auth_bp, employer_bp, public_bp, seeker_bp
from utils import format_date, get_csrf_token


def create_app(config_class=Config):
    """Create and configure the JobConnect Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(seeker_bp)
    app.register_blueprint(employer_bp)
    app.register_blueprint(admin_bp)

    app.teardown_appcontext(close_db)

    @app.context_processor
    def inject_template_helpers():
        return {
            "csrf_token": get_csrf_token,
            "format_date": format_date,
        }

    @app.errorhandler(DatabaseConnectionError)
    def handle_db_error(err):
        app.logger.error("Database connection error: %s", err)
        return (
            render_template(
                "error.html",
                code=503,
                title="Database Unavailable",
                message="Unable to connect to the MySQL database right now. Please verify database configuration and try again.",
            ),
            503,
        )

    @app.errorhandler(404)
    def handle_not_found(err):
        return (
            render_template(
                "error.html",
                code=404,
                title="Page Not Found",
                message="The page or resource you requested could not be found.",
            ),
            404,
        )

    @app.errorhandler(403)
    def handle_forbidden(err):
        return (
            render_template(
                "error.html",
                code=403,
                title="Access Denied",
                message="You do not have permission to view this resource.",
            ),
            403,
        )

    @app.errorhandler(413)
    def handle_file_too_large(err):
        return (
            render_template(
                "error.html",
                code=413,
                title="File Too Large",
                message="The uploaded resume exceeds the 5 MB limit.",
            ),
            413,
        )

    with app.app_context():
        init_db(app)

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_ENV") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug)
