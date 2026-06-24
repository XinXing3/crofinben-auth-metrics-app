import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import http.cookiejar

import pymysql
from dotenv import load_dotenv
from urllib.parse import urlparse, unquote


BASE = "http://127.0.0.1:5001"
TASK = "FinSS"
DATASET = "ThaNA"
MODEL = "Bloomz-7b1"


def db_conn():
    load_dotenv(os.path.join("backend", ".env"), override=True)
    u = urlparse(os.getenv("DATABASE_URL", ""))
    return pymysql.connect(
        host=u.hostname or "localhost",
        user=unquote(u.username or ""),
        password=unquote(u.password or ""),
        database=(u.path or "").lstrip("/"),
        charset="utf8mb4",
    )


def http_json(opener, method, path, payload=None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with opener.open(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="ignore")
        return e.code, json.loads(raw) if raw else {}


def login_owner(opener):
    conn = db_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT u.phone
        FROM users u
        JOIN leaderboards l ON l.creator_id = u.id
        ORDER BY l.id DESC
        LIMIT 1
        """
    )
    phone = str(cur.fetchone()[0])
    conn.close()
    _, req_ret = http_json(opener, "POST", "/api/auth/password_reset/request", {"phone": phone})
    code = req_ret.get("code")
    http_json(opener, "POST", "/api/auth/password_reset/confirm", {"phone": phone, "code": code, "new_password": "Temp#123456"})
    return http_json(opener, "POST", "/api/auth/login", {"identifier": phone, "password": "Temp#123456"})


def get_ids():
    conn = db_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT t.id, d.id, m.id FROM tasks t, datasets d, llm_models m WHERE t.task_name=%s AND d.dataset_name=%s AND m.name=%s",
        (TASK, DATASET, MODEL),
    )
    row = cur.fetchone()
    conn.close()
    return int(row[0]), int(row[1]), int(row[2])


def latest_batch_and_pool_entry(lb_id, task_id, dataset_id, model_id, opener):
    conn = db_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM import_batches WHERE leaderboard_id=%s ORDER BY id DESC LIMIT 1", (int(lb_id),))
    batch_id = int(cur.fetchone()[0])
    conn.close()
    st, ret = http_json(
        opener,
        "GET",
        f"/api/data_pool/duplicates?{urllib.parse.urlencode({'task_id': int(task_id), 'dataset_id': int(dataset_id), 'llm_model_id': int(model_id)})}",
    )
    entries = (ret or {}).get("entries") or []
    entry_id = None
    for e in entries:
        if int((e or {}).get("leaderboard_id") or 0) == int(lb_id):
            entry_id = int(e["id"])
            break
    return batch_id, entry_id


def batch_exists(batch_id):
    conn = db_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM import_batches WHERE id=%s", (int(batch_id),))
    c = int(cur.fetchone()[0])
    conn.close()
    return c > 0


def pool_entry_exists(entry_id):
    conn = db_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM data_pool_entries WHERE id=%s", (int(entry_id),))
    c = int(cur.fetchone()[0])
    conn.close()
    return c > 0


def create_lb(opener, prefix):
    st, ret = http_json(opener, "POST", "/api/leaderboards/", {"name": f"{prefix}-{int(time.time()*1000)}", "description": "tmp"})
    if st not in (200, 201):
        raise RuntimeError(ret)
    return int(ret["leaderboard"]["id"])


def import_text(opener, lb_id, task_id, dataset_id, model_id):
    text = (
        "| Task | Version | Metric | Value | Stderr |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| flare_zh_afqmc | 1 | acc | 0.2713 | 0.0068 |\n"
        "|  |  | missing | 0.6152 | 0.0074 |\n"
        "|  |  | f1 | 0.3525 |  |\n"
        "|  |  | macro_f1 | 0.2615 |  |"
    )
    return http_json(
        opener,
        "POST",
        "/api/import/text",
        {
            "results_text": text,
            "file_name": "results.txt",
            "leaderboard_id": int(lb_id),
            "task_id": int(task_id),
            "dataset_id": int(dataset_id),
            "llm_model_id": int(model_id),
            "results_task_key": "flare_zh_afqmc",
            "overwrite": False,
        },
    )


def import_from_pool(opener, lb_id, task_id, dataset_id, entry_id):
    return http_json(
        opener,
        "POST",
        "/api/import/from_pool",
        {
            "data_pool_entry_id": int(entry_id),
            "leaderboard_id": int(lb_id),
            "task_id": int(task_id),
            "dataset_id": int(dataset_id),
        },
    )


def main():
    task_id, dataset_id, model_id = get_ids()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    st_login, _ = login_owner(opener)
    if st_login != 200:
        raise RuntimeError("login failed")

    # Case A: delete source import => should cascade delete pool imports and pool entry
    lb_source = create_lb(opener, "del-src-a")
    lb_pool = create_lb(opener, "del-pool-a")
    st_src_a, ret_src_a = import_text(opener, lb_source, task_id, dataset_id, model_id)
    source_batch_id, source_entry_id = latest_batch_and_pool_entry(lb_source, task_id, dataset_id, model_id, opener)
    st_pool_a, ret_pool_a = import_from_pool(opener, lb_pool, task_id, dataset_id, source_entry_id)
    pool_batch_id = int(ret_pool_a.get("batch_id"))
    st_del_a, ret_del_a = http_json(
        opener,
        "POST",
        f"/api/leaderboards/{lb_source}/delete_scope",
        {"scope": "task_dataset_model", "task_id": task_id, "dataset_id": dataset_id, "llm_model_id": model_id},
    )
    case_a = {
        "delete_status": st_del_a,
        "delete_result": ret_del_a,
        "source_batch_exists_after": batch_exists(source_batch_id),
        "pool_batch_exists_after": batch_exists(pool_batch_id),
        "source_pool_entry_exists_after": pool_entry_exists(source_entry_id),
    }

    # Case B: delete pool import => should not delete source data
    lb_source_b = create_lb(opener, "del-src-b")
    lb_pool_b = create_lb(opener, "del-pool-b")
    st_src_b, ret_src_b = import_text(opener, lb_source_b, task_id, dataset_id, model_id)
    source_batch_id_b, source_entry_id_b = latest_batch_and_pool_entry(lb_source_b, task_id, dataset_id, model_id, opener)
    st_pool_b, ret_pool_b = import_from_pool(opener, lb_pool_b, task_id, dataset_id, source_entry_id_b)
    pool_batch_id_b = int(ret_pool_b.get("batch_id"))
    st_del_b, ret_del_b = http_json(
        opener,
        "POST",
        f"/api/leaderboards/{lb_pool_b}/delete_scope",
        {"scope": "task_dataset_model", "task_id": task_id, "dataset_id": dataset_id, "llm_model_id": model_id},
    )
    case_b = {
        "delete_status": st_del_b,
        "delete_result": ret_del_b,
        "source_batch_exists_after": batch_exists(source_batch_id_b),
        "pool_batch_exists_after": batch_exists(pool_batch_id_b),
        "source_pool_entry_exists_after": pool_entry_exists(source_entry_id_b),
    }

    # cleanup
    http_json(opener, "DELETE", f"/api/leaderboards/{lb_source}")
    http_json(opener, "DELETE", f"/api/leaderboards/{lb_pool}")
    http_json(opener, "DELETE", f"/api/leaderboards/{lb_source_b}")
    http_json(opener, "DELETE", f"/api/leaderboards/{lb_pool_b}")

    print(
        json.dumps(
            {
                "target": {"task": TASK, "dataset": DATASET, "model": MODEL},
                "source_import_status_case_a": st_src_a,
                "source_import_result_case_a": ret_src_a,
                "pool_import_status_case_a": st_pool_a,
                "source_import_status_case_b": st_src_b,
                "source_import_result_case_b": ret_src_b,
                "pool_import_status_case_b": st_pool_b,
                "case_a_delete_source_should_cascade": case_a,
                "case_b_delete_pool_should_keep_source": case_b,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
