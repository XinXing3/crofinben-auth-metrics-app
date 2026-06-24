from flask import Blueprint, request, jsonify
from extensions import db
from models.task import Task
from models.metric import Metric
from models.configs import TaskDatasetConfig, TaskDatasetMetricConfig
from models.dataset import Dataset
from routes.auth import login_required
from sqlalchemy import distinct

tasks = Blueprint('tasks', __name__)

@tasks.route('/', methods=['GET'])
@login_required
def list_tasks():
    items = Task.query.order_by(Task.id.asc()).all()
    return jsonify([{
        "id": t.id,
        "task_name": t.task_name,
        "task_type_id": t.task_type_id,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    } for t in items]), 200

@tasks.route('/meta', methods=['GET'])
@login_required
def get_meta():
    tasks_list = Task.query.order_by(Task.id.asc()).all()
    datasets_list = Dataset.query.order_by(Dataset.id.asc()).all()
    metrics_list = Metric.query.order_by(Metric.id.asc()).all()

    return jsonify({
        "tasks": [{
            "id": t.id,
            "task_name": t.task_name,
            "task_type_id": t.task_type_id,
        } for t in tasks_list],
        "datasets": [{
            "id": d.id,
            "dataset_name": d.dataset_name,
            "dataset_language_id": d.dataset_language_id,
        } for d in datasets_list],
        "metrics": [{
            "id": m.id,
            "metric_name": m.metric_name,
        } for m in metrics_list],
    }), 200

@tasks.route('/<int:task_id>/datasets/<int:dataset_id>/metrics', methods=['GET'])
@login_required
def get_task_dataset_metrics(task_id, dataset_id):
    configs = (
        TaskDatasetMetricConfig.query.filter_by(task_id=task_id, dataset_id=dataset_id)
        .join(Metric, TaskDatasetMetricConfig.metric_id == Metric.id)
        .all()
    )
    names = []
    for c in configs:
        if c.metric and c.metric.metric_name:
            names.append(c.metric.metric_name)

    uniq = []
    seen = set()
    for n in names:
        if n not in seen:
            uniq.append(n)
            seen.add(n)

    return jsonify({
        "task_id": task_id,
        "dataset_id": dataset_id,
        "metrics": ["avg"] + uniq,
    }), 200

@tasks.route('/', methods=['POST'])
@login_required
def create_task_with_configs():
    data = request.get_json()
    task_name = data.get('task_name')
    task_type_id = data.get('task_type_id')
    
    dataset_configs = data.get('datasets', [])

    if not task_name or not task_type_id:
        return jsonify({'message': 'Task name and task type ID are required.'}), 400

    try:
        # Create Task
        new_task = Task(task_name=task_name, task_type_id=task_type_id)
        db.session.add(new_task)
        db.session.flush() # Get new_task.id

        if dataset_configs:
            for ds_data in dataset_configs:
                dataset = Dataset.query.filter_by(dataset_name=ds_data['name']).first()
                if not dataset:
                    dataset = Dataset(dataset_name=ds_data['name'], dataset_language_id=ds_data['language_id'])
                    db.session.add(dataset)
                    db.session.flush()
                
                db.session.add(TaskDatasetConfig(task_id=new_task.id, dataset_id=dataset.id))

                aggregation_method = ds_data.get('aggregation_method', 'average')
                aggregation_formula = ds_data.get('aggregation_formula')

                metrics = ds_data.get('metrics', [])
                if not metrics:
                    return jsonify({'message': f"Dataset '{ds_data.get('name')}' must provide metrics."}), 400

                if aggregation_method not in ('average', 'weighted_average', 'custom_formula'):
                    return jsonify({'message': f"Invalid aggregation_method '{aggregation_method}'."}), 400

                if aggregation_method == 'custom_formula' and not aggregation_formula:
                    return jsonify({'message': "aggregation_formula is required when aggregation_method is custom_formula."}), 400

                if aggregation_method == 'average':
                    auto_weight = 1.0 / len(metrics)
                else:
                    auto_weight = None

                if aggregation_method == 'weighted_average':
                    total = 0.0
                    for metric_data in metrics:
                        w = metric_data.get('weight')
                        if w is None:
                            return jsonify({'message': "weight is required when aggregation_method is weighted_average."}), 400
                        total += float(w)
                    if abs(total - 1.0) > 1e-6:
                        return jsonify({'message': "Sum of weights must be 1.0 when aggregation_method is weighted_average."}), 400

                for metric_data in metrics:
                    metric = Metric.query.filter_by(metric_name=metric_data['metric_name']).first()
                    if not metric:
                        return jsonify({'message': f"Metric '{metric_data['metric_name']}' does not exist. Please create it first."}), 400

                    weight = auto_weight if auto_weight is not None else metric_data.get('weight')

                    db.session.add(TaskDatasetMetricConfig(
                        task_id=new_task.id,
                        dataset_id=dataset.id,
                        metric_id=metric.id,
                        metric_weight=weight,
                        aggregation_method=aggregation_method,
                        aggregation_formula=aggregation_formula
                    ))

        db.session.commit()
        return jsonify({'message': 'Task created successfully.', 'task_id': new_task.id}), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500


@tasks.route('/<int:task_id>/datasets', methods=['GET'])
@login_required
def list_task_datasets(task_id):
    rows = (
        db.session.query(Dataset.id, Dataset.dataset_name, Dataset.dataset_language_id)
        .join(TaskDatasetConfig, TaskDatasetConfig.dataset_id == Dataset.id)
        .filter(TaskDatasetConfig.task_id == task_id)
        .order_by(Dataset.id.asc())
        .all()
    )
    out = []
    for r in rows:
        out.append({
            "id": r.id,
            "dataset_name": r.dataset_name,
            "dataset_language_id": r.dataset_language_id,
        })
    return jsonify({"task_id": task_id, "count": len(out), "datasets": out}), 200


@tasks.route('/<int:task_id>/datasets', methods=['POST'])
@login_required
def add_task_dataset(task_id):
    task = Task.query.get(task_id)
    if not task:
        return jsonify({'message': 'Task not found.'}), 404

    data = request.get_json(silent=True) or {}
    dataset_name = (data.get('dataset_name') or '').strip()
    dataset_language_id = data.get('dataset_language_id')

    if not dataset_name:
        return jsonify({'message': 'dataset_name is required.'}), 400
    if dataset_language_id is None:
        return jsonify({'message': 'dataset_language_id is required.'}), 400

    dataset = Dataset.query.filter_by(dataset_name=dataset_name).first()
    if not dataset:
        dataset = Dataset(dataset_name=dataset_name, dataset_language_id=int(dataset_language_id))
        db.session.add(dataset)
        db.session.flush()
    else:
        try:
            next_lang_id = int(dataset_language_id)
            if dataset.dataset_language_id != next_lang_id:
                dataset.dataset_language_id = next_lang_id
                db.session.flush()
        except Exception:
            pass

    existing = TaskDatasetConfig.query.filter_by(task_id=task_id, dataset_id=dataset.id).first()
    if existing:
        return jsonify({'message': 'Dataset already linked to task.', 'dataset_id': dataset.id}), 200

    db.session.add(TaskDatasetConfig(task_id=task_id, dataset_id=dataset.id))
    db.session.commit()
    return jsonify({'message': 'Dataset linked successfully.', 'dataset_id': dataset.id}), 201
