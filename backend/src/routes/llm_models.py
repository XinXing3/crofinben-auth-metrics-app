from flask import Blueprint, request, jsonify
from routes.auth import login_required
from extensions import db
from models.llm_model import LlmModel
from sqlalchemy.exc import IntegrityError
from services.import_service import ImportService


llm_models_bp = Blueprint('llm_models', __name__)


@llm_models_bp.route('/', methods=['GET'])
@login_required
def list_llm_models():
    items = LlmModel.query.order_by(LlmModel.id.asc()).all()
    # 优先返回数据库持久缓存的头像；若缺失则抓取后回写，避免每次刷新重复抓取。
    updated = 0
    for m in items:
        current = (getattr(m, "avatar_cached_url", None) or "").strip()
        if current:
            continue
        org = (getattr(m, "organization", None) or "").strip()
        if not org:
            # 无 organization 也写入 fallback，避免后续请求重复尝试。
            try:
                m.avatar_cached_url = '/figures/ai.png'
                updated += 1
            except Exception:
                pass
            continue
        try:
            logo = ImportService.resolve_logo_from_organization(org, m.name)
        except Exception:
            logo = '/figures/ai.png'
        try:
            m.avatar_cached_url = (logo or '/figures/ai.png')
            updated += 1
        except Exception:
            pass
    if updated:
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()

    return jsonify([{
        "id": m.id,
        "name": m.name,
        "params": m.params,
        "release_date": m.release_date.isoformat() if m.release_date else None,
        "cost_description": m.cost_description,
        "object_oriented": m.object_oriented,
        "is_open_source": (bool(m.is_open_source) if m.is_open_source is not None else None),
        "organization": (getattr(m, "organization", None) or None),
        "logo_src": ((getattr(m, "avatar_cached_url", None) or '/figures/ai.png')),
        "avatar_cached_url": (getattr(m, "avatar_cached_url", None) or None),
        "created_at": m.created_at.isoformat() if m.created_at else None,
    } for m in items]), 200


@llm_models_bp.route('/', methods=['POST'])
@login_required
def create_llm_model():
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    params = (data.get('params') or 'unknown').strip() or 'unknown'
    object_oriented = (data.get('object_oriented') or '').strip() or None
    is_open_source = data.get('is_open_source', None)
    organization = (data.get('organization') or '').strip() or None

    if not name:
        return jsonify({'message': 'name is required.'}), 400

    existing = LlmModel.query.filter_by(name=name).first()
    if existing:
        return jsonify({'message': 'Model already exists.', 'model': {'id': existing.id, 'name': existing.name}}), 200

    obj = LlmModel(
        name=name,
        params=params,
        release_date=None,
        cost_description=None,
        object_oriented=object_oriented,
        is_open_source=(bool(is_open_source) if is_open_source is not None else None),
        organization=(organization or None),
        avatar_cached_url=(ImportService.resolve_logo_from_organization(organization, name) if organization else '/figures/ai.png'),
    )
    db.session.add(obj)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = LlmModel.query.filter_by(name=name).first()
        if existing:
            return jsonify({'message': 'Model already exists.', 'model': {'id': existing.id, 'name': existing.name}}), 200
        return jsonify({'message': 'Failed to create model.'}), 400

    return jsonify({'message': 'Model created successfully.', 'model': {'id': obj.id, 'name': obj.name, 'organization': getattr(obj, "organization", None), 'avatar_cached_url': getattr(obj, "avatar_cached_url", None)}}), 201
