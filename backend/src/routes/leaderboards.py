from flask import Blueprint, request, jsonify, session, Response
from extensions import db
from models.leaderboard import Leaderboard
from models.user import User
from routes.auth import login_required, admin_required
from models.import_batch import ImportBatch
from models.model_result import ModelResult
from models.task import Task
from models.dataset import Dataset
from models.language import Language
from models.llm_model import LlmModel
from models.metric import Metric
from models.sample import Sample
from models.task_type import TaskType
from models.data_pool_entry import DataPoolEntry
from services.import_service import ImportService
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
import os
import json
import csv
import io
import urllib.parse

leaderboards_bp = Blueprint('leaderboards', __name__)

_OVERVIEW_CACHE = {}
_OVERVIEW_BY_LANGUAGE_CACHE = {}
_OVERVIEW_BY_TASK_TYPE_CACHE = {}
_OVERVIEW_CACHE_NS = "metric_alias_v1"


def _csv_cell(v):
    if v is None:
        return ""
    return v


def _csv_response(filename, header, rows):
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf)
    w.writerow(header)
    for r in rows:
        w.writerow([_csv_cell(x) for x in (r or [])])
    content = buf.getvalue()
    resp = Response(content, mimetype="text/csv; charset=utf-8")
    quoted = urllib.parse.quote(str(filename or "export.csv"))
    resp.headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quoted}"
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _delete_batches_with_source_rule(batch_rows):
    target_batches = [b for b in (batch_rows or []) if b is not None and b.id is not None]
    if not target_batches:
        return {"deleted_batch_ids": [], "deleted_data_pool_entry_ids": [], "cascade_deleted_batch_ids": []}

    target_ids = {int(b.id) for b in target_batches}
    all_target_ids = set()
    delete_data_pool_for_ids = set()

    for b in target_batches:
        bid = int(b.id)
        has_pool_entry = DataPoolEntry.query.filter_by(batch_id=bid).first() is not None
        if not has_pool_entry:
            # Imported from pool: only delete this batch in current leaderboard.
            all_target_ids.add(bid)
            continue

        # User-created/source batch: remove source pool data and all downstream pool imports.
        related = (
            ImportBatch.query.filter_by(
                file_hash=b.file_hash,
                task_id=b.task_id,
                dataset_id=b.dataset_id,
                llm_model_id=b.llm_model_id,
                status="success",
            )
            .all()
        )
        related_ids = {int(x.id) for x in related if x and x.id}
        all_target_ids |= related_ids
        delete_data_pool_for_ids |= related_ids

    deleted_entry_ids = []
    if delete_data_pool_for_ids:
        entry_rows = DataPoolEntry.query.filter(DataPoolEntry.batch_id.in_(list(delete_data_pool_for_ids))).all()
        deleted_entry_ids = [int(e.id) for e in entry_rows if e and e.id]
        DataPoolEntry.query.filter(DataPoolEntry.batch_id.in_(list(delete_data_pool_for_ids))).delete(synchronize_session=False)

    if all_target_ids:
        ImportBatch.query.filter(ImportBatch.id.in_(list(all_target_ids))).delete(synchronize_session=False)
    db.session.commit()

    return {
        "deleted_batch_ids": sorted(list(all_target_ids)),
        "deleted_data_pool_entry_ids": sorted(list(deleted_entry_ids)),
        "cascade_deleted_batch_ids": sorted(list(all_target_ids - target_ids)),
    }

@leaderboards_bp.route('/', methods=['POST'])
@login_required
def create_leaderboard():
    data = request.get_json()
    name = data.get('name')
    description = data.get('description')

    if not name:
        return jsonify({'message': 'Leaderboard name is required.'}), 400

    new_lb = Leaderboard(
        name=name,
        description=description,
        creator_id=session['user_id']
    )

    db.session.add(new_lb)
    db.session.commit()

    return jsonify({
        'message': 'Leaderboard created successfully.',
        'leaderboard': {
            'id': new_lb.id,
            'name': new_lb.name,
            'creator_id': new_lb.creator_id,
            'created_at': new_lb.created_at.isoformat(),
            'updated_at': new_lb.updated_at.isoformat()
        }
    }), 201

@leaderboards_bp.route('/', methods=['GET'])
@login_required
def get_leaderboards():
    q = (
        Leaderboard.query
        .filter(Leaderboard.creator_id == session.get('user_id'))
        .order_by(Leaderboard.id.asc())
    )
    lbs = q.all()
    return jsonify([{
        'id': lb.id,
        'name': lb.name,
        'description': lb.description,
        'creator_id': lb.creator_id,
        'created_at': lb.created_at.isoformat()
    } for lb in lbs]), 200

@leaderboards_bp.route('/<int:lb_id>', methods=['PUT'])
@login_required
def update_leaderboard(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    data = request.get_json(silent=True) or {}
    name = data.get('name')
    description = data.get('description')

    if name is not None:
        if not str(name).strip():
            return jsonify({'message': 'Leaderboard name is required.'}), 400
        lb.name = str(name).strip()
    if description is not None:
        lb.description = description

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'message': 'Leaderboard name already exists for this user.'}), 400

    return jsonify({
        'message': 'Leaderboard updated successfully.',
        'leaderboard': {
            'id': lb.id,
            'name': lb.name,
            'description': lb.description,
            'creator_id': lb.creator_id,
            'created_at': lb.created_at.isoformat() if lb.created_at else None,
            'updated_at': lb.updated_at.isoformat() if lb.updated_at else None,
        }
    }), 200


@leaderboards_bp.route('/<int:lb_id>', methods=['GET'])
@login_required
def get_leaderboard_detail(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    return jsonify({
        'id': lb.id,
        'name': lb.name,
        'description': lb.description,
        'creator_id': lb.creator_id,
        'created_at': lb.created_at.isoformat() if lb.created_at else None,
        'updated_at': lb.updated_at.isoformat() if lb.updated_at else None,
    }), 200

@leaderboards_bp.route('/<int:lb_id>', methods=['DELETE'])
@login_required
def delete_leaderboard(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    # Find all success batches in this leaderboard
    batches = ImportBatch.query.filter_by(leaderboard_id=int(lb_id), status='success').all()
    if batches:
        _delete_batches_with_source_rule(batches)

    db.session.delete(lb)
    db.session.commit()
    return jsonify({'message': 'Leaderboard deleted successfully.'}), 200

@leaderboards_bp.route('/<int:lb_id>/rankings', methods=['GET'])
@login_required
def get_rankings(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    task_id = request.args.get('task_id')
    task_name = request.args.get('task_name')
    dataset_id = request.args.get('dataset_id')
    dataset_name = request.args.get('dataset_name')
    raw_metric_name = request.args.get('metric_name') or "avg"

    task = None
    if task_id:
        task = Task.query.get(int(task_id))
    elif task_name:
        task = Task.query.filter_by(task_name=str(task_name)).first()
    if not task:
        return jsonify({'message': 'Task not found.'}), 400

    dataset = None
    if dataset_id:
        dataset = Dataset.query.get(int(dataset_id))
    elif dataset_name:
        dataset = Dataset.query.filter_by(dataset_name=str(dataset_name)).first()
    if not dataset:
        return jsonify({'message': 'Dataset not found.'}), 400

    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.task_id == task.id,
            ImportBatch.dataset_id == dataset.id,
            ImportBatch.status == "success",
        )
        .group_by(ImportBatch.llm_model_id)
        .subquery()
    )

    rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.local_results_path,
            ImportBatch.local_json_path,
            LlmModel.name.label("model_name"),
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .order_by(ModelResult.metric_value.desc())
        .all()
    )

    results = []
    for r in rows:
        value = float(r.metric_value)
        results.append({
            "model_name": r.model_name,
            "metric_name": metric_name,
            "value": value,
            "avg": value if metric_name == "avg" else None,
            "local_results_path": r.local_results_path,
            "local_json_path": r.local_json_path,
            "file_exists": (r.local_results_path is not None and os.path.exists(r.local_results_path)),
        })

    return jsonify({
        "leaderboard_id": lb_id,
        "task_id": task.id,
        "dataset_id": dataset.id,
        "metric_name": metric_name,
        "count": len(results),
        "rankings": results,
    }), 200


