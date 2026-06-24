from flask import Blueprint, request, jsonify, session
from services.import_service import ImportService
from routes.auth import login_required
from extensions import db
from models.data_pool_entry import DataPoolEntry
from models.import_batch import ImportBatch
from models.model_result import ModelResult
from models.task import Task
from models.dataset import Dataset
from models.llm_model import LlmModel
from models.metric import Metric

import_bp = Blueprint('import', __name__)

@import_bp.route('/json', methods=['POST'])
@login_required
def import_json():
    if 'file' not in request.files:
        return jsonify({'message': 'No file uploaded.'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'message': 'No selected file.'}), 400
    
    if not file.filename.endswith('.json'):
        return jsonify({'message': 'Only JSON files are supported.'}), 400
    
    try:
        file_content = file.read().decode('utf-8')
        form = request.form or {}
        result = ImportService.process_json_import(
            file_content=file_content,
            file_name=file.filename,
            uploader=str(session.get('user_id')),
            leaderboard_id=form.get('leaderboard_id'),
            task_id=form.get('task_id'),
            task_name=form.get('task_name'),
            dataset_id=form.get('dataset_id'),
            dataset_name=form.get('dataset_name'),
            llm_model_id=form.get('llm_model_id'),
            model_name=form.get('model_name'),
            results_text=form.get('results_text'),
            results_task_key=form.get('results_task_key'),
            dry_run=form.get('dry_run', False),
            user_id=session.get('user_id'),
        )
        
        if result.get('status') == 'success':
            status_code = 200 if result.get('dry_run') else 201
            return jsonify({
                'message': 'JSON imported successfully.',
                'batch_no': result.get('batch_no'),
                'import_mode': result.get('import_mode'),
                'samples_count': result.get('samples_count'),
                'metrics_count': result.get('metrics_count'),
                'metrics': result.get('metrics'),
                'score': result.get('score'),
                'selected_task_key': result.get('selected_task_key'),
                'dry_run': result.get('dry_run', False),
            }), status_code
        elif result.get('status') == 'duplicate':
            return jsonify({
                'message': result.get('message', 'Already imported.'),
                'existing_batch_id': result.get('existing_batch_id'),
                'duplicates': result.get('duplicates') or [],
            }), 409
        else:
            return jsonify({'message': result.get('message', 'Import failed.')}), 400
            
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@import_bp.route('/text', methods=['POST'])
@login_required
def import_text():
    data = request.get_json(silent=True) or {}
    result = ImportService.process_text_import(
        results_text=data.get('results_text'),
        file_name=data.get('file_name', 'results.txt'),
        uploader=str(session.get('user_id')),
        leaderboard_id=data.get('leaderboard_id'),
        task_id=data.get('task_id'),
        task_name=data.get('task_name'),
        dataset_id=data.get('dataset_id'),
        dataset_name=data.get('dataset_name'),
        llm_model_id=data.get('llm_model_id'),
        model_name=data.get('model_name'),
        results_task_key=data.get('results_task_key'),
        dry_run=data.get('dry_run', False),
        user_id=session.get('user_id'),
        overwrite=data.get('overwrite', False),
    )

    if result.get('status') == 'success' and result.get('need_config'):
        return jsonify(result), 200

    if result.get('status') == 'success':
        status_code = 200 if result.get('dry_run') else 201
        return jsonify({
            'message': 'Text imported successfully.',
            'batch_no': result.get('batch_no'),
            'import_mode': result.get('import_mode'),
            'metrics_count': result.get('metrics_count'),
            'metrics': result.get('metrics'),
            'score': result.get('score'),
            'selected_task_key': result.get('selected_task_key'),
            'dry_run': result.get('dry_run', False),
        }), status_code
    if result.get('status') == 'duplicate':
        return jsonify({
            'message': result.get('message', 'Already imported.'),
            'existing_batch_id': result.get('existing_batch_id'),
            'duplicates': result.get('duplicates') or [],
        }), 409

    return jsonify({'message': result.get('message', 'Import failed.')}), 400


