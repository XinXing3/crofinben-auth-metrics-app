from extensions import db
from datetime import datetime

class Dataset(db.Model):
    __tablename__ = 'datasets'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    dataset_name = db.Column(db.String(100), nullable=False)
    dataset_language_id = db.Column(db.Integer, db.ForeignKey('languages.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    language = db.relationship("Language", back_populates="datasets")
    tasks = db.relationship("Task", secondary="task_dataset_configs", back_populates="datasets")

    def __repr__(self):
        return f"<Dataset(id={self.id}, dataset_name='{self.dataset_name}')>"