@leaderboards_bp.route('/<int:lb_id>/tasks', methods=['GET'])
@login_required
def get_leaderboard_tasks(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    rows = (
        db.session.query(Task.id, Task.task_name)
        .join(ImportBatch, ImportBatch.task_id == Task.id)
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
        )
        .distinct()
        .order_by(Task.task_name.asc())
        .all()
    )
    return jsonify([{"id": int(tid), "task_name": tname} for (tid, tname) in rows]), 200


@leaderboards_bp.route('/<int:lb_id>/tasks/<int:task_id>/datasets', methods=['GET'])
@login_required
def get_leaderboard_task_datasets(lb_id, task_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    rows = (
        db.session.query(Dataset.id, Dataset.dataset_name)
        .join(ImportBatch, ImportBatch.dataset_id == Dataset.id)
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.task_id == task_id,
            ImportBatch.status == "success",
        )
        .distinct()
        .all()
    )

    preferred_order = [
        "FE", "FPB", "FinSent", "MayFPB",
        "StockA", "ACL18", "IndCIKM18", "FilACL18",
        "NA", "EDTSUM", "URLSum", "ThaNA",
        "NL", "Headlines", "AppRevs", "VieNL",
    ]
    preferred_rank = {name: idx for idx, name in enumerate(preferred_order)}

    out = [{"id": int(did), "name": str(dname)} for (did, dname) in rows]
    out.sort(key=lambda d: (preferred_rank.get(d["name"], 10_000), d["name"]))
    return jsonify({"leaderboard_id": lb_id, "task_id": int(task_id), "datasets": out}), 200


@leaderboards_bp.route('/<int:lb_id>/tasks/<int:task_id>/datasets/<int:dataset_id>/models', methods=['GET'])
@login_required
def get_leaderboard_task_dataset_models(lb_id, task_id, dataset_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    rows = (
        db.session.query(LlmModel.id, LlmModel.name)
        .join(ImportBatch, ImportBatch.llm_model_id == LlmModel.id)
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.task_id == task_id,
            ImportBatch.dataset_id == dataset_id,
            ImportBatch.status == "success",
        )
        .distinct()
        .order_by(LlmModel.name.asc())
        .all()
    )
    return jsonify({
        "leaderboard_id": int(lb_id),
        "task_id": int(task_id),
        "dataset_id": int(dataset_id),
        "models": [{"id": int(mid), "name": str(mname)} for (mid, mname) in rows],
    }), 200


@leaderboards_bp.route('/<int:lb_id>/delete_scope', methods=['POST'])
@login_required
def delete_leaderboard_scope(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    data = request.get_json(silent=True) or {}
    scope = str(data.get('scope') or '').strip()
    task_id = data.get('task_id')
    dataset_id = data.get('dataset_id')
    llm_model_id = data.get('llm_model_id')

    q = ImportBatch.query.filter_by(leaderboard_id=int(lb_id), status='success')
    if scope == 'task':
        if not task_id:
            return jsonify({'message': 'task_id is required for task scope.'}), 400
        q = q.filter(ImportBatch.task_id == int(task_id))
    elif scope == 'task_dataset':
        if not task_id or not dataset_id:
            return jsonify({'message': 'task_id and dataset_id are required for task_dataset scope.'}), 400
        q = q.filter(
            ImportBatch.task_id == int(task_id),
            ImportBatch.dataset_id == int(dataset_id),
        )
    elif scope == 'task_dataset_model':
        if not task_id or not dataset_id or not llm_model_id:
            return jsonify({'message': 'task_id, dataset_id and llm_model_id are required for task_dataset_model scope.'}), 400
        q = q.filter(
            ImportBatch.task_id == int(task_id),
            ImportBatch.dataset_id == int(dataset_id),
            ImportBatch.llm_model_id == int(llm_model_id),
        )
    else:
        return jsonify({'message': 'scope must be one of: task, task_dataset, task_dataset_model.'}), 400

    rows = q.all()
    if not rows:
        return jsonify({
            'message': 'No matching import data found to delete.',
            'scope': scope,
            'deleted_count': 0,
            'cascade_deleted_count': 0,
            'deleted_data_pool_entry_count': 0,
        }), 200

    result = _delete_batches_with_source_rule(rows)
    deleted_ids = result.get("deleted_batch_ids") or []
    cascade_ids = result.get("cascade_deleted_batch_ids") or []
    deleted_entries = result.get("deleted_data_pool_entry_ids") or []
    return jsonify({
        'message': 'Delete completed.',
        'scope': scope,
        'deleted_count': len(deleted_ids),
        'deleted_batch_ids': deleted_ids,
        'cascade_deleted_count': len(cascade_ids),
        'cascade_deleted_batch_ids': cascade_ids,
        'deleted_data_pool_entry_count': len(deleted_entries),
        'deleted_data_pool_entry_ids': deleted_entries,
    }), 200


@leaderboards_bp.route('/<int:lb_id>/tasks/<int:task_id>/metrics', methods=['GET'])
@login_required
def get_leaderboard_task_metrics(lb_id, task_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.task_id == task_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.dataset_id)
        .subquery()
    )

    rows = (
        db.session.query(Metric.metric_name)
        .select_from(ModelResult)
        .join(latest_batch_subq, ModelResult.batch_id == latest_batch_subq.c.max_batch_id)
        .join(Metric, Metric.id == ModelResult.metric_id)
        .filter(Metric.metric_name.isnot(None))
        .distinct()
        .all()
    )

    task_type_name = ""
    try:
        t = Task.query.get(int(task_id))
        if t and t.task_type_id:
            tt = TaskType.query.get(int(t.task_type_id))
            if tt and tt.task_name:
                task_type_name = str(tt.task_name)
    except Exception:
        task_type_name = ""

    names = []
    seen = set()
    for (n,) in rows:
        s = str(n).strip()
        if not s:
            continue
        std = ImportService.normalize_metric_name(s, task_type_name)
        if not std:
            continue
        if std in seen:
            continue
        names.append(std)
        seen.add(std)

    if "avg" not in seen:
        names = ["avg"] + sorted(names, key=lambda x: x.lower())
    else:
        rest = [x for x in names if x != "avg"]
        names = ["avg"] + sorted(rest, key=lambda x: x.lower())

    return jsonify({
        "leaderboard_id": lb_id,
        "task_id": int(task_id),
        "metrics": names,
    }), 200

