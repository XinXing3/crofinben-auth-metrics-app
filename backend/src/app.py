from flask import Flask
from flask_cors import CORS
from config.settings import Config
from extensions import db, migrate
import os
from sqlalchemy import text

from models.user import User
from models.leaderboard import Leaderboard
from models.task_type import TaskType
from models.task import Task
from models.language import Language
from models.dataset import Dataset
from models.metric import Metric
from models.configs import TaskDatasetConfig, TaskDatasetMetricConfig
from models.config_version import ConfigVersion
from models.llm_model import LlmModel
from models.import_batch import ImportBatch
from models.model_result import ModelResult
from models.sample import Sample
from models.data_pool_entry import DataPoolEntry

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = Config.SECRET_KEY
CORS(
    app,
    supports_credentials=True,
    resources={
        r"/api/*": {
            "origins": ["http://localhost:8080", "http://127.0.0.1:8080"],
        }
    },
)

db.init_app(app)
migrate.init_app(app, db)

from routes.auth import auth as auth_blueprint
from routes.users_admin import users_admin as users_admin_blueprint
from routes.leaderboards import leaderboards_bp as leaderboards_blueprint
from routes.tasks import tasks as tasks_blueprint
from routes.task_types import task_types_bp as task_types_blueprint
from routes.llm_models import llm_models_bp as llm_models_blueprint
from routes.import_route import import_bp as import_blueprint
from routes.data_pool import data_pool_bp as data_pool_blueprint
from routes.json_library import json_library_bp as json_library_blueprint
from routes.datasets import datasets_bp as datasets_blueprint

app.register_blueprint(auth_blueprint, url_prefix='/api/auth')
app.register_blueprint(users_admin_blueprint, url_prefix='/api/admin/users')
app.register_blueprint(leaderboards_blueprint, url_prefix='/api/leaderboards')
app.register_blueprint(tasks_blueprint, url_prefix='/api/tasks')
app.register_blueprint(task_types_blueprint, url_prefix='/api/task_types')
app.register_blueprint(llm_models_blueprint, url_prefix='/api/llm_models')
app.register_blueprint(import_blueprint, url_prefix='/api/import')
app.register_blueprint(data_pool_blueprint, url_prefix='/api/data_pool')
app.register_blueprint(json_library_blueprint, url_prefix='/api/json_library')
app.register_blueprint(datasets_blueprint, url_prefix='/api/datasets')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        try:
            col_exists = db.session.execute(
                text(
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'llm_models' AND COLUMN_NAME = 'is_open_source'"
                )
            ).scalar()
            if int(col_exists or 0) == 0:
                db.session.execute(text("ALTER TABLE llm_models ADD COLUMN is_open_source TINYINT(1) NULL"))
                db.session.commit()
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
        try:
            col_exists = db.session.execute(
                text(
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'llm_models' AND COLUMN_NAME = 'organization'"
                )
            ).scalar()
            if int(col_exists or 0) == 0:
                db.session.execute(text("ALTER TABLE llm_models ADD COLUMN organization VARCHAR(100) NULL"))
                db.session.commit()
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
        try:
            col_exists = db.session.execute(
                text(
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'llm_models' AND COLUMN_NAME = 'logo_url'"
                )
            ).scalar()
            if int(col_exists or 0) == 0:
                # 已移除 logo_url 字段，确保存在 organization 字段以供运行时解析 HF Mirror
                pass
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
        try:
            col_exists = db.session.execute(
                text(
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'llm_models' AND COLUMN_NAME = 'avatar_cached_url'"
                )
            ).scalar()
            if int(col_exists or 0) == 0:
                db.session.execute(text("ALTER TABLE llm_models ADD COLUMN avatar_cached_url VARCHAR(512) NULL"))
                db.session.commit()
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
    port = int(os.getenv("PORT", "5001"))
    debug = str(os.getenv("FLASK_DEBUG", str(bool(Config.DEBUG)))).strip().lower() in ("1", "true", "yes", "y", "on")
    app.run(debug=debug, port=port, use_reloader=debug)
