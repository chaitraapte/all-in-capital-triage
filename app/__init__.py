import os
from pathlib import Path
from flask import Flask
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Config:
    MOCK_MODE = os.environ.get("MOCK_MODE", "1") == "1"
    OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
    OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "google/gemini-2.5-flash")
    TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY", "")
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-me")
    DB_PATH = BASE_DIR / os.environ.get("DB_PATH", "var/app.db")
    CASE_DIR = BASE_DIR / "case"
    APPLICATIONS_DIR = CASE_DIR / "applications"
    EVALS_RESULTS_DIR = BASE_DIR / "evals" / "results"


def create_app():
    app = Flask(
        __name__,
        static_folder=str(BASE_DIR / "public"),
        static_url_path="",
    )
    app.config.from_object(Config)
    Config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    from . import db as db_module
    db_module.init_db(Config.DB_PATH)

    from .routes import bp
    app.register_blueprint(bp)

    return app