@leaderboards_bp.route('/<int:lb_id>/scores', methods=['GET'])
@login_required
def get_scores(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or "avg"
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.task_id.label("task_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.task_id, ImportBatch.dataset_id)
        .subquery()
    )

    rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.task_id,
            ImportBatch.dataset_id,
            ImportBatch.local_results_path,
            ImportBatch.local_json_path,
            LlmModel.name.label("model_name"),
            ModelResult.metric_value.label("metric_value"),
            Task.task_name,
            Dataset.dataset_name,
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(Task, Task.id == ImportBatch.task_id)
        .join(Dataset, Dataset.id == ImportBatch.dataset_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    results = []
    for r in rows:
        results.append({
            "model_name": r.model_name,
            "task_id": r.task_id,
            "task_name": r.task_name,
            "dataset_id": r.dataset_id,
            "dataset_name": r.dataset_name,
            "metric_name": metric_name,
            "value": float(r.metric_value),
            "local_results_path": r.local_results_path,
            "local_json_path": r.local_json_path,
            "file_exists": (r.local_results_path is not None and os.path.exists(r.local_results_path)),
        })

    return jsonify({
        "leaderboard_id": lb_id,
        "metric_name": metric_name,
        "count": len(results),
        "scores": results,
    }), 200


@leaderboards_bp.route('/<int:lb_id>/overview', methods=['GET'])
@login_required
def get_overview(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or 'avg'
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    max_success_batch_id = (
        db.session.query(func.max(ImportBatch.id))
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
        )
        .scalar()
    ) or 0

    cache_key = (int(lb_id), str(metric_name), _OVERVIEW_CACHE_NS)
    cached = _OVERVIEW_CACHE.get(cache_key)
    if cached and int(cached.get("max_success_batch_id") or 0) == int(max_success_batch_id):
        return jsonify(cached.get("payload") or {}), 200

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.dataset_id)
        .subquery()
    )

    base_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            LlmModel.name.label("model_name"),
            Dataset.dataset_name.label("dataset_name"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(Dataset, Dataset.id == ImportBatch.dataset_id)
        .all()
    )

    dataset_by_id = {}
    model_by_id = {}
    for r in base_rows:
        if r.dataset_id is None or r.llm_model_id is None:
            continue
        dataset_by_id[int(r.dataset_id)] = str(r.dataset_name)
        model_by_id[int(r.llm_model_id)] = str(r.model_name)

    metric_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    values = {}
    for r in metric_rows:
        if r.dataset_id is None or r.llm_model_id is None:
            continue
        values[(int(r.llm_model_id), int(r.dataset_id))] = float(r.metric_value)

    preferred_order = [
        "FE", "FPB", "FinSent", "MayFPB",
        "StockA", "ACL18", "IndCIKM18", "FilACL18",
        "NA", "EDTSUM", "URLSum", "ThaNA",
        "NL", "Headlines", "AppRevs", "VieNL",
    ]
    preferred_rank = {name: idx for idx, name in enumerate(preferred_order)}
    dataset_items = [{"id": ds_id, "name": dataset_by_id[ds_id]} for ds_id in dataset_by_id.keys()]
    dataset_items.sort(key=lambda d: (preferred_rank.get(d["name"], 10_000), d["name"]))
    model_items = [{"id": m_id, "name": model_by_id[m_id]} for m_id in sorted(model_by_id.keys(), key=lambda i: model_by_id[i])]

    dataset_ids = [d["id"] for d in dataset_items]
    radar_series = []
    bar_items = []

    for m in model_items:
        data = []
        s = 0.0
        c = 0
        for ds_id in dataset_ids:
            v = values.get((m["id"], ds_id))
            if v is None:
                data.append(None)
            else:
                data.append(v)
                s += v
                c += 1
        overall = (s / c) if c else None
        radar_series.append({"model_id": m["id"], "model_name": m["name"], "data": data})
        bar_items.append({"model_id": m["id"], "model_name": m["name"], "value": overall})

    bar_items_sorted = sorted([x for x in bar_items if x["value"] is not None], key=lambda x: x["value"], reverse=True)

    payload = {
        "leaderboard_id": lb_id,
        "metric_name": metric_name,
        "data_version": int(max_success_batch_id),
        "datasets": dataset_items,
        "radar": {
            "labels": [d["name"] for d in dataset_items],
            "series": radar_series,
        },
        "bar": {
            "items": bar_items_sorted,
        },
    }

    if len(_OVERVIEW_CACHE) >= 64:
        _OVERVIEW_CACHE.clear()
    _OVERVIEW_CACHE[cache_key] = {
        "max_success_batch_id": int(max_success_batch_id),
        "payload": payload,
    }

    return jsonify(payload), 200


@leaderboards_bp.route('/<int:lb_id>/export/overview/radar.csv', methods=['GET'])
@login_required
def export_overview_radar_csv(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or 'avg'
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.dataset_id)
        .subquery()
    )

    base_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            LlmModel.name.label("model_name"),
            Dataset.dataset_name.label("dataset_name"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(Dataset, Dataset.id == ImportBatch.dataset_id)
        .all()
    )

    dataset_by_id = {}
    model_by_id = {}
    for r in base_rows:
        if r.dataset_id is None or r.llm_model_id is None:
            continue
        dataset_by_id[int(r.dataset_id)] = str(r.dataset_name)
        model_by_id[int(r.llm_model_id)] = str(r.model_name)

    metric_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    values = {}
    for r in metric_rows:
        if r.dataset_id is None or r.llm_model_id is None:
            continue
        values[(int(r.llm_model_id), int(r.dataset_id))] = float(r.metric_value)

    preferred_order = [
        "FE", "FPB", "FinSent", "MayFPB",
        "StockA", "ACL18", "IndCIKM18", "FilACL18",
        "NA", "EDTSUM", "URLSum", "ThaNA",
        "NL", "Headlines", "AppRevs", "VieNL",
    ]
    preferred_rank = {name: idx for idx, name in enumerate(preferred_order)}
    dataset_items = [{"id": ds_id, "name": dataset_by_id[ds_id]} for ds_id in dataset_by_id.keys()]
    dataset_items.sort(key=lambda d: (preferred_rank.get(d["name"], 10_000), d["name"]))
    model_items = [{"id": m_id, "name": model_by_id[m_id]} for m_id in sorted(model_by_id.keys(), key=lambda i: model_by_id[i])]
    dataset_ids = [d["id"] for d in dataset_items]

    header = ["model_name"] + [d["name"] for d in dataset_items] + ["overall"]
    out_rows = []
    for m in model_items:
        s = 0.0
        c = 0
        row = [m["name"]]
        for ds_id in dataset_ids:
            v = values.get((m["id"], ds_id))
            row.append(v)
            if v is not None:
                s += float(v)
                c += 1
        row.append((s / c) if c else None)
        out_rows.append(row)

    filename = f"{lb.name}_overview_radar_{metric_name}.csv"
    return _csv_response(filename, header, out_rows)


