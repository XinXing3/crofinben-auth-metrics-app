import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from app import app
from extensions import db
from models.user import User
from werkzeug.security import generate_password_hash

def init_admin():
    with app.app_context():
        # Check if admin exists
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            print("Creating admin account...")
            admin = User(
                username='admin',
                password=generate_password_hash('123456'),
                email='admin@crofinben.com',
                phone='10000000000', # Default phone for admin
                role='admin'
            )
            db.session.add(admin)
            db.session.commit()
            print("Admin account created successfully.")
        else:
            # Update password just in case
            admin.password = generate_password_hash('123456')
            admin.role = 'admin'
            db.session.commit()
            print("Admin account already exists, password updated.")

if __name__ == "__main__":
    init_admin()
