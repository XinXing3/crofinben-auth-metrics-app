from flask import Blueprint, request, jsonify, session
from extensions import db
from routes.auth import login_required
from services.import_service import ImportService
from models.import_batch import ImportBatch
from models.dataset import Dataset
from models.llm_model import LlmModel
from models.model_result import ModelResult
from sqlalchemy import func
import os
import json
import hashlib
from pathlib import Path
from datetime import datetime

json_library_bp = Blueprint('json_library', __name__)

CLASSIFICATION_FIELDS = ['doc_id', 'prompt_0', 'logit_0', 'truth', 'acc', 'missing', 'f1', 'macro_f1', 'mcc']
GENERATION_FIELDS = ['doc_id', 'prompt_0', 'logit_0', 'truth', 'rouge1', 'rouge2', 'rougeL', 'bert_score_f1', 'bart_score']
SEA_EXCLUDED_MODELS = {'deepseek', 'deepseek-v3', 'gpt-4o', 'gpt-4o-mini'}


def _detect_task_type(data_item):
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


def _get_results_dir():
    return Path(__file__).resolve().parents[3] / 'Results_json'


def _infer_resource_type_from_path(local_json_path):
    p = '' if local_json_path is None else str(local_json_path)
    if '\\SEA\\' in p or '/SEA/' in p:
        return 'SEA'
    return 'Mainstream'


@json_library_bp.route('/import_all', methods=['POST'])
@login_required
def import_all_json_files():
    data = request.get_json(silent=True) or {}
    dry_run = bool(data.get('dry_run', False))
    limit_files = data.get('limit_files')
    try:
        limit_files = int(limit_files) if limit_files is not None else None
    except Exception:
        limit_files = None
    if limit_files is not None and limit_files <= 0:
        limit_files = None

    root_dir = data.get('root_dir')
    if root_dir and str(root_dir).strip():
        base_dir = Path(str(root_dir).strip())
    else:
        base_dir = _get_results_dir()

    if not base_dir.exists() or not base_dir.is_dir():
        return jsonify({'message': 'Results_json directory not found.'}), 400

    processed = 0
    imported = 0
    skipped = 0
    failed = []

    uploader = str(session.get('user_id'))

    resource_dirs = [p for p in base_dir.iterdir() if p.is_dir()]
    for resource_dir in sorted(resource_dirs, key=lambda p: p.name.lower()):
        resource_type = resource_dir.name
        for model_dir in sorted(resource_dir.iterdir(), key=lambda p: p.name.lower()):
            if not model_dir.is_dir():
                continue
            model_name = model_dir.name
            for json_file in sorted(model_dir.glob('*.json'), key=lambda p: p.name.lower()):
                processed += 1
                if limit_files is not None and processed > limit_files:
                    break
                dataset_key = json_file.stem
                json_path = str(json_file)
                attempts = 0
                while attempts < 3:
                    attempts += 1
                    try:
                        with json_file.open('r', encoding='utf-8', errors='ignore') as f:
                            file_content = f.read()
                        file_hash = hashlib.sha256(file_content.encode()).hexdigest()
                        obj = json.loads(file_content)

                        if isinstance(obj, list):
                            items = obj
                        elif isinstance(obj, dict):
                            items = [obj]
                        else:
                            items = []

                        dataset = ImportService._get_or_create_dataset(dataset_key, "unknown")
                        task_name, task_type = ImportService._map_dataset_to_task(dataset_key)
                        task = ImportService._get_or_create_task(task_name, task_type)
                        if task:
                            ImportService._ensure_task_dataset_link(task.id, dataset.id)
                        llm_model = ImportService._get_or_create_llm_model(model_name)
                        if not llm_model:
                            raise ValueError('llm model not found')

                        existing = (
                            ImportBatch.query.filter_by(local_json_path=json_path)
                            .filter(ImportBatch.leaderboard_id.is_(None))
                            .order_by(ImportBatch.id.desc())
                            .first()
                        )

                        # If an existing successful batch with identical hash already has
                        # parsed ModelResult rows, treat it as indexed and skip.
                        # If the batch exists but has no ModelResult rows (possible partial
                        # or previous interrupted indexing), allow re-import to proceed.
                        if existing and existing.file_hash == file_hash and existing.status == 'success':
                            has_results = (
                                ModelResult.query.filter_by(batch_id=existing.id).first() is not None
                            )
                            if has_results:
                                skipped += 1
                                break

                        if dry_run:
                            imported += 1
                            break

                        batch = existing
                        if not batch:
                            batch_no = datetime.now().strftime("%Y%m%d%H%M%S%f")
                            batch = ImportBatch(
                                batch_no=batch_no,
                                uploader=uploader,
                                file_name=json_file.name,
                                local_results_path=None,
                                local_json_path=json_path,
                                file_hash=file_hash,
                                status='success',
                                leaderboard_id=None,
                                task_id=task.id if task else None,
                                dataset_id=dataset.id,
                                llm_model_id=llm_model.id,
                                import_mode='json_only',
                            )
                            db.session.add(batch)
                            db.session.flush()
                        else:
                            batch.uploader = uploader
                            batch.file_name = json_file.name
                            batch.file_hash = file_hash
                            batch.status = 'success'
                            batch.task_id = task.id if task else batch.task_id
                            batch.dataset_id = dataset.id
                            batch.llm_model_id = llm_model.id
                            batch.import_mode = batch.import_mode or 'json_only'
                        db.session.commit()
                        imported += 1
                        break
                    except Exception as e:
                        db.session.rollback()
                        failed.append({"path": json_path, "error": str(e)})
                        break

            if limit_files is not None and processed > limit_files:
                break
        if limit_files is not None and processed > limit_files:
            break

    return jsonify({
        "status": "success",
        "dry_run": dry_run,
        "processed_files": processed if limit_files is None else min(processed, limit_files),
        "imported_files": imported,
        "skipped_files": skipped,
        "failed": failed,
    }), 200


