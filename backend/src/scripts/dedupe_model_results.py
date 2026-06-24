import os
import json
import pymysql
from dotenv import load_dotenv
from urllib.parse import urlparse, unquote


def connect():
    load_dotenv(os.path.join("backend", ".env"), override=True)
    u = urlparse(os.getenv("DATABASE_URL", ""))
    return pymysql.connect(
        host=u.hostname or "localhost",
        user=unquote(u.username or ""),
        password=unquote(u.password or ""),
        database=(u.path or "").lstrip("/"),
        charset="utf8mb4",
        autocommit=False,
    )


def duplicate_stats(cur):
    cur.execute(
        """
        SELECT COUNT(*), COALESCE(SUM(cnt - 1), 0)
        FROM (
          SELECT
            IFNULL(b.leaderboard_id, -1) AS lb,
            mr.model_id, mr.task_id, mr.dataset_id, mr.metric_id, mr.is_aggregate,
            COUNT(*) AS cnt
          FROM model_results mr
          JOIN import_batches b ON b.id = mr.batch_id
          GROUP BY IFNULL(b.leaderboard_id, -1), mr.model_id, mr.task_id, mr.dataset_id, mr.metric_id, mr.is_aggregate
          HAVING COUNT(*) > 1
        ) t
        """
    )
    row = cur.fetchone()
    return int(row[0] or 0), int(row[1] or 0)


def main():
    conn = connect()
    cur = conn.cursor()

    before_groups, before_extra = duplicate_stats(cur)

    cur.execute(
        """
        DELETE mr
        FROM model_results mr
        JOIN import_batches b ON b.id = mr.batch_id
        JOIN model_results mr2
          ON mr.model_id = mr2.model_id
         AND mr.task_id = mr2.task_id
         AND mr.dataset_id = mr2.dataset_id
         AND mr.metric_id = mr2.metric_id
         AND mr.is_aggregate = mr2.is_aggregate
         AND mr.id < mr2.id
        JOIN import_batches b2
          ON b2.id = mr2.batch_id
         AND IFNULL(b.leaderboard_id, -1) = IFNULL(b2.leaderboard_id, -1)
        """
    )
    deleted_rows = int(cur.rowcount or 0)
    conn.commit()

    after_groups, after_extra = duplicate_stats(cur)
    conn.close()

    print(
        json.dumps(
            {
                "before_groups": before_groups,
                "before_extra_rows": before_extra,
                "deleted_rows": deleted_rows,
                "after_groups": after_groups,
                "after_extra_rows": after_extra,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
