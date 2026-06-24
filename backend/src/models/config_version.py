from extensions import db
from datetime import datetime

class ConfigVersion(db.Model):
    __tablename__ = 'config_versions'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    version_number = db.Column(db.String(20), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<ConfigVersion(id={self.id}, version_number='{self.version_number}')>"
