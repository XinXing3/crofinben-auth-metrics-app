from extensions import db
from datetime import datetime

class Language(db.Model):
    __tablename__ = 'languages'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    language_name = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    datasets = db.relationship("Dataset", back_populates="language", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Language(id={self.id}, language_name='{self.language_name}')>"
