from extensions import db
from datetime import datetime

class ModelResult(db.Model):
    __tablename__ = 'model_results'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    batch_id = db.Column(db.Integer, db.ForeignKey('import_batches.id'), nullable=False)
    model_id = db.Column(db.Integer, db.ForeignKey('llm_models.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=False)
    dataset_id = db.Column(db.Integer, db.ForeignKey('datasets.id'), nullable=False)
    metric_id = db.Column(db.Integer, db.ForeignKey('metrics.id'), nullable=False)
    metric_value = db.Column(db.Float, nullable=False)
    is_aggregate = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    batch = db.relationship("ImportBatch", back_populates="results")
    model = db.relationship("LlmModel")
    task = db.relationship("Task")
    dataset = db.relationship("Dataset")
    metric = db.relationship("Metric")

    def __repr__(self):
        return f"<ModelResult(model_id={self.model_id}, task_id={self.task_id}, metric_id={self.metric_id}, metric_value={self.metric_value})>"