@leaderboards_bp.route('/<int:lb_id>/export/overview/bar.csv', methods=['GET'])
@login_required
def export_overview_bar_csv(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or 'avg'
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")
    sort_key = str(request.args.get("sort") or "value_desc").strip()

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.dataset_id)
        .subquery()
    )

    base_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            LlmModel.name.label("model_name"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .all()
    )

    model_by_id = {}
    dataset_ids_by_model = {}
    for r in base_rows:
        if r.llm_model_id is None or r.dataset_id is None:
            continue
        mid = int(r.llm_model_id)
        model_by_id[mid] = str(r.model_name)
        dataset_ids_by_model.setdefault(mid, set()).add(int(r.dataset_id))

    metric_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    values = {}
    for r in metric_rows:
        if r.dataset_id is None or r.llm_model_id is None:
            continue
        values[(int(r.llm_model_id), int(r.dataset_id))] = float(r.metric_value)

    items = []
    for mid, name in model_by_id.items():
        ds_ids = dataset_ids_by_model.get(mid) or set()
        s = 0.0
        c = 0
        for ds_id in ds_ids:
            v = values.get((mid, int(ds_id)))
            if v is None:
                continue
            s += float(v)
            c += 1
        overall = (s / c) if c else None
        items.append({"model_name": name, "value": overall})

    def _sort_tuple(x):
        v = x.get("value")
        name = str(x.get("model_name") or "")
        if v is None:
            return (1, 0.0, name.lower())
        return (0, float(v), name.lower())

    if sort_key == "value_asc":
        items.sort(key=_sort_tuple)
    elif sort_key == "name_asc":
        items.sort(key=lambda x: str(x.get("model_name") or "").lower())
    elif sort_key == "name_desc":
        items.sort(key=lambda x: str(x.get("model_name") or "").lower(), reverse=True)
    else:
        items.sort(key=_sort_tuple, reverse=True)

    header = ["rank", "model_name", "value", "metric_name"]
    out_rows = []
    rank = 0
    for it in items:
        if it.get("value") is None:
            continue
        rank += 1
        out_rows.append([rank, it.get("model_name"), it.get("value"), metric_name])

    filename = f"{lb.name}_overview_bar_{metric_name}.csv"
    return _csv_response(filename, header, out_rows)


@leaderboards_bp.route('/<int:lb_id>/overview_by_language', methods=['GET'])
@login_required
def get_overview_by_language(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or 'avg'
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    max_success_batch_id = (
        db.session.query(func.max(ImportBatch.id))
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
        )
        .scalar()
    ) or 0

    cache_key = (int(lb_id), str(metric_name), _OVERVIEW_CACHE_NS)
    cached = _OVERVIEW_BY_LANGUAGE_CACHE.get(cache_key)
    if cached and int(cached.get("max_success_batch_id") or 0) == int(max_success_batch_id):
        return jsonify(cached.get("payload") or {}), 200

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.dataset_id)
        .subquery()
    )

    base_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            LlmModel.name.label("model_name"),
            Dataset.dataset_name.label("dataset_name"),
            Dataset.dataset_language_id.label("language_id"),
            Language.language_name.label("language_name"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(Dataset, Dataset.id == ImportBatch.dataset_id)
        .outerjoin(Language, Language.id == Dataset.dataset_language_id)
        .all()
    )

    dataset_info = {}
    model_by_id = {}
    language_by_id = {}
    dataset_ids_by_language = {}
    for r in base_rows:
        if r.dataset_id is None or r.llm_model_id is None:
            continue
        ds_id = int(r.dataset_id)
        m_id = int(r.llm_model_id)
        lang_id = int(r.language_id) if r.language_id is not None else 0
        lang_name = str(r.language_name) if r.language_name is not None else "Unknown"
        dataset_info[ds_id] = {"id": ds_id, "name": str(r.dataset_name), "language_id": lang_id, "language_name": lang_name}
        model_by_id[m_id] = str(r.model_name)
        language_by_id[lang_id] = lang_name
        dataset_ids_by_language.setdefault(lang_id, []).append(ds_id)

    metric_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    values = {}
    for r in metric_rows:
        if r.dataset_id is None or r.llm_model_id is None:
            continue
        values[(int(r.llm_model_id), int(r.dataset_id))] = float(r.metric_value)

    language_items = [{"id": int(lid), "name": language_by_id[lid]} for lid in language_by_id.keys()]
    language_items.sort(key=lambda x: (str(x["name"]).lower(), int(x["id"])))

    model_items = [{"id": int(mid), "name": model_by_id[mid]} for mid in sorted(model_by_id.keys(), key=lambda i: model_by_id[i])]

    radar_series = []
    bar_items = []
    for m in model_items:
        data = []
        s = 0.0
        c = 0
        for lang in language_items:
            ds_ids = dataset_ids_by_language.get(int(lang["id"]), []) or []
            s2 = 0.0
            c2 = 0
            for ds_id in ds_ids:
                v = values.get((int(m["id"]), int(ds_id)))
                if v is None:
                    continue
                s2 += float(v)
                c2 += 1
                s += float(v)
                c += 1
            data.append((s2 / c2) if c2 else None)
        overall = (s / c) if c else None
        radar_series.append({"model_id": m["id"], "model_name": m["name"], "data": data})
        bar_items.append({"model_id": m["id"], "model_name": m["name"], "value": overall})

    bar_items_sorted = sorted([x for x in bar_items if x["value"] is not None], key=lambda x: x["value"], reverse=True)

    payload = {
        "leaderboard_id": lb_id,
        "metric_name": metric_name,
        "data_version": int(max_success_batch_id),
        "languages": language_items,
        "radar": {
            "labels": [x["name"] for x in language_items],
            "series": radar_series,
        },
        "bar": {
            "items": bar_items_sorted,
        },
    }

    if len(_OVERVIEW_BY_LANGUAGE_CACHE) >= 64:
        _OVERVIEW_BY_LANGUAGE_CACHE.clear()
    _OVERVIEW_BY_LANGUAGE_CACHE[cache_key] = {
        "max_success_batch_id": int(max_success_batch_id),
        "payload": payload,
    }
    return jsonify(payload), 200


@leaderboards_bp.route('/<int:lb_id>/export/overview_by_language/radar.csv', methods=['GET'])
@login_required
def export_overview_by_language_radar_csv(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or 'avg'
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.dataset_id)
        .subquery()
    )

    base_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            LlmModel.name.label("model_name"),
            Dataset.dataset_name.label("dataset_name"),
            Dataset.dataset_language_id.label("language_id"),
            Language.language_name.label("language_name"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(Dataset, Dataset.id == ImportBatch.dataset_id)
        .outerjoin(Language, Language.id == Dataset.dataset_language_id)
        .all()
    )

    model_by_id = {}
    language_by_id = {}
    dataset_ids_by_language = {}
    for r in base_rows:
        if r.dataset_id is None or r.llm_model_id is None:
            continue
        ds_id = int(r.dataset_id)
        m_id = int(r.llm_model_id)
        lang_id = int(r.language_id) if r.language_id is not None else 0
        lang_name = str(r.language_name) if r.language_name is not None else "Unknown"
        model_by_id[m_id] = str(r.model_name)
        language_by_id[lang_id] = lang_name
        dataset_ids_by_language.setdefault(lang_id, set()).add(ds_id)

    metric_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    values = {}
    for r in metric_rows:
        if r.dataset_id is None or r.llm_model_id is None:
            continue
        values[(int(r.llm_model_id), int(r.dataset_id))] = float(r.metric_value)

    language_items = [{"id": int(lid), "name": language_by_id[lid]} for lid in language_by_id.keys()]
    language_items.sort(key=lambda x: (str(x["name"]).lower(), int(x["id"])))
    model_items = [{"id": int(mid), "name": model_by_id[mid]} for mid in sorted(model_by_id.keys(), key=lambda i: model_by_id[i])]

    header = ["model_name"] + [x["name"] for x in language_items] + ["overall"]
    out_rows = []
    for m in model_items:
        row = [m["name"]]
        s = 0.0
        c = 0
        for lang in language_items:
            ds_ids = list(dataset_ids_by_language.get(int(lang["id"]), set()) or set())
            s2 = 0.0
            c2 = 0
            for ds_id in ds_ids:
                v = values.get((int(m["id"]), int(ds_id)))
                if v is None:
                    continue
                s2 += float(v)
                c2 += 1
                s += float(v)
                c += 1
            row.append((s2 / c2) if c2 else None)
        row.append((s / c) if c else None)
        out_rows.append(row)

    filename = f"{lb.name}_overview_by_language_radar_{metric_name}.csv"
    return _csv_response(filename, header, out_rows)


