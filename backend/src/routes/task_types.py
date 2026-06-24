from flask import Blueprint, request, jsonify
from routes.auth import login_required
from extensions import db
from models.task_type import TaskType


task_types_bp = Blueprint('task_types', __name__)


@task_types_bp.route('/', methods=['GET'])
@login_required
def list_task_types():
    items = TaskType.query.order_by(TaskType.id.asc()).all()
    return jsonify([{
        "id": t.id,
        "task_name": t.task_name,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    } for t in items]), 200


@task_types_bp.route('/', methods=['POST'])
@login_required
def create_task_type():
    data = request.get_json(silent=True) or {}
    task_name = (data.get('task_name') or '').strip()
    if not task_name:
        return jsonify({'message': 'task_name is required.'}), 400

    existing = TaskType.query.filter_by(task_name=task_name).first()
    if existing:
        return jsonify({'message': 'Task type already exists.', 'task_type': {'id': existing.id, 'task_name': existing.task_name}}), 200

    obj = TaskType(task_name=task_name)
    db.session.add(obj)
    db.session.commit()
    return jsonify({'message': 'Task type created successfully.', 'task_type': {'id': obj.id, 'task_name': obj.task_name}}), 201

