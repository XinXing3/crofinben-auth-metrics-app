from flask import request, jsonify
from functools import wraps
from your_project_name.models.user import User
from your_project_name.utils.security import verify_password

def auth_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token:
            return jsonify({'message': 'Token is missing!'}), 401
        
        user = User.verify_auth_token(token)
        if not user:
            return jsonify({'message': 'Invalid token!'}), 401
        
        return f(user, *args, **kwargs)
    
    return decorated_function

def check_user_authenticated(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user_id = request.cookies.get('user_id')
        if not user_id:
            return jsonify({'message': 'User not authenticated!'}), 401
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({'message': 'User not found!'}), 404
        
        return f(user, *args, **kwargs)
    
    return decorated_function