@leaderboards_bp.route('/<int:lb_id>/export/overview_by_language/bar.csv', methods=['GET'])
@login_required
def export_overview_by_language_bar_csv(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or 'avg'
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.dataset_id)
        .subquery()
    )

    base_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            LlmModel.name.label("model_name"),
            Dataset.dataset_language_id.label("language_id"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(Dataset, Dataset.id == ImportBatch.dataset_id)
        .all()
    )

    model_by_id = {}
    dataset_ids_by_model = {}
    for r in base_rows:
        if r.llm_model_id is None or r.dataset_id is None:
            continue
        mid = int(r.llm_model_id)
        model_by_id[mid] = str(r.model_name)
        dataset_ids_by_model.setdefault(mid, set()).add(int(r.dataset_id))

    metric_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ImportBatch.dataset_id,
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    values = {}
    for r in metric_rows:
        if r.dataset_id is None or r.llm_model_id is None:
            continue
        values[(int(r.llm_model_id), int(r.dataset_id))] = float(r.metric_value)

    items = []
    for mid, name in model_by_id.items():
        ds_ids = dataset_ids_by_model.get(mid) or set()
        s = 0.0
        c = 0
        for ds_id in ds_ids:
            v = values.get((mid, int(ds_id)))
            if v is None:
                continue
            s += float(v)
            c += 1
        overall = (s / c) if c else None
        if overall is None:
            continue
        items.append({"model_name": name, "value": overall})
    items.sort(key=lambda x: float(x.get("value") or 0.0), reverse=True)

    header = ["rank", "model_name", "value", "metric_name"]
    out_rows = []
    for idx, it in enumerate(items, start=1):
        out_rows.append([idx, it.get("model_name"), it.get("value"), metric_name])

    filename = f"{lb.name}_overview_by_language_bar_{metric_name}.csv"
    return _csv_response(filename, header, out_rows)


