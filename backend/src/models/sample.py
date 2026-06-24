from extensions import db
from datetime import datetime

class Sample(db.Model):
    __tablename__ = 'samples'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    batch_id = db.Column(db.Integer, db.ForeignKey('import_batches.id'), nullable=False)
    doc_id = db.Column(db.String(255), nullable=False)
    prompt_0 = db.Column(db.Text, nullable=True)
    logit_0 = db.Column(db.Text, nullable=True)
    truth = db.Column(db.Text, nullable=True)
    raw_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    batch = db.relationship("ImportBatch", back_populates="samples")

    def __repr__(self):
        return f"<Sample(id={self.id}, batch_id={self.batch_id}, doc_id='{self.doc_id}')>"
