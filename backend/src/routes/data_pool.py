from flask import Blueprint, jsonify, request, session
from routes.auth import login_required
from models.data_pool_entry import DataPoolEntry
from models.import_batch import ImportBatch
from models.model_result import ModelResult
from models.task import Task
from models.dataset import Dataset
from models.llm_model import LlmModel
from models.metric import Metric
from extensions import db
from sqlalchemy import func


data_pool_bp = Blueprint('data_pool', __name__)


def _query_duplicate_rows(task_id: int, dataset_id: int, llm_model_id: int, owner_user_id=None):
    q = (
        db.session.query(
            DataPoolEntry.id.label('id'),
            DataPoolEntry.owner_user_id.label('owner_user_id'),
            DataPoolEntry.source_kind.label('source_kind'),
            DataPoolEntry.created_at.label('created_at'),
            ImportBatch.id.label('batch_id'),
            ImportBatch.upload_time.label('upload_time'),
            ImportBatch.file_name.label('file_name'),
            ImportBatch.leaderboard_id.label('leaderboard_id'),
            ImportBatch.task_id.label('task_id'),
            ImportBatch.dataset_id.label('dataset_id'),
            ImportBatch.llm_model_id.label('llm_model_id'),
        )
        .join(ImportBatch, ImportBatch.id == DataPoolEntry.batch_id)
        .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
        .filter(
            ImportBatch.task_id == int(task_id),
            ImportBatch.dataset_id == int(dataset_id),
            ImportBatch.llm_model_id == int(llm_model_id),
            ImportBatch.status == 'success',
            ModelResult.is_aggregate == True,
        )
        .distinct()
        .order_by(DataPoolEntry.id.desc())
    )
    if owner_user_id is not None:
        q = q.filter(DataPoolEntry.owner_user_id == int(owner_user_id))
    return q.limit(50).all()


@data_pool_bp.route('/', methods=['GET'])
@login_required
def list_data_pool_entries():
    only_mine = str(request.args.get('only_mine', '')).strip().lower() in ('1', 'true', 'yes', 'y', 'on')
    q = (
        db.session.query(
            DataPoolEntry.id.label('id'),
            DataPoolEntry.owner_user_id.label('owner_user_id'),
            DataPoolEntry.source_kind.label('source_kind'),
            DataPoolEntry.created_at.label('created_at'),
            ImportBatch.id.label('batch_id'),
            ImportBatch.upload_time.label('upload_time'),
            ImportBatch.file_name.label('file_name'),
            ImportBatch.local_results_path.label('local_results_path'),
            ImportBatch.local_json_path.label('local_json_path'),
            ImportBatch.task_id.label('task_id'),
            ImportBatch.dataset_id.label('dataset_id'),
            ImportBatch.llm_model_id.label('llm_model_id'),
            Task.task_name.label('task_name'),
            Dataset.dataset_name.label('dataset_name'),
            LlmModel.name.label('llm_model_name'),
        )
        .join(ImportBatch, ImportBatch.id == DataPoolEntry.batch_id)
        .join(Task, Task.id == ImportBatch.task_id)
        .join(Dataset, Dataset.id == ImportBatch.dataset_id)
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
    )

    if only_mine and session.get('role') != 'admin':
        q = q.filter(DataPoolEntry.owner_user_id == session.get('user_id'))

    rows = q.order_by(DataPoolEntry.id.desc()).limit(500).all()

    out = []
    for r in rows:
        out.append({
            "id": r.id,
            "owner_user_id": r.owner_user_id,
            "source_kind": r.source_kind,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "batch_id": r.batch_id,
            "upload_time": r.upload_time.isoformat() if r.upload_time else None,
            "file_name": r.file_name,
            "local_results_path": r.local_results_path,
            "local_json_path": r.local_json_path,
            "task_id": r.task_id,
            "task_name": r.task_name,
            "dataset_id": r.dataset_id,
            "dataset_name": r.dataset_name,
            "llm_model_id": r.llm_model_id,
            "llm_model_name": r.llm_model_name,
        })

    return jsonify({"count": len(out), "entries": out}), 200


