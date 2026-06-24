import argparse
import os
from collections import defaultdict

import pymysql
from dotenv import load_dotenv
from sqlalchemy.engine.url import make_url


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
    parser.add_argument("--leaderboard-like", default="CroFinben")
    parser.add_argument("--task-name", default="FinTC")
    parser.add_argument("--task-type", default="Classification")
    args = parser.parse_args()

    type_alias = {
        "CLS": "Classification",
        "GEN": "Generation",
        "REA": "Reasoning",
    }
    args.task_type = type_alias.get(str(args.task_type).strip(), args.task_type)

    conn = connect()
    cur = conn.cursor()

    cur.execute("select id, task_name from task_types order by id asc")
    task_types = cur.fetchall()
    task_type_id = None
    for tid, tname in task_types:
        if str(tname) == str(args.task_type):
            task_type_id = int(tid)
            break
    if task_type_id is None:
        raise SystemExit(f"TaskType not found: {args.task_type}")

    cur.execute("select id from tasks where task_name=%s", (args.task_name,))
    row = cur.fetchone()
    task_id = int(row[0]) if row else None

    if task_id is None:
        if args.apply:
            cur.execute("insert into tasks (task_type_id, task_name) values (%s, %s)", (task_type_id, args.task_name))
            task_id = cur.lastrowid
        else:
            task_id = -1

    cur.execute("select id, name from leaderboards where name like %s order by id asc", (f"%{args.leaderboard_like}%",))
    lbs = cur.fetchall()
    lb_ids = [int(x[0]) for x in lbs]

    placeholder = ",".join(["%s"] * len(lb_ids)) if lb_ids else ""

    cur.execute("select count(*) from model_results where task_id=%s", (args.task_name,))
    total_mr = int(cur.fetchone()[0])

    cur.execute("select count(*) from import_batches where task_id is null")
    null_batches = int(cur.fetchone()[0])

    if lb_ids:
        cur.execute(
            f"""
            select count(distinct b.id)
            from import_batches b
            join model_results mr on mr.batch_id=b.id
            where mr.task_id=%s and b.leaderboard_id in ({placeholder})
            """,
            (args.task_name, *lb_ids),
        )
        batches_in_lb = int(cur.fetchone()[0])
    else:
        batches_in_lb = 0

    cur.execute(
        """
        select distinct b.id
        from import_batches b
        join model_results mr on mr.batch_id=b.id
        where mr.task_id=%s and (b.task_id is null or b.task_id=0)
        """,
        (args.task_name,),
    )
    orphan_batch_ids = [int(r[0]) for r in cur.fetchall()]

    orphan_in_lb = 0
    if lb_ids and orphan_batch_ids:
        ph = ",".join(["%s"] * len(orphan_batch_ids))
        cur.execute(
            f"select count(*) from import_batches where id in ({ph}) and leaderboard_id in ({placeholder})",
            (*orphan_batch_ids, *lb_ids),
        )
        orphan_in_lb = int(cur.fetchone()[0])

    print(
        {
            "task_type_id": task_type_id,
            "task_id": task_id,
            "task_exists": task_id not in (-1, None),
            "leaderboards_matched": [{"id": int(i), "name": str(n)} for i, n in lbs],
            "model_results_task_id_eq_FinTC": total_mr,
            "import_batches_task_id_null_total": null_batches,
            "batches_with_model_results_FinTC_in_matched_leaderboards": batches_in_lb,
            "orphan_batches_with_model_results_FinTC": len(orphan_batch_ids),
            "orphan_batches_in_matched_leaderboards": orphan_in_lb,
            "apply": bool(args.apply),
        }
    )

    if task_id == -1:
        if args.apply:
            conn.commit()
        else:
            conn.rollback()
        conn.close()
        return

    if orphan_batch_ids:
        if args.apply:
            ph = ",".join(["%s"] * len(orphan_batch_ids))
            cur.execute(
                f"update import_batches set task_id=%s where id in ({ph})",
                (task_id, *orphan_batch_ids),
            )

    cur.execute(
        """
        select distinct b.dataset_id
        from import_batches b
        join model_results mr on mr.batch_id=b.id
        where mr.task_id=%s and b.dataset_id is not null
        """,
        (args.task_name,),
    )
    dataset_ids = [int(r[0]) for r in cur.fetchall()]

    for dsid in dataset_ids:
        cur.execute("select id from task_dataset_configs where task_id=%s and dataset_id=%s", (task_id, dsid))
        if cur.fetchone():
            continue
        if args.apply:
            cur.execute("insert into task_dataset_configs (task_id, dataset_id) values (%s, %s)", (task_id, dsid))

    if dataset_ids:
        cur.execute(
            """
            select distinct b.dataset_id, mr.metric_name
            from import_batches b
            join model_results mr on mr.batch_id=b.id
            where mr.task_id=%s and b.dataset_id is not null
            """,
            (args.task_name,),
        )
        pairs = cur.fetchall()
    else:
        pairs = []

    metric_id_by_name = {}
    cur.execute("select id, metric_name from metrics")
    for mid, mname in cur.fetchall():
        metric_id_by_name[str(mname)] = int(mid)

    missing_metrics = set()
    inserted_cfg = 0
    for dsid, mname in pairs:
        name = str(mname)
        if name not in metric_id_by_name:
            missing_metrics.add(name)
            continue
        mid = metric_id_by_name[name]
        cur.execute(
            "select id from task_dataset_metric_configs where task_id=%s and dataset_id=%s and metric_id=%s",
            (task_id, int(dsid), int(mid)),
        )
        if cur.fetchone():
            continue
        if args.apply:
            cur.execute(
                """
                insert into task_dataset_metric_configs (task_id, dataset_id, metric_id, metric_weight, aggregation_method, aggregation_formula)
                values (%s, %s, %s, %s, 'average', null)
                """,
                (task_id, int(dsid), int(mid), None),
            )
        inserted_cfg += 1

    if missing_metrics:
        print({"missing_metrics_in_metrics_table": sorted(missing_metrics)})

    if args.apply:
        conn.commit()
    else:
        conn.rollback()

    conn.close()


if __name__ == "__main__":
    main()
