from flask import Flask

from routes.analytics import analytics_bp
from routes.analyzer import analyzer_bp
from routes.auth import auth_bp
from routes.chat import chat_bp
from routes.dashboard import dashboard_bp
from routes.main import main_bp
from routes.profile import profile_bp
from routes.recommendations import recommendations_bp
from routes.resume_builder import resume_builder_bp


def register_blueprints(app: Flask) -> None:
    """Register all modular application blueprints."""
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(analyzer_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(recommendations_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(resume_builder_bp)