@data_pool_bp.route('/<int:entry_id>/metrics', methods=['GET'])
@login_required
def get_entry_metrics(entry_id):
    entry = DataPoolEntry.query.get(entry_id)
    if not entry:
        return jsonify({"message": "Data pool entry not found."}), 404
    if session.get('role') != 'admin' and entry.owner_user_id != session.get('user_id'):
        return jsonify({"message": "Permission denied."}), 403

    rows = (
        db.session.query(Metric.metric_name, ModelResult.metric_value, LlmModel.name.label("model_name"))
        .filter(ModelResult.batch_id == entry.batch_id, ModelResult.is_aggregate == True)
        .join(Metric, Metric.id == ModelResult.metric_id)
        .join(LlmModel, LlmModel.id == ModelResult.model_id)
        .order_by(Metric.metric_name.asc())
        .all()
    )
    metrics = []
    for r in rows:
        metrics.append({
            "metric_name": r.metric_name,
            "metric_value": float(r.metric_value),
            "model_name": r.model_name,
        })
    message = None
    if not metrics:
        message = "No aggregate metrics found for this data pool entry."
    return jsonify({"entry_id": entry_id, "batch_id": entry.batch_id, "count": len(metrics), "metrics": metrics, "message": message}), 200


@data_pool_bp.route('/duplicates', methods=['GET'])
@login_required
def find_duplicates():
    task_id = request.args.get('task_id')
    dataset_id = request.args.get('dataset_id')
    llm_model_id = request.args.get('llm_model_id')

    if not task_id or not dataset_id or not llm_model_id:
        return jsonify({'message': 'task_id, dataset_id, llm_model_id are required.'}), 400

    owner_filter = None if session.get('role') == 'admin' else int(session.get('user_id'))
    rows = _query_duplicate_rows(int(task_id), int(dataset_id), int(llm_model_id), owner_filter)

    # Auto-backfill data_pool_entries for historical successful batches
    # so UI auto-match can still work for old data.
    if not rows:
        missing_batches = (
            db.session.query(ImportBatch)
            .join(ModelResult, ModelResult.batch_id == ImportBatch.id)
            .filter(
                ImportBatch.task_id == int(task_id),
                ImportBatch.dataset_id == int(dataset_id),
                ImportBatch.llm_model_id == int(llm_model_id),
                ImportBatch.status == 'success',
                ModelResult.is_aggregate == True,
            )
            .distinct()
            .all()
        )
        user_id = int(session.get('user_id'))
        created = False
        for b in missing_batches:
            exists = DataPoolEntry.query.filter_by(batch_id=int(b.id)).first()
            if exists:
                continue
            entry = DataPoolEntry(
                batch_id=int(b.id),
                owner_user_id=user_id,
                source_kind='manual',
            )
            db.session.add(entry)
            created = True
        if created:
            db.session.commit()
            rows = _query_duplicate_rows(int(task_id), int(dataset_id), int(llm_model_id), owner_filter)

    out = []
    for r in rows:
        out.append({
            "id": r.id,
            "owner_user_id": r.owner_user_id,
            "source_kind": r.source_kind,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "batch_id": r.batch_id,
            "upload_time": r.upload_time.isoformat() if r.upload_time else None,
            "file_name": r.file_name,
            "leaderboard_id": r.leaderboard_id,
            "task_id": r.task_id,
            "dataset_id": r.dataset_id,
            "llm_model_id": r.llm_model_id,
        })

    return jsonify({"count": len(out), "entries": out}), 200


@data_pool_bp.route('/<int:entry_id>', methods=['DELETE'])
@login_required
def delete_data_pool_entry(entry_id):
    entry = DataPoolEntry.query.get(entry_id)
    if not entry:
        return jsonify({"message": "Data pool entry not found."}), 404
    if session.get('role') != 'admin' and entry.owner_user_id != session.get('user_id'):
        return jsonify({"message": "Permission denied."}), 403

    batch = ImportBatch.query.get(entry.batch_id)
    if batch:
        db.session.delete(batch)
    else:
        db.session.delete(entry)
    db.session.commit()
    return jsonify({"message": "Deleted successfully.", "entry_id": entry_id}), 200
