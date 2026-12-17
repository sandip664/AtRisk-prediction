from flask import Flask

from config import Config
from app.extensions import db, login_manager, csrf


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    login_manager.session_protection = "strong"
    login_manager.login_view = "auth.login"

    @app.after_request
    def add_no_cache_headers(response):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response

    with app.app_context():
        db.create_all()
        inspector = db.inspect(db.engine)
        if "students" in inspector.get_table_names():
            student_columns = {column["name"] for column in inspector.get_columns("students")}
            if "foundational_concept_mastery" not in student_columns:
                db.session.execute(db.text(
                    "ALTER TABLE students ADD COLUMN foundational_concept_mastery FLOAT DEFAULT 75.0"
                ))
                db.session.commit()
        if "risk_configs" in inspector.get_table_names():
            config_columns = {column["name"] for column in inspector.get_columns("risk_configs")}
            if "min_mastery_score" not in config_columns:
                db.session.execute(db.text(
                    "ALTER TABLE risk_configs ADD COLUMN min_mastery_score FLOAT DEFAULT 50.0"
                ))
                db.session.commit()

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from app.auth import auth_bp
    from app.dashboard import dashboard_bp
    from app.admin import admin_bp
    from app.data_entry import data_entry_bp
    from app.scoring import scoring_bp
    from app.reports import reports_bp
    from app.errors import errors_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(data_entry_bp)
    app.register_blueprint(scoring_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(errors_bp)

    return app
