from extensions import db
from datetime import datetime

class Task(db.Model):
    __tablename__ = 'tasks'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    task_type_id = db.Column(db.Integer, db.ForeignKey('task_types.id'), nullable=False)
    task_name = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    task_type = db.relationship("TaskType", back_populates="tasks")
    datasets = db.relationship("Dataset", secondary="task_dataset_configs", back_populates="tasks")

    def __repr__(self):
        return f"<Task(id={self.id}, task_name='{self.task_name}')>"
