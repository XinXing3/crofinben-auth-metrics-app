from flask import Blueprint, request, jsonify, session
from extensions import db
from werkzeug.security import generate_password_hash, check_password_hash
from models.user import User
from models.import_batch import ImportBatch
from functools import wraps
import secrets
from datetime import datetime, timedelta

auth = Blueprint('auth', __name__)

_password_reset_store = {}

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'message': 'Login required.'}), 401
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'message': 'Login required.'}), 401
        user = User.query.get(session['user_id'])
        if not user or user.role != 'admin':
            return jsonify({'message': 'Admin privilege required.'}), 403
        return f(*args, **kwargs)
    return decorated_function

@auth.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    phone = data.get('phone')

    if not username or not password or not phone:
        return jsonify({'message': 'Username, phone and password are required.'}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({'message': 'Username already exists.'}), 400
    
    if phone and User.query.filter_by(phone=phone).first():
        return jsonify({'message': 'Phone number already registered.'}), 400

    hashed_password = generate_password_hash(password)
    new_user = User(
        username=username, 
        email=email or f"{username}@example.com", 
        phone=phone,
        password=hashed_password,
        role='user'
    )

    db.session.add(new_user)
    db.session.commit()

    return jsonify({'message': 'User registered successfully.'}), 201

@auth.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    # Support login via username or phone
    identifier = data.get('identifier') # could be username or phone
    password = data.get('password')

    if not identifier or not password:
        return jsonify({'message': 'Identifier and password are required.'}), 400

    user = User.query.filter((User.username == identifier) | (User.phone == identifier)).first()

    if not user or not check_password_hash(user.password, password):
        return jsonify({'message': 'Invalid credentials.'}), 401

    session['user_id'] = user.id
    session['role'] = user.role
    
    return jsonify({
        'message': 'Login successful.',
        'user': {
            'id': user.id,
            'username': user.username,
            'role': user.role
        }
    }), 200

@auth.route('/logout', methods=['POST'])
@login_required
def logout():
    session.clear()
    return jsonify({'message': 'Logout successful.'}), 200

@auth.route('/delete_account', methods=['DELETE'])
@login_required
def delete_account():
    user_id = session.get('user_id')
    user = User.query.get(user_id)
    if user:
        ImportBatch.query.filter(ImportBatch.uploader == str(user_id)).delete(synchronize_session=False)
        db.session.delete(user)
        db.session.commit()
        session.clear()
        return jsonify({'message': 'Account deleted successfully.'}), 200
    return jsonify({'message': 'User not found.'}), 404

@auth.route('/me', methods=['GET'])
@login_required
def get_me():
    user = User.query.get(session['user_id'])
    return jsonify({
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'phone': user.phone,
        'role': user.role
    }), 200


@auth.route('/password_reset/request', methods=['POST'])
def request_password_reset_code():
    data = request.get_json(silent=True) or {}
    phone = str(data.get('phone') or '').strip()
    if not phone:
        return jsonify({'message': 'phone is required.'}), 400

    user = User.query.filter_by(phone=phone).first()
    if not user:
        return jsonify({'message': 'User not found.'}), 404

    code = f"{secrets.randbelow(1000000):06d}"
    expires_at = datetime.utcnow() + timedelta(minutes=10)
    _password_reset_store[phone] = {
        'code_hash': generate_password_hash(code),
        'expires_at': expires_at,
    }

    return jsonify({
        'message': 'Verification code generated.',
        'expires_in_seconds': 600,
        'code': code,
    }), 200


@auth.route('/password_reset/confirm', methods=['POST'])
def confirm_password_reset():
    data = request.get_json(silent=True) or {}
    phone = str(data.get('phone') or '').strip()
    code = str(data.get('code') or '').strip()
    new_password = str(data.get('new_password') or '')

    if not phone or not code or not new_password:
        return jsonify({'message': 'phone, code, new_password are required.'}), 400

    item = _password_reset_store.get(phone)
    if not item:
        return jsonify({'message': 'No valid verification code found.'}), 400

    expires_at = item.get('expires_at')
    if not expires_at or datetime.utcnow() > expires_at:
        _password_reset_store.pop(phone, None)
        return jsonify({'message': 'Verification code expired.'}), 400

    if not check_password_hash(item.get('code_hash', ''), code):
        return jsonify({'message': 'Invalid verification code.'}), 400

    user = User.query.filter_by(phone=phone).first()
    if not user:
        return jsonify({'message': 'User not found.'}), 404

    user.password = generate_password_hash(new_password)
    db.session.commit()
    _password_reset_store.pop(phone, None)

    return jsonify({'message': 'Password reset successfully.'}), 200
