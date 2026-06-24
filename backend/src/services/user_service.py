from extensions import db
from models.user import User
from utils.security import hash_password, verify_password

class UserService:
    @staticmethod
    def register_user(username: str, email: str, password: str):
        if User.query.filter_by(username=username).first():
            return None
        hashed_password = hash_password(password)
        new_user = User(username=username, email=email, password_hash=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        return new_user

    @staticmethod
    def login_user(username: str, password: str):
        user = User.query.filter_by(username=username).first()
        if user and verify_password(user.password_hash, password):
            return user
        return None

    @staticmethod
    def delete_user(user_id: int):
        user = User.query.get(user_id)
        if user:
            db.session.delete(user)
            db.session.commit()
            return True
        return False

    @staticmethod
    def get_user(user_id: int):
        return User.query.get(user_id)
