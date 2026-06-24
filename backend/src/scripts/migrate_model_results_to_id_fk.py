import os
import json
import pymysql
from dotenv import load_dotenv
from urllib.parse import urlparse, unquote


def normalize_metric(name: str) -> str:
    s = "" if name is None else str(name).strip().lower()
    if not s:
        return ""
    return s.replace("-", "_").replace(" ", "")


def connect():
    load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"), override=True)
    db_url = os.getenv("DATABASE_URL", "")
    parsed = urlparse(db_url)
    user = unquote(parsed.username or "")
    password = unquote(parsed.password or "")
    host = parsed.hostname or "localhost"
    database = (parsed.path or "").lstrip("/")
    return pymysql.connect(
        host=host,
        user=user,
        password=password,
        database=database,
        charset="utf8mb4",
        autocommit=False,
    )


def has_column(cur, table_name, column_name):
    cur.execute(
        """
        select count(*)
        from information_schema.columns
        where table_schema = database()
          and table_name=%s
          and column_name=%s
        """,
        (table_name, column_name),
    )
    return int(cur.fetchone()[0]) > 0


def ensure_column(cur, sql):
    try:
        cur.execute(sql)
    except Exception:
        pass


def ensure_index(cur, sql):
    try:
        cur.execute(sql)
    except Exception:
        pass


def main():
    conn = connect()
    cur = conn.cursor()

    # Keep legacy text columns if they exist, and add FK-id columns for normalized design.
    if not has_column(cur, "model_results", "model_id"):
        ensure_column(cur, "ALTER TABLE model_results ADD COLUMN model_id INT NULL")
    if not has_column(cur, "model_results", "dataset_id"):
        ensure_column(cur, "ALTER TABLE model_results ADD COLUMN dataset_id INT NULL")
    if not has_column(cur, "model_results", "metric_id"):
        ensure_column(cur, "ALTER TABLE model_results ADD COLUMN metric_id INT NULL")

    # If task_id is string type in old schema, keep legacy and add int task_id
    cur.execute(
        """
        select data_type
        from information_schema.columns
        where table_schema=database() and table_name='model_results' and column_name='task_id'
        """
    )
    row = cur.fetchone()
    if row and str(row[0]).lower() in ("varchar", "text", "char"):
        if not has_column(cur, "model_results", "task_key_legacy"):
            ensure_column(cur, "ALTER TABLE model_results CHANGE COLUMN task_id task_key_legacy VARCHAR(100) NULL")
        if not has_column(cur, "model_results", "task_id"):
            ensure_column(cur, "ALTER TABLE model_results ADD COLUMN task_id INT NULL")

    # Legacy convenience columns might exist; keep them.
    legacy_cols = [("model_name", 120), ("dataset_key", 120), ("metric_name", 120)]
    for col, size in legacy_cols:
        if not has_column(cur, "model_results", col):
            ensure_column(cur, f"ALTER TABLE model_results ADD COLUMN {col} VARCHAR({size}) NULL")

    # Backfill id columns from import_batches first
    cur.execute(
        """
        update model_results mr
        join import_batches b on b.id=mr.batch_id
        set mr.model_id = b.llm_model_id,
            mr.task_id = b.task_id,
            mr.dataset_id = b.dataset_id
        where (mr.model_id is null or mr.task_id is null or mr.dataset_id is null)
        """
    )
    batch_fill = int(cur.rowcount or 0)

    # Keep legacy text columns synchronized for compatibility.
    cur.execute(
        """
        update model_results mr
        join llm_models m on m.id=mr.model_id
        set mr.model_name = m.name
        where mr.model_id is not null and (mr.model_name is null or mr.model_name='')
        """
    )
    cur.execute(
        """
        update model_results mr
        join datasets d on d.id=mr.dataset_id
        set mr.dataset_key = d.dataset_name
        where mr.dataset_id is not null and (mr.dataset_key is null or mr.dataset_key='')
        """
    )
    cur.execute(
        """
        update model_results mr
        join tasks t on t.id=mr.task_id
        set mr.task_key_legacy = t.task_name
        where mr.task_id is not null and (mr.task_key_legacy is null or mr.task_key_legacy='')
        """
    )

    # Build metric lookup
    cur.execute("select id, metric_name from metrics")
    metric_id_by_name = {normalize_metric(n): int(i) for (i, n) in cur.fetchall() if n}

    # Ensure metric_name legacy column has values if old rows had only metric_id
    cur.execute(
        """
        update model_results mr
        join metrics m on m.id=mr.metric_id
        set mr.metric_name = m.metric_name
        where mr.metric_id is not null and (mr.metric_name is null or mr.metric_name='')
        """
    )

    # Fill metric_id row by row via normalized metric_name
    cur.execute("select id, metric_name from model_results where metric_id is null")
    rows = cur.fetchall()
    metric_created = 0
    metric_filled = 0
    for rid, mname in rows:
        key = normalize_metric(mname)
        if not key:
            continue
        mid = metric_id_by_name.get(key)
        if mid is None:
            cur.execute("insert into metrics (metric_name, metric_description) values (%s, null)", (key,))
            mid = int(cur.lastrowid)
            metric_id_by_name[key] = mid
            metric_created += 1
        cur.execute("update model_results set metric_id=%s where id=%s", (mid, int(rid)))
        metric_filled += int(cur.rowcount or 0)

    # add indexes/fks (best effort)
    ensure_index(cur, "CREATE INDEX idx_model_results_model_id ON model_results(model_id)")
    ensure_index(cur, "CREATE INDEX idx_model_results_task_id ON model_results(task_id)")
    ensure_index(cur, "CREATE INDEX idx_model_results_dataset_id ON model_results(dataset_id)")
    ensure_index(cur, "CREATE INDEX idx_model_results_metric_id ON model_results(metric_id)")

    for fk_sql in [
        "ALTER TABLE model_results ADD CONSTRAINT fk_mr_model FOREIGN KEY (model_id) REFERENCES llm_models(id) ON DELETE CASCADE",
        "ALTER TABLE model_results ADD CONSTRAINT fk_mr_task FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE",
        "ALTER TABLE model_results ADD CONSTRAINT fk_mr_dataset FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE",
        "ALTER TABLE model_results ADD CONSTRAINT fk_mr_metric FOREIGN KEY (metric_id) REFERENCES metrics(id) ON DELETE CASCADE",
    ]:
        ensure_column(cur, fk_sql)

    # Finalize schema: ID-based only (drop legacy name columns) and enforce NOT NULL IDs.
    ensure_column(cur, "ALTER TABLE model_results MODIFY COLUMN model_id INT NOT NULL")
    ensure_column(cur, "ALTER TABLE model_results MODIFY COLUMN task_id INT NOT NULL")
    ensure_column(cur, "ALTER TABLE model_results MODIFY COLUMN dataset_id INT NOT NULL")
    ensure_column(cur, "ALTER TABLE model_results MODIFY COLUMN metric_id INT NOT NULL")
    for legacy in ("model_name", "task_key_legacy", "dataset_key", "metric_name"):
        if has_column(cur, "model_results", legacy):
            ensure_column(cur, f"ALTER TABLE model_results DROP COLUMN {legacy}")

    conn.commit()
    print(
        json.dumps(
            {
                "status": "ok",
                "batch_fill_rows": batch_fill,
                "metric_id_filled_rows": metric_filled,
                "metrics_created": metric_created,
            },
            ensure_ascii=False,
        )
    )
    conn.close()


if __name__ == "__main__":
    main()
