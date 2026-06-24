from extensions import db
from datetime import datetime


class DataPoolEntry(db.Model):
    __tablename__ = 'data_pool_entries'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    batch_id = db.Column(db.Integer, db.ForeignKey('import_batches.id'), nullable=False, unique=True)
    owner_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    source_kind = db.Column(db.Enum('file', 'csv', 'manual'), nullable=False, default='file')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    batch = db.relationship("ImportBatch")
    owner = db.relationship("User")

    def __repr__(self):
        return f"<DataPoolEntry(id={self.id}, batch_id={self.batch_id}, owner_user_id={self.owner_user_id})>"
