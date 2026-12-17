import os
from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect
from sqlalchemy import text

from config import config_by_name
from models import db
from routes import register_blueprints
from services import DatasetAnalyticsService, JobRoleService
from utils.decorators import get_current_student
from utils.file_helpers import ensure_directory

csrf = CSRFProtect()


def _sync_sqlite_schema() -> None:
    """Safely add new Stage 3 and Stage 5 columns to an existing SQLite DB without data loss."""
    if db.engine.dialect.name != "sqlite":
        return

    table_column_migrations = {
        "students": {
            "phone": "ALTER TABLE students ADD COLUMN phone VARCHAR(25)",
            "degree": "ALTER TABLE students ADD COLUMN degree VARCHAR(100)",
            "department": "ALTER TABLE students ADD COLUMN department VARCHAR(120)",
            "is_admin": "ALTER TABLE students ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0",
        },
        "resumes": {
            "extracted_info_json": "ALTER TABLE resumes ADD COLUMN extracted_info_json TEXT",
            "quality_score": "ALTER TABLE resumes ADD COLUMN quality_score FLOAT",
            "missing_sections_json": "ALTER TABLE resumes ADD COLUMN missing_sections_json TEXT",
            "analysis_results_json": "ALTER TABLE resumes ADD COLUMN analysis_results_json TEXT",
            "parse_error": "ALTER TABLE resumes ADD COLUMN parse_error TEXT",
        },
        "analysis_results": {
            "quality_score": "ALTER TABLE analysis_results ADD COLUMN quality_score FLOAT",
            "extracted_skills_json": "ALTER TABLE analysis_results ADD COLUMN extracted_skills_json TEXT",
            "missing_sections_json": "ALTER TABLE analysis_results ADD COLUMN missing_sections_json TEXT",
            "analysis_details_json": "ALTER TABLE analysis_results ADD COLUMN analysis_details_json TEXT",
        },
        "job_roles": {
            "preferred_skills_json": "ALTER TABLE job_roles ADD COLUMN preferred_skills_json TEXT",
            "soft_skills_json": "ALTER TABLE job_roles ADD COLUMN soft_skills_json TEXT",
            "is_sample": "ALTER TABLE job_roles ADD COLUMN is_sample BOOLEAN NOT NULL DEFAULT 1",
        },
    }

    changed = False
    for table_name, columns in table_column_migrations.items():
        cols_result = db.session.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
        existing_cols = {row[1] for row in cols_result}
        if not existing_cols:
            continue

        for col_name, alter_sql in columns.items():
            if col_name not in existing_cols:
                db.session.execute(text(alter_sql))
                changed = True

        if table_name == "students" and "department" not in existing_cols and "branch" in existing_cols:
            db.session.execute(text("UPDATE students SET department = branch WHERE department IS NULL"))
            changed = True

    if changed:
        db.session.commit()


def create_app(config_name: str | None = None) -> Flask:
    """Application factory for creating and configuring the Flask app."""
    env_name = config_name or os.environ.get("FLASK_CONFIG", "default")
    app = Flask(__name__)
    app.config.from_object(config_by_name.get(env_name, config_by_name["default"]))

    # Ensure required local directories exist
    ensure_directory(app.config["UPLOAD_FOLDER"])
    ensure_directory(app.config["DATASET_FOLDER"])

    # Initialize extensions
    db.init_app(app)
    csrf.init_app(app)

    # Register modular blueprints
    register_blueprints(app)

    # Inject shared template context
    @app.context_processor
    def inject_global_context():
        return {
            "current_student": get_current_student(),
            "app_name": app.config["APP_NAME"],
            "app_short_name": app.config["APP_SHORT_NAME"],
        }

    # Register HTTP & CSRF error handlers
    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        msg = "Your form session expired or failed security verification. Please try again."
        if (
            request.headers.get("X-Requested-With") == "XMLHttpRequest"
            or "application/json" in (request.headers.get("Accept") or "")
        ):
            return jsonify({"success": False, "message": msg}), 400
        flash(msg, "danger")
        if request.referrer:
            return redirect(request.referrer)
        return render_template("errors/404.html"), 400

    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def file_too_large_error(error):
        if request.path.startswith("/analytics"):
            max_mb = round(app.config.get("MAX_DATASET_SIZE_BYTES", 15 * 1024 * 1024) / (1024 * 1024))
            flash(f"Uploaded dataset exceeds the maximum allowed size of {max_mb} MB.", "danger")
            fallback_url = url_for("analytics.intelligent_analytics")
        else:
            max_mb = round(app.config.get("MAX_RESUME_SIZE_BYTES", 5 * 1024 * 1024) / (1024 * 1024))
            flash(f"Uploaded file exceeds the maximum allowed size of {max_mb} MB.", "danger")
            fallback_url = url_for("analyzer.resume_analyzer")
        if request.referrer:
            return redirect(request.referrer)
        return redirect(fallback_url)

    @app.errorhandler(500)
    def internal_server_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    # Create database tables, sync columns, and seed configurable sample roles
    with app.app_context():
        db.create_all()
        _sync_sqlite_schema()
        JobRoleService.seed_sample_roles_if_needed(app.config["DATASET_FOLDER"])
        if app.config["IMPORT_JOB_QUALIFICATIONS"]:
            JobRoleService.import_job_qualifications_csv(
                app.config["JOB_QUALIFICATIONS_CSV"]
            )
        if app.config["LOAD_BUNDLED_ANALYTICS_DATASET"]:
            DatasetAnalyticsService.load_bundled_dataset_if_needed(
                app.config["JOB_QUALIFICATIONS_CSV"]
            )

    @app.cli.command("make-admin")
    def make_admin_command():
        """Promote a registered student email to administrator (usage: flask make-admin)."""
        import click
        from models import Student

        email = click.prompt("Enter registered student email to promote to admin").strip().lower()
        student = Student.query.filter_by(email=email).first()
        if student is None:
            click.echo(f"No student found with email: {email}")
            return
        student.is_admin = True
        db.session.commit()
        click.echo(f"Promoted {student.full_name} ({student.email}) to administrator.")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config.get("DEBUG", True))