@json_library_bp.route('/datasets', methods=['GET'])
@login_required
def list_datasets():
    q = (
        db.session.query(Dataset.id, Dataset.dataset_name, func.count(ImportBatch.id).label("files_count"))
        .join(ImportBatch, ImportBatch.dataset_id == Dataset.id)
        .filter(ImportBatch.leaderboard_id.is_(None))
        .filter(ImportBatch.status == 'success')
        .filter(ImportBatch.local_json_path.isnot(None))
    )
    rows = q.group_by(Dataset.id, Dataset.dataset_name).order_by(Dataset.dataset_name.asc()).all()
    return jsonify([{"id": int(i), "dataset_key": str(n), "files_count": int(c)} for (i, n, c) in rows]), 200


@json_library_bp.route('/stats', methods=['GET'])
@login_required
def get_stats():
    base_dir = _get_results_dir()
    disk_total = 0
    if base_dir.exists() and base_dir.is_dir():
        for _ in base_dir.rglob('*.json'):
            disk_total += 1

    indexed_total = (
        db.session.query(func.count(func.distinct(ImportBatch.local_json_path)))
        .filter(ImportBatch.leaderboard_id.is_(None))
        .filter(ImportBatch.local_json_path.isnot(None))
        .scalar()
    ) or 0

    return jsonify({
        "disk_total_json_files": int(disk_total),
        "indexed_total_json_paths": int(indexed_total),
    }), 200