@import_bp.route('/text/precheck_config', methods=['POST'])
@login_required
def precheck_text_config():
    data = request.get_json(silent=True) or {}
    result = ImportService.precheck_text_metric_config(
        results_text=data.get('results_text'),
        leaderboard_id=data.get('leaderboard_id'),
        task_id=data.get('task_id'),
        task_name=data.get('task_name'),
        dataset_id=data.get('dataset_id'),
        dataset_name=data.get('dataset_name'),
        results_task_key=data.get('results_task_key'),
        user_id=session.get('user_id'),
    )
    if result.get('status') == 'success':
        return jsonify(result), 200
    return jsonify({'message': result.get('message', 'Precheck failed.')}), 400


@import_bp.route('/configure_metric_config', methods=['POST'])
@login_required
def configure_metric_config():
    data = request.get_json(silent=True) or {}
    task_id = data.get('task_id')
    dataset_id = data.get('dataset_id')
    metric_names = data.get('metric_names') or []
    aggregation_method = data.get('aggregation_method') or 'average'
    aggregation_formula = data.get('aggregation_formula')
    weights = data.get('weights') or {}

    if not task_id or not dataset_id:
        return jsonify({'message': 'task_id and dataset_id are required.'}), 400

    result = ImportService.configure_task_dataset_metric_configs(
        task_id=int(task_id),
        dataset_id=int(dataset_id),
        metric_names=metric_names,
        aggregation_method=aggregation_method,
        aggregation_formula=aggregation_formula,
        weights=weights,
    )
    if result.get('status') == 'success':
        ImportService.backfill_avg_for_task_dataset(int(task_id), int(dataset_id))
        return jsonify(result), 200
    return jsonify({'message': result.get('message', 'Config update failed.')}), 400

@import_bp.route('/local_scan', methods=['POST'])
@login_required
def import_local_scan():
    data = request.get_json(silent=True) or {}
    result = ImportService.process_local_directory_import(
        root_dir=data.get('root_dir'),
        dataset_json_name=data.get('dataset_json_name'),
        results_task_key=data.get('results_task_key'),
        leaderboard_id=data.get('leaderboard_id'),
        task_id=data.get('task_id'),
        task_name=data.get('task_name'),
        dataset_id=data.get('dataset_id'),
        dataset_name=data.get('dataset_name'),
        llm_model_id=data.get('llm_model_id'),
        model_name=data.get('model_name'),
        uploader=str(session.get('user_id')),
        dry_run=data.get('dry_run', False),
        user_id=session.get('user_id'),
    )

    if result.get('status') == 'success':
        status_code = 200 if result.get('dry_run') else 201
        return jsonify(result), status_code
    if result.get('status') == 'duplicate':
        return jsonify({
            'message': result.get('message', 'Already imported.'),
            'existing_batch_id': result.get('existing_batch_id'),
            'duplicates': result.get('duplicates') or [],
        }), 409

    return jsonify({'message': result.get('message', 'Import failed.')}), 400

@import_bp.route('/excel', methods=['POST'])
@login_required
def import_excel():
    if 'file' not in request.files:
        return jsonify({'message': 'No file uploaded.'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'message': 'No selected file.'}), 400
    
    if not (file.filename.endswith('.xlsx') or file.filename.endswith('.xls')):
        return jsonify({'message': 'Only Excel files are supported.'}), 400
    
    try:
        result = ImportService.process_excel_import(file.stream, file.filename)
        
        if result.get('status') == 'success':
            return jsonify({'message': 'Excel imported successfully.', 'batch_no': result.get('batch_no'), 'count': result.get('count')}), 201
        else:
            return jsonify({'message': result.get('message', 'Import failed.')}), 400
            
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@import_bp.route('/history', methods=['GET'])
@login_required
def import_history():
    try:
        history = ImportService.get_import_history()
        return jsonify(history), 200
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@import_bp.route('/csv_local', methods=['POST'])
@login_required
def import_csv_local():
    data = request.get_json(silent=True) or {}
    result = ImportService.process_csv_local_import(
        csv_path=data.get('csv_path'),
        leaderboard_id=data.get('leaderboard_id'),
        uploader=str(session.get('user_id')),
        dry_run=data.get('dry_run', False),
        user_id=session.get('user_id'),
        filter_task_name=data.get('task_name'),
        filter_dataset_name=data.get('dataset_name'),
        force=data.get('force', False),
    )
    if result.get('status') == 'success':
        status_code = 200 if result.get('dry_run') else 201
        return jsonify(result), status_code
    if result.get('status') == 'duplicate':
        return jsonify({
            'message': result.get('message', 'Already imported.'),
            'existing_batch_id': result.get('existing_batch_id'),
            'duplicates': result.get('duplicates') or [],
        }), 409
    return jsonify({'message': result.get('message', 'Import failed.')}), 400

