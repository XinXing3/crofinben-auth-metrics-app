from flask import Blueprint, request, jsonify
from extensions import db
from models.user import User
from models.import_batch import ImportBatch
from routes.auth import admin_required

users_admin = Blueprint('users_admin', __name__)

@users_admin.route('/', methods=['GET'])
@admin_required
def get_all_users():
    users = User.query.all()
    return jsonify([{
        'id': u.id,
        'username': u.username,
        'email': u.email,
        'phone': u.phone,
        'role': u.role,
        'created_at': u.created_at.isoformat()
    } for u in users]), 200

@users_admin.route('/<int:user_id>', methods=['DELETE'])
@admin_required
def admin_delete_user(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': 'User not found.'}), 404
    
    if user.role == 'admin':
        return jsonify({'message': 'Cannot delete admin account.'}), 403

    ImportBatch.query.filter(ImportBatch.uploader == str(user_id)).delete(synchronize_session=False)
    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': f'User {user.username} deleted successfully.'}), 200
