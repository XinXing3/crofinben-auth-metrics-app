from flask import jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from models.user import User
from extensions import db

class AuthService:
    @staticmethod
    def register(username, email, password):
        if User.query.filter_by(username=username).first():
            return jsonify({"message": "Username already exists"}), 400
        
        if User.query.filter_by(email=email).first():
            return jsonify({"message": "Email already exists"}), 400
        
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, email=email, password_hash=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        return jsonify({"message": "User registered successfully"}), 201

    @staticmethod
    def login(username, password):
        user = User.query.filter_by(username=username).first()
        if not user or not check_password_hash(user.password_hash, password):
            return jsonify({"message": "Invalid credentials"}), 401
        
        return jsonify({"message": "Login successful"}), 200

    @staticmethod
    def logout():
        return jsonify({"message": "Logout successful"}), 200
