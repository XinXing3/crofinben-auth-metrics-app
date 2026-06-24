from app import app
from extensions import db

def create_extra_tables():
    with app.app_context():
        # This will create tables for models that don't exist yet (ImportBatch, ModelResult)
        db.create_all()
        print("Extra tables ensured.")

if __name__ == "__main__":
    create_extra_tables()
