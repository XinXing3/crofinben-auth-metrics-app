from extensions import db
from datetime import datetime

class ImportBatch(db.Model):
    __tablename__ = 'import_batches'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    batch_no = db.Column(db.String(50), unique=True, nullable=False)
    upload_time = db.Column(db.DateTime, default=datetime.utcnow)
    uploader = db.Column(db.String(50), nullable=True)
    file_name = db.Column(db.String(255), nullable=False)
    local_results_path = db.Column(db.String(1024), nullable=True)
    local_json_path = db.Column(db.String(1024), nullable=True)
    file_hash = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(20), default='success')
    error_msg = db.Column(db.Text, nullable=True)
    leaderboard_id = db.Column(db.Integer, db.ForeignKey('leaderboards.id'), nullable=True)
    task_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=True)
    dataset_id = db.Column(db.Integer, db.ForeignKey('datasets.id'), nullable=True)
    llm_model_id = db.Column(db.Integer, db.ForeignKey('llm_models.id'), nullable=True)
    import_mode = db.Column(db.Enum('json_only', 'text_only', 'combo'), nullable=False, default='json_only')

    results = db.relationship("ModelResult", back_populates="batch", cascade="all, delete-orphan")
    samples = db.relationship("Sample", back_populates="batch", cascade="all, delete-orphan")
    leaderboard = db.relationship("Leaderboard")
    task = db.relationship("Task")
    dataset = db.relationship("Dataset")
    llm_model = db.relationship("LlmModel")

    def __repr__(self):
        return f"<ImportBatch(batch_no='{self.batch_no}', upload_time='{self.upload_time}')>"
