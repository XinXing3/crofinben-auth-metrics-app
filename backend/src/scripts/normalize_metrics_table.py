import argparse
import json
import os
import re

import pymysql
from dotenv import load_dotenv
from sqlalchemy.engine.url import make_url


def preprocess_metric_name(raw_name: str) -> str:
    s = "" if raw_name is None else str(raw_name).strip()
    if not s:
        return ""
    s = s.lower()
    s = s.replace("-", "_").replace(" ", "")
    s = re.sub(r"[^\w]+", "", s)
    return s


def load_alias_config():
    cfg_path = os.path.join(os.path.dirname(__file__), "..", "config", "metric_alias_mapping.json")
    if not os.path.exists(cfg_path):
        return {"task_type_mapping": {}, "global_alias": []}
    return json.loads(open(cfg_path, "r", encoding="utf-8").read())


def build_alias_to_standard(cfg):
    alias_to_std = {}
    conflicts = {}

    def add_pair(alias_raw, std_raw):
        a = preprocess_metric_name(alias_raw)
        s = preprocess_metric_name(std_raw)
        if not a or not s:
            return
        if a in alias_to_std and alias_to_std[a] != s:
            conflicts.setdefault(a, set()).update([alias_to_std[a], s])
            return
        alias_to_std[a] = s

    for task_key, task_cfg in (cfg.get("task_type_mapping") or {}).items():
        metrics = (task_cfg or {}).get("standard_metrics") or []
        for m in metrics:
            std = (m or {}).get("standard_name")
            add_pair(std, std)
            for a in (m or {}).get("alias_list") or []:
                add_pair(a, std)

    for m in (cfg.get("global_alias") or []):
        std = (m or {}).get("standard_name")
        add_pair(std, std)
        for a in (m or {}).get("alias_list") or []:
            add_pair(a, std)

    for k in list(conflicts.keys()):
        alias_to_std.pop(k, None)

    return alias_to_std, {k: sorted(list(v)) for k, v in conflicts.items()}


def connect():
    load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"), override=True)
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise SystemExit("DATABASE_URL is missing")
    url = make_url(db_url)
    return pymysql.connect(
        host=url.host or "localhost",
        user=url.username,
        password=url.password,
        database=url.database,
        charset="utf8mb4",
        autocommit=False,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    cfg = load_alias_config()
    alias_to_std, conflicts = build_alias_to_standard(cfg)

    conn = connect()
    cur = conn.cursor()

    cur.execute("select id, metric_name from metrics order by id asc")
    rows = [(int(i), str(n)) for i, n in cur.fetchall()]

    by_exact = {}
    by_processed = {}
    for mid, name in rows:
        by_exact.setdefault(name, []).append(mid)
        by_processed.setdefault(preprocess_metric_name(name), []).append(mid)

    renames = []
    created = []
    merges = {}

    def ensure_canonical_id(std_name: str):
        std = preprocess_metric_name(std_name)
        if not std:
            return None
        if std in by_exact and len(by_exact[std]) > 0:
            return min(by_exact[std])
        cand_ids = by_processed.get(std) or []
        if cand_ids:
            chosen = min(cand_ids)
            chosen_name = None
            for mid, n in rows:
                if mid == chosen:
                    chosen_name = n
                    break
            if chosen_name is not None and chosen_name != std:
                renames.append((chosen, chosen_name, std))
                if args.apply:
                    cur.execute("update metrics set metric_name=%s where id=%s", (std, chosen))
                    by_exact.setdefault(std, []).append(chosen)
                    if chosen_name in by_exact:
                        by_exact[chosen_name] = [x for x in by_exact[chosen_name] if x != chosen]
            return chosen
        if args.apply:
            cur.execute("insert into metrics (metric_name, metric_description) values (%s, null)", (std,))
            new_id = int(cur.lastrowid)
            created.append((new_id, std))
            by_exact.setdefault(std, []).append(new_id)
            by_processed.setdefault(std, []).append(new_id)
            return new_id
        return None

    for mid, name in rows:
        p = preprocess_metric_name(name)
        std = alias_to_std.get(p)
        if not std:
            continue
        canon_id = ensure_canonical_id(std)
        if canon_id is None or canon_id == mid:
            continue
        merges[mid] = canon_id

    # Merge exact duplicate metric_name rows (keep smallest id)
    for name, ids in list(by_exact.items()):
        if len(ids) <= 1:
            continue
        keep = min(ids)
        for other in ids:
            if other == keep:
                continue
            merges[other] = keep

    merge_pairs = sorted(list(merges.items()), key=lambda x: x[0])

    deleted_tdmc = 0
    updated_tdmc = 0
    deleted_metrics = 0

    for old_id, new_id in merge_pairs:
        if old_id == new_id:
            continue
        if args.apply:
            cur.execute(
                """
                delete td_old
                from task_dataset_metric_configs td_old
                join task_dataset_metric_configs td_new
                  on td_new.task_id=td_old.task_id
                 and td_new.dataset_id=td_old.dataset_id
                 and td_new.metric_id=%s
                where td_old.metric_id=%s
                """,
                (new_id, old_id),
            )
            deleted_tdmc += int(cur.rowcount or 0)
            cur.execute("update task_dataset_metric_configs set metric_id=%s where metric_id=%s", (new_id, old_id))
            updated_tdmc += int(cur.rowcount or 0)

    for old_id, new_id in merge_pairs:
        if old_id == new_id:
            continue
        if args.apply:
            cur.execute("select count(*) from task_dataset_metric_configs where metric_id=%s", (old_id,))
            remain = int(cur.fetchone()[0])
            if remain == 0:
                cur.execute("delete from metrics where id=%s", (old_id,))
                deleted_metrics += int(cur.rowcount or 0)

    cur.execute("select count(*) from metrics")
    total_after = int(cur.fetchone()[0])

    report = {
        "apply": bool(args.apply),
        "metrics_total_before": len(rows),
        "metrics_total_after": total_after if args.apply else len(rows),
        "alias_conflicts_skipped": conflicts,
        "renames": [{"id": i, "from": f, "to": t} for (i, f, t) in renames],
        "created": [{"id": i, "name": n} for (i, n) in created],
        "merge_pairs": [{"from_id": a, "to_id": b} for (a, b) in merge_pairs if a != b],
        "tdmc_deleted_duplicates": deleted_tdmc,
        "tdmc_updated_rebind": updated_tdmc,
        "metrics_deleted": deleted_metrics,
    }

    print(json.dumps(report, ensure_ascii=False, indent=2))

    if args.apply:
        conn.commit()
    else:
        conn.rollback()
    conn.close()


if __name__ == "__main__":
    main()