@leaderboards_bp.route('/<int:lb_id>/overview_by_task_type', methods=['GET'])
@login_required
def get_overview_by_task_type(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or 'avg'
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    max_success_batch_id = (
        db.session.query(func.max(ImportBatch.id))
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
        )
        .scalar()
    ) or 0

    cache_key = (int(lb_id), str(metric_name), _OVERVIEW_CACHE_NS)
    cached = _OVERVIEW_BY_TASK_TYPE_CACHE.get(cache_key)
    if cached and int(cached.get("max_success_batch_id") or 0) == int(max_success_batch_id):
        return jsonify(cached.get("payload") or {}), 200

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.task_id.label("task_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.task_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.task_id, ImportBatch.dataset_id)
        .subquery()
    )

    rows = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            TaskType.id.label("task_type_id"),
            TaskType.task_name.label("task_type_name"),
            LlmModel.name.label("model_name"),
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(Task, Task.id == ImportBatch.task_id)
        .join(TaskType, TaskType.id == Task.task_type_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    type_name_by_id = {}
    model_by_id = {}
    agg = {}
    for r in rows:
        if r.llm_model_id is None or r.task_type_id is None:
            continue
        mid = int(r.llm_model_id)
        tid = int(r.task_type_id)
        type_name_by_id[tid] = str(r.task_type_name)
        model_by_id[mid] = str(r.model_name)
        key = (mid, tid)
        if key not in agg:
            agg[key] = {"s": 0.0, "c": 0}
        agg[key]["s"] += float(r.metric_value)
        agg[key]["c"] += 1

    preferred = ["Classification", "Reasoning", "Generation", "Coding", "None"]
    preferred_rank = {name: idx for idx, name in enumerate(preferred)}

    task_type_items = [{"id": int(tid), "name": type_name_by_id[tid]} for tid in type_name_by_id.keys()]
    task_type_items.sort(key=lambda x: (preferred_rank.get(str(x["name"]), 10_000), str(x["name"]).lower(), int(x["id"])))

    model_items = [{"id": int(mid), "name": model_by_id[mid]} for mid in sorted(model_by_id.keys(), key=lambda i: model_by_id[i])]

    radar_series = []
    bar_items = []
    for m in model_items:
        data = []
        s = 0.0
        c = 0
        for tt in task_type_items:
            a = agg.get((int(m["id"]), int(tt["id"])))
            if not a or not a["c"]:
                data.append(None)
            else:
                v = float(a["s"]) / float(a["c"])
                data.append(v)
                s += float(a["s"])
                c += int(a["c"])
        overall = (s / c) if c else None
        radar_series.append({"model_id": m["id"], "model_name": m["name"], "data": data})
        bar_items.append({"model_id": m["id"], "model_name": m["name"], "value": overall})

    bar_items_sorted = sorted([x for x in bar_items if x["value"] is not None], key=lambda x: x["value"], reverse=True)

    payload = {
        "leaderboard_id": lb_id,
        "metric_name": metric_name,
        "data_version": int(max_success_batch_id),
        "task_types": task_type_items,
        "radar": {
            "labels": [x["name"] for x in task_type_items],
            "series": radar_series,
        },
        "bar": {
            "items": bar_items_sorted,
        },
    }

    if len(_OVERVIEW_BY_TASK_TYPE_CACHE) >= 64:
        _OVERVIEW_BY_TASK_TYPE_CACHE.clear()
    _OVERVIEW_BY_TASK_TYPE_CACHE[cache_key] = {
        "max_success_batch_id": int(max_success_batch_id),
        "payload": payload,
    }

    return jsonify(payload), 200


@leaderboards_bp.route('/<int:lb_id>/export/overview_by_task_type/radar.csv', methods=['GET'])
@login_required
def export_overview_by_task_type_radar_csv(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or 'avg'
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.task_id.label("task_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.task_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.task_id, ImportBatch.dataset_id)
        .subquery()
    )

    rows = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            TaskType.id.label("task_type_id"),
            TaskType.task_name.label("task_type_name"),
            LlmModel.name.label("model_name"),
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(Task, Task.id == ImportBatch.task_id)
        .join(TaskType, TaskType.id == Task.task_type_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    type_name_by_id = {}
    model_by_id = {}
    agg = {}
    for r in rows:
        if r.llm_model_id is None or r.task_type_id is None:
            continue
        mid = int(r.llm_model_id)
        tid = int(r.task_type_id)
        type_name_by_id[tid] = str(r.task_type_name)
        model_by_id[mid] = str(r.model_name)
        key = (mid, tid)
        if key not in agg:
            agg[key] = {"s": 0.0, "c": 0}
        agg[key]["s"] += float(r.metric_value)
        agg[key]["c"] += 1

    preferred = ["Classification", "Reasoning", "Generation", "Coding", "None"]
    preferred_rank = {name: idx for idx, name in enumerate(preferred)}
    task_type_items = [{"id": int(tid), "name": type_name_by_id[tid]} for tid in type_name_by_id.keys()]
    task_type_items.sort(key=lambda x: (preferred_rank.get(str(x["name"]), 10_000), str(x["name"]).lower(), int(x["id"])))
    model_items = [{"id": int(mid), "name": model_by_id[mid]} for mid in sorted(model_by_id.keys(), key=lambda i: model_by_id[i])]

    header = ["model_name"] + [x["name"] for x in task_type_items] + ["overall"]
    out_rows = []
    for m in model_items:
        row = [m["name"]]
        s = 0.0
        c = 0
        for tt in task_type_items:
            a = agg.get((int(m["id"]), int(tt["id"])))
            if not a or not a["c"]:
                row.append(None)
            else:
                v = float(a["s"]) / float(a["c"])
                row.append(v)
                s += float(a["s"])
                c += int(a["c"])
        row.append((s / c) if c else None)
        out_rows.append(row)

    filename = f"{lb.name}_overview_by_task_type_radar_{metric_name}.csv"
    return _csv_response(filename, header, out_rows)


@leaderboards_bp.route('/<int:lb_id>/export/overview_by_task_type/bar.csv', methods=['GET'])
@login_required
def export_overview_by_task_type_bar_csv(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or 'avg'
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.task_id.label("task_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.task_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.task_id, ImportBatch.dataset_id)
        .subquery()
    )

    rows = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            LlmModel.name.label("model_name"),
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    model_by_id = {}
    agg = {}
    for r in rows:
        if r.llm_model_id is None:
            continue
        mid = int(r.llm_model_id)
        model_by_id[mid] = str(r.model_name)
        if mid not in agg:
            agg[mid] = {"s": 0.0, "c": 0}
        agg[mid]["s"] += float(r.metric_value)
        agg[mid]["c"] += 1

    items = []
    for mid, name in model_by_id.items():
        a = agg.get(mid)
        if not a or not a["c"]:
            continue
        items.append({"model_name": name, "value": float(a["s"]) / float(a["c"])})
    items.sort(key=lambda x: float(x.get("value") or 0.0), reverse=True)

    header = ["rank", "model_name", "value", "metric_name"]
    out_rows = []
    for idx, it in enumerate(items, start=1):
        out_rows.append([idx, it.get("model_name"), it.get("value"), metric_name])

    filename = f"{lb.name}_overview_by_task_type_bar_{metric_name}.csv"
    return _csv_response(filename, header, out_rows)


@leaderboards_bp.route('/<int:lb_id>/export/rankings.csv', methods=['GET'])
@login_required
def export_rankings_csv(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    task_id = request.args.get('task_id', type=int)
    dataset_id = request.args.get('dataset_id', type=int)
    raw_metric_name = request.args.get('metric_name') or "avg"

    if not task_id:
        return jsonify({'message': 'task_id is required.'}), 400
    if not dataset_id:
        return jsonify({'message': 'dataset_id is required.'}), 400

    task = Task.query.get(int(task_id))
    if not task:
        return jsonify({'message': 'Task not found.'}), 400
    dataset = Dataset.query.get(int(dataset_id))
    if not dataset:
        return jsonify({'message': 'Dataset not found.'}), 400

    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.task_id == task.id,
            ImportBatch.dataset_id == dataset.id,
            ImportBatch.status == "success",
        )
        .group_by(ImportBatch.llm_model_id)
        .subquery()
    )

    rows = (
        db.session.query(
            LlmModel.name.label("model_name"),
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ModelResult.batch_id == latest_batch_subq.c.max_batch_id)
        .join(ImportBatch, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .order_by(ModelResult.metric_value.desc())
        .all()
    )

    header = ["rank", "model_name", "value", "metric_name", "task_id", "task_name", "dataset_id", "dataset_name"]
    out_rows = []
    for idx, r in enumerate(rows, start=1):
        out_rows.append([idx, str(r.model_name), float(r.metric_value), metric_name, int(task.id), str(task.task_name), int(dataset.id), str(dataset.dataset_name)])

    filename = f"{lb.name}_rankings_{task.task_name}_{dataset.dataset_name}_{metric_name}.csv"
    return _csv_response(filename, header, out_rows)


@leaderboards_bp.route('/<int:lb_id>/datasets/<int:dataset_id>/metrics', methods=['GET'])
@login_required
def get_leaderboard_dataset_metrics(lb_id, dataset_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.dataset_id == dataset_id,
        )
        .group_by(ImportBatch.llm_model_id)
        .subquery()
    )

    rows = (
        db.session.query(Metric.metric_name)
        .select_from(ModelResult)
        .join(latest_batch_subq, ModelResult.batch_id == latest_batch_subq.c.max_batch_id)
        .join(Metric, Metric.id == ModelResult.metric_id)
        .filter(Metric.metric_name.isnot(None))
        .distinct()
        .all()
    )
    names = []
    seen = set()
    for (n,) in rows:
        s = str(n).strip()
        if not s:
            continue
        if s in seen:
            continue
        names.append(s)
        seen.add(s)

    if "avg" not in seen:
        names = ["avg"] + sorted(names, key=lambda x: x.lower())
    else:
        rest = [x for x in names if x != "avg"]
        names = ["avg"] + sorted(rest, key=lambda x: x.lower())

    ds = Dataset.query.get(dataset_id)
    return jsonify({
        "leaderboard_id": lb_id,
        "dataset_id": dataset_id,
        "dataset_name": (ds.dataset_name if ds else None),
        "metrics": names,
    }), 200


@leaderboards_bp.route('/<int:lb_id>/bar_by_dataset', methods=['GET'])
@login_required
def get_bar_by_dataset(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    dataset_id = request.args.get('dataset_id', type=int)
    raw_metric_name = request.args.get('metric_name') or 'avg'
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")
    if not dataset_id:
        return jsonify({'message': 'dataset_id is required.'}), 400

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.dataset_id == dataset_id,
        )
        .group_by(ImportBatch.llm_model_id)
        .subquery()
    )

    model_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            LlmModel.name.label("model_name"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .all()
    )
    model_by_id = {int(r.llm_model_id): str(r.model_name) for r in model_rows if r.llm_model_id is not None}

    value_rows = (
        db.session.query(
            ImportBatch.llm_model_id,
            ModelResult.metric_value.label("metric_value"),
        )
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )
    values = {int(r.llm_model_id): float(r.metric_value) for r in value_rows if r.llm_model_id is not None}

    items = []
    for mid, mname in sorted(model_by_id.items(), key=lambda kv: kv[1]):
        items.append({
            "model_id": mid,
            "model_name": mname,
            "value": values.get(mid),
        })

    ds = Dataset.query.get(dataset_id)
    return jsonify({
        "leaderboard_id": lb_id,
        "dataset_id": dataset_id,
        "dataset_name": (ds.dataset_name if ds else None),
        "metric_name": metric_name,
        "items": items,
    }), 200


CLASSIFICATION_FIELDS = ['doc_id', 'prompt_0', 'logit_0', 'truth', 'acc', 'missing', 'f1', 'macro_f1', 'mcc']
GENERATION_FIELDS = ['doc_id', 'prompt_0', 'logit_0', 'truth', 'rouge1', 'rouge2', 'rougeL', 'bert_score_f1', 'bart_score']
SEA_EXCLUDED_MODELS = {'deepseek', 'deepseek-v3', 'gpt-4o', 'gpt-4o-mini'}


def _detect_json_task_type(data_item):
    if not isinstance(data_item, dict):
        return None
    if 'acc' in data_item:
        return 'classification'
    if 'rouge1' in data_item:
        return 'generation'
    return None


def _build_output_row(item, output_fields, resource_type=None):
    row = {}
    for key in output_fields:
        if key in item:
            row[key] = item.get(key)
    if str(resource_type).lower() == 'sea':
        for key, value in item.items():
            if key not in row:
                row[key] = value
    return row


@leaderboards_bp.route('/<int:lb_id>/json_records', methods=['GET'])
@login_required
def query_json_records_for_selection(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    task_id = request.args.get('task_id', type=int)
    dataset_id = request.args.get('dataset_id', type=int)
    llm_model_id = request.args.get('llm_model_id', type=int)
    query_field = request.args.get('query_field') or 'prompt_0'
    query_text = request.args.get('query_text')
    limit = request.args.get('limit', type=int) or 50
    if limit < 0:
        limit = 0

    if not task_id or not dataset_id or not llm_model_id:
        return jsonify({'message': 'task_id, dataset_id, llm_model_id are required.'}), 400

    llm_model = LlmModel.query.get(int(llm_model_id))
    if not llm_model:
        return jsonify({'message': 'llm model not found.'}), 404
    if llm_model.name and llm_model.name.strip().lower() in SEA_EXCLUDED_MODELS:
        return jsonify({
            "leaderboard_id": lb_id,
            "batch_id": None,
            "count": 0,
            "records": [],
            "message": "This model is excluded from sample-level JSON query.",
        }), 200

    batch = (
        ImportBatch.query.filter_by(
            leaderboard_id=lb_id,
            task_id=task_id,
            dataset_id=dataset_id,
            llm_model_id=llm_model_id,
            status="success",
        )
        .filter(ImportBatch.local_json_path.isnot(None))
        .order_by(ImportBatch.id.desc())
        .first()
    )

    if not batch:
        return jsonify({
            "leaderboard_id": lb_id,
            "batch_id": None,
            "count": 0,
            "records": [],
            "message": "No JSON imported for this selection.",
        }), 200

    resource_type = None
    local_path = batch.local_json_path or ''
    if '\\SEA\\' in str(local_path) or '/SEA/' in str(local_path):
        resource_type = 'SEA'
    elif '\\Mainstream\\' in str(local_path) or '/Mainstream/' in str(local_path):
        resource_type = 'Mainstream'

    q = Sample.query.filter_by(batch_id=batch.id)
    if query_text is not None and str(query_text) != '':
        t = str(query_text)
        if query_field == 'prompt_0':
            q = q.filter(Sample.prompt_0.contains(t))
        elif query_field == 'truth':
            q = q.filter(Sample.truth.contains(t))
        elif query_field == 'doc_id':
            q = q.filter(Sample.doc_id.contains(t))

    if limit > 0:
        q = q.order_by(Sample.id.asc()).limit(limit * 3)
    else:
        q = q.order_by(Sample.id.asc())

    samples = q.all()

    task_type = None
    for s in samples:
        if s.raw_json and isinstance(s.raw_json, dict):
            task_type = _detect_json_task_type(s.raw_json)
            if task_type:
                break

    output_fields = GENERATION_FIELDS if task_type == 'generation' else CLASSIFICATION_FIELDS

    rows = []
    needle = None
    if query_text is not None and str(query_text) != '':
        needle = str(query_text)

    for s in samples:
        item = s.raw_json if isinstance(s.raw_json, dict) else {}
        if query_field and query_field not in ('prompt_0', 'truth', 'doc_id'):
            if needle is not None:
                if needle not in str(item.get(query_field, '')):
                    continue
        row = _build_output_row(item, output_fields, resource_type=resource_type)
        if not row.get('doc_id'):
            row['doc_id'] = s.doc_id
        if 'prompt_0' not in row and s.prompt_0 is not None:
            row['prompt_0'] = s.prompt_0
        if 'logit_0' not in row and s.logit_0 is not None:
            row['logit_0'] = s.logit_0
        if 'truth' not in row and s.truth is not None:
            row['truth'] = s.truth
        rows.append(row)
        if limit > 0 and len(rows) >= limit:
            break

    return jsonify({
        "leaderboard_id": lb_id,
        "batch_id": int(batch.id),
        "batch_no": batch.batch_no,
        "task_id": int(task_id),
        "dataset_id": int(dataset_id),
        "llm_model_id": int(llm_model_id),
        "local_json_path": batch.local_json_path,
        "task_type": task_type or "classification",
        "output_fields": output_fields,
        "count": len(rows),
        "records": rows,
    }), 200


@leaderboards_bp.route('/<int:lb_id>/json_prompt_examples', methods=['GET'])
@login_required
def get_leaderboard_json_prompt_examples(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    dataset_id = request.args.get('dataset_id', type=int)
    dataset_name = request.args.get('dataset_name') or ''
    query_field = request.args.get('query_field') or 'prompt_0'
    limit = request.args.get('limit', type=int) or 20
    per_model_limit = request.args.get('per_model_limit', type=int) or 5
    if limit < 0:
        limit = 0
    if per_model_limit < 0:
        per_model_limit = 0

    ds = None
    if dataset_id is not None:
        ds = Dataset.query.get(int(dataset_id))
    if not ds and dataset_name:
        ds = Dataset.query.filter_by(dataset_name=str(dataset_name).strip()).first()
    if not ds:
        return jsonify({"dataset_name": dataset_name, "prompts": []}), 200

    bq = (
        ImportBatch.query.filter(
            or_(ImportBatch.leaderboard_id == int(lb_id), ImportBatch.leaderboard_id.is_(None)),
            ImportBatch.dataset_id == int(ds.id),
            ImportBatch.status == 'success',
        )
        .filter(ImportBatch.local_json_path.isnot(None))
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .order_by(LlmModel.name.asc(), ImportBatch.id.desc())
    )
    batches = bq.all()

    prompts = []
    seen = set()
    used_model_ids = set()
    for b in batches:
        if b.llm_model_id is None:
            continue
        if b.llm_model_id in used_model_ids:
            continue
        used_model_ids.add(b.llm_model_id)
        if not b.local_json_path or not os.path.exists(b.local_json_path):
            continue
        try:
            with open(b.local_json_path, 'r', encoding='utf-8', errors='ignore') as f:
                obj = json.load(f)
        except Exception:
            continue
        if not isinstance(obj, list):
            continue

        collected = 0
        for item in obj:
            if not isinstance(item, dict):
                continue
            value = item.get(query_field)
            if value is None:
                continue
            text = str(value).strip()
            if not text or text in seen:
                continue
            seen.add(text)
            prompts.append(text)
            collected += 1

            if per_model_limit > 0 and collected >= per_model_limit:
                break
            if limit > 0 and len(prompts) >= limit:
                return jsonify({"dataset_name": ds.dataset_name, "prompts": prompts}), 200

    return jsonify({"dataset_name": ds.dataset_name, "prompts": prompts}), 200


@leaderboards_bp.route('/<int:lb_id>/json_compare', methods=['GET'])
@login_required
def compare_leaderboard_by_prompt(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    dataset_id = request.args.get('dataset_id', type=int)
    dataset_name = request.args.get('dataset_name') or ''
    query_field = request.args.get('query_field') or 'prompt_0'
    query_text = request.args.get('query_text')
    limit_models = request.args.get('limit_models', type=int) or 0
    if limit_models < 0:
        limit_models = 0

    ds = None
    if dataset_id is not None:
        ds = Dataset.query.get(int(dataset_id))
    if not ds and dataset_name:
        ds = Dataset.query.filter_by(dataset_name=str(dataset_name).strip()).first()
    if not ds:
        return jsonify({
            "dataset_name": dataset_name,
            "columns": ["model_name"],
            "rows": [],
        }), 200

    q = (
        ImportBatch.query.filter(
            or_(ImportBatch.leaderboard_id == int(lb_id), ImportBatch.leaderboard_id.is_(None)),
            ImportBatch.dataset_id == int(ds.id),
            ImportBatch.status == 'success',
        )
        .filter(ImportBatch.local_json_path.isnot(None))
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .order_by(LlmModel.name.asc(), ImportBatch.id.desc())
    )

    batches = q.all()
    by_model = {}
    for b in batches:
        if b.llm_model_id is None:
            continue
        if b.llm_model_id in by_model:
            continue
        by_model[b.llm_model_id] = b

    models = [by_model[k] for k in sorted(by_model.keys(), key=lambda mid: (by_model[mid].llm_model.name if by_model[mid].llm_model else ""))]
    if limit_models > 0:
        models = models[:limit_models]

    needle = None
    if query_text is not None and str(query_text) != '':
        needle = str(query_text)

    rows = []
    extra_keys = set()
    output_fields = None

    for b in models:
        model_name = b.llm_model.name if b.llm_model else ''
        local_path = b.local_json_path or ''
        resource_type = None
        if '\\SEA\\' in str(local_path) or '/SEA/' in str(local_path):
            resource_type = 'SEA'
        elif '\\Mainstream\\' in str(local_path) or '/Mainstream/' in str(local_path):
            resource_type = 'Mainstream'

        matched_item = None
        data = None
        if local_path and os.path.exists(local_path):
            try:
                with open(local_path, 'r', encoding='utf-8', errors='ignore') as f:
                    data = json.load(f)
            except Exception:
                data = None

        if isinstance(data, list):
            for item in data:
                if not isinstance(item, dict):
                    continue
                if needle is None:
                    matched_item = item
                    break
                value = item.get(query_field)
                if value is None:
                    continue
                if needle in str(value):
                    matched_item = item
                    break

        if output_fields is None:
            task_type = _detect_json_task_type(matched_item) if matched_item is not None else None
            output_fields = GENERATION_FIELDS if task_type == 'generation' else CLASSIFICATION_FIELDS

        if matched_item is None:
            rows.append({"model_name": model_name, "matched": False})
            continue

        row = {"model_name": model_name, "matched": True}
        row.update(_build_output_row(matched_item, output_fields, resource_type=resource_type))
        for k in matched_item.keys():
            if k not in output_fields:
                extra_keys.add(k)
        rows.append(row)

    if output_fields is None:
        output_fields = CLASSIFICATION_FIELDS

    columns = ["model_name", "matched"] + list(output_fields)
    extras_sorted = sorted([k for k in extra_keys if k and k not in columns], key=lambda x: str(x))
    columns.extend(extras_sorted)
    return jsonify({
        "leaderboard_id": int(lb_id),
        "dataset_id": int(ds.id),
        "dataset_name": ds.dataset_name,
        "columns": columns,
        "rows": rows,
    }), 200


@leaderboards_bp.route('/<int:lb_id>/model_summary', methods=['GET'])
@login_required
def get_leaderboard_model_summary(lb_id):
    lb = Leaderboard.query.get(lb_id)
    if not lb:
        return jsonify({'message': 'Leaderboard not found.'}), 404
    if lb.creator_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    raw_metric_name = request.args.get('metric_name') or "avg"
    metric_name = ImportService.normalize_metric_name(raw_metric_name, "")
    metric_candidates = ImportService.metric_query_candidates(metric_name, "")

    latest_batch_subq = (
        db.session.query(
            ImportBatch.llm_model_id.label("llm_model_id"),
            ImportBatch.task_id.label("task_id"),
            ImportBatch.dataset_id.label("dataset_id"),
            func.max(ImportBatch.id).label("max_batch_id"),
        )
        .filter(
            ImportBatch.leaderboard_id == lb_id,
            ImportBatch.status == "success",
            ImportBatch.llm_model_id.isnot(None),
            ImportBatch.task_id.isnot(None),
            ImportBatch.dataset_id.isnot(None),
        )
        .group_by(ImportBatch.llm_model_id, ImportBatch.task_id, ImportBatch.dataset_id)
        .subquery()
    )

    cols = [
        ImportBatch.llm_model_id.label("llm_model_id"),
        LlmModel.name.label("model_name"),
        LlmModel.params.label("params"),
        LlmModel.release_date.label("release_date"),
        LlmModel.cost_description.label("cost_description"),
        LlmModel.object_oriented.label("object_oriented"),
        ImportBatch.task_id.label("task_id"),
        ImportBatch.dataset_id.label("dataset_id"),
        ModelResult.metric_value.label("metric_value"),
    ]
    if hasattr(LlmModel, "is_open_source"):
        cols.insert(6, LlmModel.is_open_source.label("is_open_source"))

    rows = (
        db.session.query(*cols)
        .join(latest_batch_subq, ImportBatch.id == latest_batch_subq.c.max_batch_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .join(Metric, (Metric.id == ModelResult.metric_id) & (Metric.metric_name.in_(metric_candidates)))
        .all()
    )

    by_model = {}
    for r in rows:
        mid = int(r.llm_model_id) if r.llm_model_id is not None else None
        if mid is None:
            continue
        info = by_model.get(mid)
        if not info:
            is_open_source = None
            try:
                is_open_source = getattr(r, "is_open_source")
            except Exception:
                is_open_source = None
            info = {
                "model_id": mid,
                "model_name": str(r.model_name or ""),
                "params": r.params,
                "release_date": (r.release_date.isoformat() if r.release_date else None),
                "cost_description": r.cost_description,
                "object_oriented": r.object_oriented,
                "is_open_source": (bool(is_open_source) if is_open_source is not None else None),
                "values": [],
                "task_ids": set(),
                "dataset_ids": set(),
            }
            by_model[mid] = info
        try:
            if r.metric_value is not None:
                info["values"].append(float(r.metric_value))
        except Exception:
            pass
        if r.task_id is not None:
            info["task_ids"].add(int(r.task_id))
        if r.dataset_id is not None:
            info["dataset_ids"].add(int(r.dataset_id))

    out = []
    for mid, info in by_model.items():
        vals = info["values"]
        avg_value = (sum(vals) / float(len(vals))) if vals else None
        out.append({
            "model_id": mid,
            "model_name": info["model_name"],
            "params": info["params"],
            "is_open_source": info["is_open_source"],
            "release_date": info["release_date"],
            "cost_description": info["cost_description"],
            "object_oriented": info["object_oriented"],
            "overall": avg_value,
            "tasks_count": len(info["task_ids"]),
            "datasets_count": len(info["dataset_ids"]),
            "items_count": len(vals),
        })

    out.sort(key=lambda x: (x["overall"] is None, -(float(x["overall"]) if x["overall"] is not None else 0.0), str(x["model_name"]).lower()))
    for i, row in enumerate(out):
        row["rank"] = i + 1

    return jsonify({
        "leaderboard_id": int(lb_id),
        "metric_name": metric_name,
        "rows": out,
    }), 200
