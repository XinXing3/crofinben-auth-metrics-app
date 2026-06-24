from extensions import db
from datetime import datetime

class Leaderboard(db.Model):
    __tablename__ = 'leaderboards'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    creator = db.relationship("User", back_populates="leaderboards")

    def __repr__(self):
        return f"<Leaderboard(id={self.id}, name='{self.name}', creator_id={self.creator_id})>"