@import_bp.route('/json_local', methods=['POST'])
@login_required
def import_json_local():
    data = request.get_json(silent=True) or {}
    result = ImportService.attach_json_local_import(
        json_path=data.get('json_path'),
        uploader=str(session.get('user_id')),
        leaderboard_id=data.get('leaderboard_id'),
        task_id=data.get('task_id'),
        dataset_id=data.get('dataset_id'),
        llm_model_id=data.get('llm_model_id'),
        dry_run=data.get('dry_run', False),
        user_id=session.get('user_id'),
    )
    if result.get('status') == 'success':
        status_code = 200 if result.get('dry_run') else 201
        return jsonify(result), status_code
    if result.get('status') == 'duplicate':
        return jsonify({
            'message': result.get('message', 'Already imported.'),
            'existing_batch_id': result.get('existing_batch_id'),
            'duplicates': result.get('duplicates') or [],
        }), 409
    return jsonify({'message': result.get('message', 'Import failed.')}), 400

@import_bp.route('/from_pool', methods=['POST'])
@login_required
def import_from_data_pool():
    data = request.get_json(silent=True) or {}
    entry_id = data.get('data_pool_entry_id')
    leaderboard_id = data.get('leaderboard_id')
    task_id = data.get('task_id')
    dataset_id = data.get('dataset_id')

    if not entry_id or not leaderboard_id or not task_id or not dataset_id:
        return jsonify({'message': 'data_pool_entry_id, leaderboard_id, task_id, dataset_id are required.'}), 400

    entry = DataPoolEntry.query.get(int(entry_id))
    if not entry:
        return jsonify({'message': 'Data pool entry not found.'}), 404
    if session.get('role') != 'admin' and entry.owner_user_id != session.get('user_id'):
        return jsonify({'message': 'Permission denied.'}), 403

    src_batch = ImportBatch.query.get(entry.batch_id)
    if not src_batch or src_batch.status != 'success':
        return jsonify({'message': 'Source batch not found or not successful.'}), 400

    task = Task.query.get(int(task_id))
    dataset = Dataset.query.get(int(dataset_id))
    llm_model = LlmModel.query.get(int(src_batch.llm_model_id)) if src_batch.llm_model_id else None
    if not task or not dataset or not llm_model:
        return jsonify({'message': 'Target task/dataset/model not found.'}), 400

    duplicate_resp = ImportService._build_duplicate_import_response(
        leaderboard_id=int(leaderboard_id),
        task_id=task.id,
        dataset_id=dataset.id,
        llm_model_id=llm_model.id,
    )
    if duplicate_resp:
        return jsonify({
            'message': duplicate_resp.get('message'),
            'existing_batch_id': duplicate_resp.get('existing_batch_id'),
            'duplicates': duplicate_resp.get('duplicates') or [],
        }), 409

    if src_batch.leaderboard_id == int(leaderboard_id) and src_batch.task_id == task.id and src_batch.dataset_id == dataset.id:
        return jsonify({'message': 'Already imported for this leaderboard/task/dataset.'}), 400

    src_results = (
        db.session.query(ModelResult.metric_value, Metric.metric_name)
        .join(Metric, Metric.id == ModelResult.metric_id)
        .filter(ModelResult.batch_id == src_batch.id, ModelResult.is_aggregate == True)
        .all()
    )
    metric_map = {}
    for r in src_results:
        if r.metric_name and isinstance(r.metric_value, (int, float)):
            metric_map[str(r.metric_name)] = float(r.metric_value)

    if "avg" not in metric_map:
        config, cfg_err = ImportService._get_task_dataset_metric_configs(task.id, dataset.id)
        if cfg_err:
            parsed = sorted([m for m in metric_map.keys() if m not in ("avg", "missing")])
            return jsonify({
                "status": "success",
                "need_config": True,
                "task_id": int(task.id),
                "dataset_id": int(dataset.id),
                "parsed_metrics": parsed,
                "missing_metrics": parsed,
                "current_method": (config or {}).get("method"),
                "current_formula": (config or {}).get("formula"),
                "current_weights": (config or {}).get("weights") or {},
                "config_error": cfg_err,
            }), 200

        metric_names_for_score = [m for m in (config.get("metric_names") or []) if str(m).strip() and str(m).strip() != "avg"]
        metric_items = {m: metric_map.get(m) for m in metric_names_for_score if isinstance(metric_map.get(m), (int, float))}
        missing_required = [m for m in metric_names_for_score if m not in metric_items]
        if missing_required:
            parsed = sorted([m for m in metric_map.keys() if m not in ("avg", "missing")])
            return jsonify({
                "status": "success",
                "need_config": True,
                "task_id": int(task.id),
                "dataset_id": int(dataset.id),
                "parsed_metrics": parsed,
                "missing_metrics": sorted(list(set(parsed + missing_required))),
                "current_method": (config or {}).get("method"),
                "current_formula": (config or {}).get("formula"),
                "current_weights": (config or {}).get("weights") or {},
            }), 200

        method = config.get("method")
        score = None
        if method == "average":
            score = sum(metric_items[m] for m in metric_names_for_score) / float(len(metric_names_for_score)) if metric_names_for_score else None
        elif method == "weighted_average":
            weights = config.get("weights") or {}
            if any(weights.get(m) is None for m in metric_names_for_score):
                return jsonify({"message": "weight is required for weighted_average"}), 400
            total_w = sum(float(weights[m]) for m in metric_names_for_score)
            if abs(total_w - 1.0) > 1e-6:
                return jsonify({"message": "sum of weights must be 1.0 for weighted_average"}), 400
            score = sum(metric_items[m] * float(weights[m]) for m in metric_names_for_score)
        elif method == "custom_formula":
            try:
                score = ImportService._safe_eval_formula(config.get("formula"), metric_items)
            except Exception as e:
                return jsonify({"message": str(e)}), 400

        if score is None:
            parsed = sorted([m for m in metric_map.keys() if m not in ("avg", "missing")])
            return jsonify({
                "status": "success",
                "need_config": True,
                "task_id": int(task.id),
                "dataset_id": int(dataset.id),
                "parsed_metrics": parsed,
                "missing_metrics": parsed,
                "current_method": (config or {}).get("method"),
                "current_formula": (config or {}).get("formula"),
                "current_weights": (config or {}).get("weights") or {},
            }), 200
        metric_map["avg"] = float(score)

    batch_no = ImportService._now_batch_no() if hasattr(ImportService, "_now_batch_no") else None
    if not batch_no:
        from datetime import datetime
        batch_no = datetime.now().strftime("%Y%m%d%H%M%S%f")

    new_batch = ImportBatch(
        batch_no=batch_no,
        uploader=str(session.get('user_id')),
        file_name=src_batch.file_name,
        file_hash=src_batch.file_hash,
        status='success',
        leaderboard_id=int(leaderboard_id),
        task_id=task.id,
        dataset_id=dataset.id,
        llm_model_id=llm_model.id,
        import_mode=src_batch.import_mode or "text_only",
        local_results_path=src_batch.local_results_path,
        local_json_path=src_batch.local_json_path,
    )
    db.session.add(new_batch)
    db.session.flush()

    to_add = []
    for k, v in metric_map.items():
        if not isinstance(v, (int, float)):
            continue
        mr = ImportService._build_model_result(
            batch_id=new_batch.id,
            llm_model_id=llm_model.id,
            task_id=task.id,
            dataset_id=dataset.id,
            metric_name=k,
            metric_value=float(v),
            is_aggregate=True,
        )
        if mr:
            to_add.append(mr)
    if to_add:
        db.session.bulk_save_objects(to_add)
    db.session.commit()

    return jsonify({'status': 'success', 'batch_id': new_batch.id, 'metrics_count': len(to_add)}), 201


@import_bp.route('/batches/<int:batch_id>', methods=['DELETE'])
@login_required
def delete_import_batch(batch_id):
    batch = ImportBatch.query.get(batch_id)
    if not batch:
        return jsonify({'message': 'Import batch not found.'}), 404

    user_id = session.get('user_id')
    if session.get('role') != 'admin':
        is_uploader = (batch.uploader == str(user_id))
        is_lb_owner = (batch.leaderboard is not None and batch.leaderboard.creator_id == int(user_id))
        if not is_uploader and not is_lb_owner:
            return jsonify({'message': 'Permission denied.'}), 403

    db.session.delete(batch)
    db.session.commit()
    return jsonify({'message': 'Import batch deleted successfully.', 'batch_id': batch_id}), 200
