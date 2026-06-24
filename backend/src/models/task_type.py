from extensions import db
from datetime import datetime

class TaskType(db.Model):
    __tablename__ = 'task_types'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    task_name = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    tasks = db.relationship("Task", back_populates="task_type", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<TaskType(id={self.id}, task_name='{self.task_name}')>"
