import json
import os
import time
import urllib.request
import urllib.parse
import urllib.error
import http.cookiejar

import pymysql
from dotenv import load_dotenv
from urllib.parse import urlparse, unquote


BASE = "http://127.0.0.1:5001"
TASK_NAME = "FinSS"
DATASET_NAME = "ThaNA"
MODEL_NAME = "Bloomz-7b1"


def conn_db():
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
        with opener.open(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="ignore")
        return e.code, json.loads(raw) if raw else {}


def main():
    conn = conn_db()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT t.id, d.id, m.id
        FROM tasks t, datasets d, llm_models m
        WHERE t.task_name=%s AND d.dataset_name=%s AND m.name=%s
        """,
        (TASK_NAME, DATASET_NAME, MODEL_NAME),
    )
    task_id, dataset_id, model_id = cur.fetchone()
    cur.execute(
        """
        SELECT l.id, u.phone
        FROM leaderboards l
        JOIN users u ON u.id = l.creator_id
        ORDER BY l.id DESC
        LIMIT 1
        """
    )
    lb_id, phone = cur.fetchone()
    conn.close()

    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    _, req_ret = http_json(opener, "POST", "/api/auth/password_reset/request", {"phone": phone})
    code = req_ret.get("code")
    http_json(
        opener,
        "POST",
        "/api/auth/password_reset/confirm",
        {"phone": phone, "code": code, "new_password": "Temp#123456"},
    )
    http_json(opener, "POST", "/api/auth/login", {"identifier": phone, "password": "Temp#123456"})

    st_dup, dup_ret = http_json(
        opener,
        "GET",
        f"/api/data_pool/duplicates?{urllib.parse.urlencode({'task_id': int(task_id), 'dataset_id': int(dataset_id), 'llm_model_id': int(model_id)})}",
    )
    entries = (dup_ret or {}).get("entries") or []

    st_new_lb, new_lb_ret = http_json(
        opener,
        "POST",
        "/api/leaderboards/",
        {"name": f"finss-thana-bloomz-{int(time.time())}", "description": "temp"},
    )
    new_lb_id = int((new_lb_ret or {}).get("leaderboard", {}).get("id")) if st_new_lb in (200, 201) else None

    import_status = None
    import_ret = {}
    if new_lb_id and entries:
        import_status, import_ret = http_json(
            opener,
            "POST",
            "/api/import/from_pool",
            {
                "data_pool_entry_id": int(entries[0]["id"]),
                "leaderboard_id": int(new_lb_id),
                "task_id": int(task_id),
                "dataset_id": int(dataset_id),
            },
        )
        http_json(opener, "DELETE", f"/api/leaderboards/{int(new_lb_id)}")

    print(
        json.dumps(
            {
                "target": {"task": TASK_NAME, "dataset": DATASET_NAME, "model": MODEL_NAME},
                "duplicate_api_status": st_dup,
                "duplicate_entries_count": len(entries),
                "sample_entry_id": (entries[0]["id"] if entries else None),
                "import_from_pool_status": import_status,
                "import_from_pool_result": import_ret,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