@json_library_bp.route('/prompt_examples', methods=['GET'])
@login_required
def get_prompt_examples():
    dataset_key = request.args.get('dataset_key') or ''
    limit = request.args.get('limit', type=int) or 20
    per_model_limit = request.args.get('per_model_limit', type=int) or 5
    if limit < 0:
        limit = 0
    if per_model_limit < 0:
        per_model_limit = 0

    ds = Dataset.query.filter_by(dataset_name=str(dataset_key).strip()).first()
    if not ds:
        return jsonify({"dataset_key": dataset_key, "prompts": []}), 200

    bq = (
        ImportBatch.query.filter_by(dataset_id=ds.id, status='success')
        .filter(ImportBatch.leaderboard_id.is_(None))
        .filter(ImportBatch.local_json_path.isnot(None))
        .join(LlmModel, LlmModel.id == ImportBatch.llm_model_id)
        .order_by(LlmModel.name.asc(), ImportBatch.id.desc())
    )

    batches = bq.all()
    prompts = []
    seen = set()
    used_model_ids = set()
    for b in batches:
        if b.llm_model_id in used_model_ids:
            continue
        used_model_ids.add(b.llm_model_id)
        model_name = b.llm_model.name if b.llm_model else ''
        if str(model_name).strip().lower() in SEA_EXCLUDED_MODELS:
            continue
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
            v = item.get('prompt_0')
            if v is None:
                continue
            text = str(v).strip()
            if not text or text in seen:
                continue
            seen.add(text)
            prompts.append(text)
            collected += 1
            if per_model_limit > 0 and collected >= per_model_limit:
                break
            if limit > 0 and len(prompts) >= limit:
                return jsonify({"dataset_key": ds.dataset_name, "prompts": prompts}), 200

    return jsonify({"dataset_key": ds.dataset_name, "prompts": prompts}), 200


@json_library_bp.route('/compare', methods=['GET'])
@login_required
def compare_by_prompt():
    dataset_key = request.args.get('dataset_key') or ''
    query_field = request.args.get('query_field') or 'prompt_0'
    query_text = request.args.get('query_text')
    limit_models = request.args.get('limit_models', type=int) or 0
    if limit_models < 0:
        limit_models = 0

    ds = Dataset.query.filter_by(dataset_name=str(dataset_key).strip()).first()
    if not ds:
        return jsonify({
            "dataset_key": dataset_key,
            "columns": ["model_name"],
            "rows": [],
        }), 200

    q = (
        ImportBatch.query.filter_by(dataset_id=ds.id, status='success')
        .filter(ImportBatch.leaderboard_id.is_(None))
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

    task_type = None
    rows = []
    extra_keys = set()

    needle = None
    if query_text is not None and str(query_text) != '':
        needle = str(query_text)

    for b in models:
        model_name = b.llm_model.name if b.llm_model else ''
        if str(model_name).strip().lower() in SEA_EXCLUDED_MODELS:
            continue
        if not b.local_json_path or not os.path.exists(b.local_json_path):
            rows.append({"model_name": model_name, "matched": False})
            continue
        try:
            with open(b.local_json_path, 'r', encoding='utf-8', errors='ignore') as f:
                obj = json.load(f)
        except Exception:
            rows.append({"model_name": model_name, "matched": False})
            continue
        if not isinstance(obj, list):
            rows.append({"model_name": model_name, "matched": False})
            continue

        chosen_item = None
        for item in obj:
            if not isinstance(item, dict):
                continue
            if query_field not in item:
                continue
            if needle is not None and needle not in str(item.get(query_field, '')):
                continue
            chosen_item = item
            break

        if not chosen_item:
            rows.append({"model_name": model_name, "matched": False})
            continue

        item = chosen_item
        inferred_resource_type = _infer_resource_type_from_path(b.local_json_path)
        if task_type is None:
            task_type = _detect_task_type(item)
        output_fields = GENERATION_FIELDS if task_type == 'generation' else CLASSIFICATION_FIELDS

        row = {"model_name": model_name, "matched": True}
        row.update(_build_output_row(item, output_fields, resource_type=inferred_resource_type))
        if str(inferred_resource_type).lower() == 'sea':
            for k in row.keys():
                if k not in output_fields and k not in ('model_name', 'matched'):
                    extra_keys.add(k)
        rows.append(row)

    output_fields = GENERATION_FIELDS if task_type == 'generation' else CLASSIFICATION_FIELDS
    columns = ["model_name", "matched"] + output_fields
    if extra_keys:
        columns += sorted(extra_keys, key=lambda x: x.lower())

    return jsonify({
        "dataset_key": ds.dataset_name,
        "query_field": query_field,
        "query_text": query_text,
        "task_type": task_type or "classification",
        "columns": columns,
        "rows": rows,
    }), 200
