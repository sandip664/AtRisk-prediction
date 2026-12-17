import os
from datetime import timedelta

from dotenv import load_dotenv


load_dotenv()


class Config:
    _environment = os.getenv("APP_ENV", os.getenv("FLASK_ENV", "local")).lower()
    SECRET_KEY = os.getenv("SECRET_KEY")
    if not SECRET_KEY:
        if _environment in {"local", "development"}:
            SECRET_KEY = "dev-key-12345"
        else:
            raise RuntimeError(
                "SECRET_KEY must be set for non-local/development environments."
            )
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:@localhost/academic_risk_prediction",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    SESSION_REFRESH_EACH_REQUEST = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
