from extensions import db
from datetime import datetime

class TaskDatasetConfig(db.Model):
    __tablename__ = 'task_dataset_configs'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    task_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=False)
    dataset_id = db.Column(db.Integer, db.ForeignKey('datasets.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class TaskDatasetMetricConfig(db.Model):
    __tablename__ = 'task_dataset_metric_configs'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    task_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=False)
    dataset_id = db.Column(db.Integer, db.ForeignKey('datasets.id'), nullable=False)
    metric_id = db.Column(db.Integer, db.ForeignKey('metrics.id'), nullable=False)
    metric_weight = db.Column(db.Numeric(10, 4), nullable=True)
    aggregation_method = db.Column(db.Enum('average', 'weighted_average', 'custom_formula'), nullable=False, default='average')
    aggregation_formula = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    task = db.relationship("Task")
    dataset = db.relationship("Dataset")
    metric = db.relationship("Metric")
