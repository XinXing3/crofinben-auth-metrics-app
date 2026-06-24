from pathlib import Path
import json
import hashlib
import os
import sys
from datetime import datetime


def import_all(base_dir: Path):
    processed = 0
    imported = 0
    skipped = 0
    failed = []

    resource_dirs = [p for p in base_dir.iterdir() if p.is_dir()]
    for resource_dir in sorted(resource_dirs, key=lambda p: p.name.lower()):
        for model_dir in sorted(resource_dir.iterdir(), key=lambda p: p.name.lower()):
            if not model_dir.is_dir():
                continue
            model_name = model_dir.name
            for json_file in sorted(model_dir.glob('*.json'), key=lambda p: p.name.lower()):
                processed += 1
                try:
                    dataset_key = json_file.stem
                    file_content = json_file.read_text(encoding='utf-8', errors='ignore')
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
                        ImportBatch.query.filter_by(local_json_path=str(json_file))
                        .filter(ImportBatch.leaderboard_id.is_(None))
                        .order_by(ImportBatch.id.desc())
                        .first()
                    )
                    if existing and existing.file_hash == file_hash and existing.status == 'success':
                        skipped += 1
                        continue

                    batch = existing
                    if not batch:
                        batch = ImportBatch(
                            batch_no=datetime.now().strftime("%Y%m%d%H%M%S%f"),
                            uploader="system",
                            file_name=json_file.name,
                            local_results_path=None,
                            local_json_path=str(json_file),
                            file_hash=file_hash,
                            status='pending',
                            leaderboard_id=None,
                            task_id=task.id if task else None,
                            dataset_id=dataset.id,
                            llm_model_id=llm_model.id,
                            import_mode='json_only',
                        )
                        db.session.add(batch)
                        db.session.flush()
                    else:
                        batch.file_name = json_file.name
                        batch.file_hash = file_hash
                        batch.status = 'pending'
                        batch.task_id = task.id if task else batch.task_id
                        batch.dataset_id = dataset.id
                        batch.llm_model_id = llm_model.id
                        batch.import_mode = batch.import_mode or 'json_only'

                    Sample.query.filter_by(batch_id=batch.id).delete(synchronize_session=False)

                    samples_to_add = []
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        doc_id = item.get("doc_id")
                        if doc_id is None:
                            doc_id = ""
                        samples_to_add.append(
                            Sample(
                                batch_id=batch.id,
                                doc_id=str(doc_id),
                                prompt_0=item.get("prompt_0"),
                                logit_0=item.get("logit_0"),
                                truth=item.get("truth"),
                                raw_json=item,
                            )
                        )

                    if samples_to_add:
                        db.session.bulk_save_objects(samples_to_add)

                    batch.status = 'success'
                    imported += 1
                    if imported % 10 == 0:
                        db.session.commit()
                        print(f"progress imported={imported} processed={processed} skipped={skipped}")
                except Exception as e:
                    db.session.rollback()
                    failed.append({"path": str(json_file), "error": str(e)})
    db.session.commit()
    return {"processed_files": processed, "imported_files": imported, "skipped_files": skipped, "failed": failed}


if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    from app import app
    from extensions import db
    from services.import_service import ImportService
    from models.import_batch import ImportBatch
    from models.sample import Sample

    base_dir = Path(__file__).resolve().parents[3] / 'Results_json'
    with app.app_context():
        res = import_all(base_dir)
        print("done", res["processed_files"], res["imported_files"], res["skipped_files"], len(res["failed"]))
