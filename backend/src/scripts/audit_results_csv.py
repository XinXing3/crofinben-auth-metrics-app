import hashlib
import json
import os
import sys


def main():
    if len(sys.argv) < 3:
        print("usage: python audit_results_csv.py <leaderboard_id> <csv_path>")
        raise SystemExit(2)

    leaderboard_id = int(sys.argv[1])
    csv_path = sys.argv[2]
    output_path = sys.argv[3] if len(sys.argv) > 3 else None

    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

    from app import app
    from services.import_service import ImportService
    from models.import_batch import ImportBatch
    from models.model_result import ModelResult
    from extensions import db

    parsed, err = ImportService._parse_results_csv_file(csv_path)
    if err:
        print("parse_error:", err)
        raise SystemExit(1)

    with open(csv_path, "rb") as bf:
        content_hash = hashlib.sha256(bf.read()).hexdigest()

    required_map = {}
    for ds, _ in parsed.get("datasets", []):
        if ds in ("NA", "EDTSUM", "URLSum", "ThaNA"):
            required_map[ds] = ["rouge1", "rouge2", "rougel", "bert", "bart", "avg"]
        elif ds == "Headlines":
            required_map[ds] = ["avg_f1", "avg"]
        else:
            required_map[ds] = ["acc", "f1", "macro_f1", "missing", "avg"]

    planned_items = 0
    expected_batches = 0
    expected_results = 0
    csv_missing_cells = 0
    csv_total_required = 0
    csv_missing_by_dataset = {}
    csv_missing_by_dataset_metric = {}

    for m in parsed["models"]:
        for ds_name, ds_info in m["datasets"].items():
            metrics = ds_info.get("metrics") or {}
            if not metrics:
                continue
            planned_items += 1
            expected_batches += 1
            non_avg = [k for k, v in metrics.items() if k != "avg" and isinstance(v, (int, float))]
            expected_results += len(non_avg) + (1 if isinstance(metrics.get("avg"), (int, float)) else 0)

            for mk in required_map.get(ds_name, []):
                csv_total_required += 1
                if not isinstance(metrics.get(mk), (int, float)):
                    csv_missing_cells += 1
                    csv_missing_by_dataset[ds_name] = csv_missing_by_dataset.get(ds_name, 0) + 1
                    ds_bucket = csv_missing_by_dataset_metric.setdefault(ds_name, {})
                    ds_bucket[mk] = ds_bucket.get(mk, 0) + 1

    def compute_expected_avg(ds_name, metrics):
        avg = metrics.get("avg")
        if isinstance(avg, (int, float)):
            return float(avg)
        if ds_name in ("NA", "EDTSUM", "URLSum", "ThaNA"):
            keys = ["rouge1", "rouge2", "rougel", "bert", "bart"]
            if all(isinstance(metrics.get(k), (int, float)) for k in keys):
                r1, r2, rL, bert, bart = [float(metrics[k]) for k in keys]
                return (r1 + r2 + rL + bert + (bart + 10.0) / 20.0) / 5.0
            return None
        if ds_name == "Headlines":
            avg_f1 = metrics.get("avg_f1")
            return float(avg_f1) if isinstance(avg_f1, (int, float)) else None
        keys = ["acc", "f1", "macro_f1"]
        if all(isinstance(metrics.get(k), (int, float)) for k in keys):
            return (float(metrics["acc"]) + float(metrics["f1"]) + float(metrics["macro_f1"])) / 3.0
        return None

    results = {
        "leaderboard_id": leaderboard_id,
        "csv_path": csv_path,
        "csv_models": len(parsed["models"]),
        "csv_datasets": len(parsed.get("datasets", [])),
        "dry_run": {},
        "force_reimport": {},
        "db_audit": {},
    }

    with app.app_context():
        from models.leaderboard import Leaderboard
        lb = Leaderboard.query.get(leaderboard_id)
        user_id = lb.creator_id if lb else None
        dry_run_res = ImportService.process_csv_local_import(
            csv_path,
            leaderboard_id,
            uploader=str(user_id) if user_id is not None else "system",
            dry_run=True,
            user_id=user_id,
            force=False,
        )

        results["dry_run"] = {
            "planned_items": planned_items,
            "expected_batches": expected_batches,
            "expected_model_results": expected_results,
            "csv_missing_cells": csv_missing_cells,
            "csv_total_required_cells": csv_total_required,
            "csv_missing_by_dataset": csv_missing_by_dataset,
            "csv_missing_by_dataset_metric": csv_missing_by_dataset_metric,
            "service_response": dry_run_res,
        }

        force_res = ImportService.process_csv_local_import(
            csv_path,
            leaderboard_id,
            uploader=str(user_id) if user_id is not None else "system",
            dry_run=False,
            user_id=user_id,
            force=True,
        )
        results["force_reimport"] = force_res

        batches = ImportBatch.query.filter(
            ImportBatch.leaderboard_id == leaderboard_id,
            ImportBatch.status == "success",
            ImportBatch.file_hash == content_hash,
            ImportBatch.local_results_path == csv_path,
        ).all()
        batch_ids = [b.id for b in batches]
        actual_batches = len(batch_ids)
        actual_results = 0
        if batch_ids:
            actual_results = db.session.query(ModelResult.id).filter(ModelResult.batch_id.in_(batch_ids)).count()

        latest_by_key = {}
        for b in batches:
            key = (b.task_id, b.dataset_id, b.llm_model_id)
            if key not in latest_by_key or b.id > latest_by_key[key].id:
                latest_by_key[key] = b

        db_missing_expected_metrics = 0
        db_checked_expected_metrics = 0
        db_missing_detail = {}

        for m in parsed["models"]:
            model_name = m["model"]
            for ds_name, ds_info in m["datasets"].items():
                task_name, task_type = ImportService._map_dataset_to_task(ds_name)
                if not task_name:
                    continue
                dataset = ImportService._get_or_create_dataset(ds_name, ds_info.get("language") or "unknown")
                task = ImportService._get_or_create_task(task_name, task_type)
                llm_model = ImportService._get_or_create_llm_model(model_name)
                batch = latest_by_key.get((task.id, dataset.id, llm_model.id))
                if not batch:
                    ds_bucket = db_missing_detail.setdefault(ds_name, {})
                    ds_bucket["batch"] = ds_bucket.get("batch", 0) + 1
                    db_missing_expected_metrics += 1
                    continue

                got = {r.metric_name for r in ModelResult.query.filter_by(batch_id=batch.id, is_aggregate=True).all()}
                metrics = ds_info.get("metrics") or {}
                expected = {
                    ("rougeL" if mk == "rougel" else mk)
                    for mk, value in metrics.items()
                    if mk != "avg" and isinstance(value, (int, float))
                }
                avg_value = compute_expected_avg(ds_name, metrics)
                if isinstance(avg_value, (int, float)):
                    expected.add("avg")
                for mk in expected:
                    db_checked_expected_metrics += 1
                    if mk not in got:
                        ds_bucket = db_missing_detail.setdefault(ds_name, {})
                        ds_bucket[mk] = ds_bucket.get(mk, 0) + 1
                        db_missing_expected_metrics += 1

        results["db_audit"] = {
            "db_batches_for_csv_hash": actual_batches,
            "db_model_results_for_csv_hash": actual_results,
            "db_checked_expected_metrics": db_checked_expected_metrics,
            "db_missing_expected_metrics": db_missing_expected_metrics,
            "db_missing_detail": db_missing_detail,
        }

    text = json.dumps(results, ensure_ascii=False, indent=2)
    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)


if __name__ == "__main__":
    main()
