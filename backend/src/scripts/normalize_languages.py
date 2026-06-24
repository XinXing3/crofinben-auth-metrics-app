import os
import sys
import json
from pathlib import Path


def main():
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

    from app import app
    from extensions import db
    from models.language import Language
    from models.dataset import Dataset
    from services.import_service import ImportService

    with app.app_context():
        langs = Language.query.order_by(Language.id.asc()).all()
        print("languages_before", len(langs))

        canonical_to_langs = {}
        for l in langs:
            canonical = ImportService._normalize_language_name(l.language_name)
            canonical_to_langs.setdefault(canonical, []).append(l)

        keep_id_by_old_id = {}
        renamed = 0
        merged_lang_rows = 0

        for canonical, items in canonical_to_langs.items():
            items_sorted = sorted(items, key=lambda x: x.id)
            keep = items_sorted[0]

            if keep.language_name != canonical:
                keep.language_name = canonical
                renamed += 1

            for other in items_sorted[1:]:
                keep_id_by_old_id[other.id] = keep.id
                merged_lang_rows += 1

        for l in langs:
            if l.id not in keep_id_by_old_id:
                keep_id_by_old_id[l.id] = l.id

        updated_datasets = 0
        ds_rows = Dataset.query.order_by(Dataset.id.asc()).all()
        for d in ds_rows:
            old_id = d.dataset_language_id
            if old_id is None:
                continue
            new_id = keep_id_by_old_id.get(int(old_id), int(old_id))
            if int(old_id) != int(new_id):
                d.dataset_language_id = int(new_id)
                updated_datasets += 1

        db.session.flush()

        removed = 0
        for old_id, keep_id in list(keep_id_by_old_id.items()):
            if int(old_id) == int(keep_id):
                continue
            Language.query.filter_by(id=int(old_id)).delete(synchronize_session=False)
            removed += 1

        db.session.commit()

        after_langs = Language.query.order_by(Language.id.asc()).all()
        print("languages_after", len(after_langs))
        print("renamed", renamed)
        print("merged_language_rows", merged_lang_rows)
        print("datasets_updated", updated_datasets)
        print("languages_removed", removed)

        report = {
            "languages_before": len(langs),
            "languages_after": len(after_langs),
            "renamed": renamed,
            "merged_language_rows": merged_lang_rows,
            "datasets_updated": updated_datasets,
            "languages_removed": removed,
            "languages": [{"id": l.id, "language_name": l.language_name} for l in after_langs],
            "dataset_language_ids": sorted(list({int(d.dataset_language_id) for d in Dataset.query.all() if d.dataset_language_id is not None})),
        }
        out_path = Path(__file__).resolve().parent / "normalize_languages_report.json"
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("report_written", str(out_path))


if __name__ == "__main__":
    main()
