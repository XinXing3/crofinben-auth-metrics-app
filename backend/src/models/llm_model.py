from extensions import db
from datetime import datetime

class LlmModel(db.Model):
    __tablename__ = 'llm_models'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    params = db.Column(db.String(50), nullable=False)
    release_date = db.Column(db.Date, nullable=True)
    cost_description = db.Column(db.Text, nullable=True)
    object_oriented = db.Column(db.String(100), nullable=True)
    is_open_source = db.Column(db.Boolean, nullable=True)
    organization = db.Column(db.String(100), nullable=True)
    # 持久缓存抓取到的头像地址，避免每次刷新都重复抓取
    avatar_cached_url = db.Column(db.String(512), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<LlmModel(id={self.id}, name='{self.name}')>"
