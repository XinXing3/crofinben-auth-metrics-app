import json
import os
import urllib.parse
import urllib.request
import http.cookiejar
import time

import pymysql
from dotenv import load_dotenv
from urllib.parse import urlparse, unquote


BASE = "http://127.0.0.1:5001"


def db_pick_latest_lb_and_phone():
    load_dotenv(os.path.join("backend", ".env"), override=True)
    u = urlparse(os.getenv("DATABASE_URL", ""))
    conn = pymysql.connect(
        host=u.hostname or "localhost",
        user=unquote(u.username or ""),
        password=unquote(u.password or ""),
        database=(u.path or "").lstrip("/"),
        charset="utf8mb4",
    )
    cur = conn.cursor()
    cur.execute(
        """
        SELECT l.id, l.creator_id, u.phone
        FROM leaderboards l
        JOIN users u ON u.id = l.creator_id
        ORDER BY l.id DESC
        LIMIT 1
        """
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        raise RuntimeError("no leaderboard found")
    return int(row[0]), int(row[1]), str(row[2] or "")


def http_json(opener, method, path, payload=None):
    url = BASE + path
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url=url, data=data, headers=headers, method=method)
    with opener.open(req, timeout=15) as resp:
        raw = resp.read().decode("utf-8", errors="ignore")
        return resp.status, json.loads(raw) if raw else {}


def main():
    lb_id, _, phone = db_pick_latest_lb_and_phone()
    if not phone:
        raise RuntimeError("latest leaderboard owner has no phone")

    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    _, req_ret = http_json(opener, "POST", "/api/auth/password_reset/request", {"phone": phone})
    code = req_ret.get("code")
    if not code:
        raise RuntimeError(f"password_reset/request failed: {req_ret}")

    http_json(
        opener,
        "POST",
        "/api/auth/password_reset/confirm",
        {"phone": phone, "code": code, "new_password": "Temp#123456"},
    )

    st_login, login_ret = http_json(
        opener,
        "POST",
        "/api/auth/login",
        {"identifier": phone, "password": "Temp#123456"},
    )
    if st_login != 200:
        raise RuntimeError(f"login failed: {st_login} {login_ret}")

    report = {"leaderboard_id": lb_id, "checks": []}

    st, tasks_ret = http_json(opener, "GET", f"/api/leaderboards/{lb_id}/tasks")
    tasks = tasks_ret if isinstance(tasks_ret, list) else []
    report["checks"].append({"api": "tasks", "status": st, "count": len(tasks)})

    for t in tasks[:8]:
        tid = int(t["id"])
        tname = t.get("task_name")

        st_ds, ds_ret = http_json(opener, "GET", f"/api/leaderboards/{lb_id}/tasks/{tid}/datasets")
        ds_list = (ds_ret or {}).get("datasets") or []
        report["checks"].append(
            {"api": "task_datasets", "task_id": tid, "task_name": tname, "status": st_ds, "count": len(ds_list)}
        )

        st_m, m_ret = http_json(opener, "GET", f"/api/leaderboards/{lb_id}/tasks/{tid}/metrics")
        m_list = (m_ret or {}).get("metrics") or []
        report["checks"].append(
            {"api": "task_metrics", "task_id": tid, "task_name": tname, "status": st_m, "count": len(m_list)}
        )

        if ds_list:
            ds_id = int(ds_list[0]["id"])
            q = urllib.parse.urlencode({"task_id": tid, "dataset_id": ds_id, "metric_name": "avg"})
            st_r, r_ret = http_json(opener, "GET", f"/api/leaderboards/{lb_id}/rankings?{q}")
            report["checks"].append(
                {
                    "api": "rankings",
                    "task_id": tid,
                    "dataset_id": ds_id,
                    "status": st_r,
                    "count": len((r_ret or {}).get("rankings") or []),
                }
            )

    st_ov, ov_ret = http_json(opener, "GET", f"/api/leaderboards/{lb_id}/overview?metric_name=avg")
    report["checks"].append(
        {"api": "overview", "status": st_ov, "count": len(((ov_ret or {}).get("bar") or {}).get("items") or [])}
    )

    st_dp, dp_ret = http_json(opener, "GET", "/api/data_pool/?only_mine=1")
    entries = (dp_ret or {}).get("entries") or []
    report["checks"].append({"api": "data_pool_list", "status": st_dp, "count": len(entries)})

    if entries:
        entry_id = int(entries[0]["id"])
        st_dpm, dpm_ret = http_json(opener, "GET", f"/api/data_pool/{entry_id}/metrics")
        report["checks"].append(
            {"api": "data_pool_metrics", "status": st_dpm, "entry_id": entry_id, "count": len((dpm_ret or {}).get("metrics") or [])}
        )

        # Import write regression: create temporary leaderboard -> import from pool -> verify readable.
        temp_name = f"api-regression-{int(time.time())}"
        st_new_lb, new_lb_ret = http_json(
            opener,
            "POST",
            "/api/leaderboards/",
            {"name": temp_name, "description": "temporary regression leaderboard"},
        )
        new_lb_id = None
        if st_new_lb in (200, 201):
            new_lb_id = int((new_lb_ret or {}).get("leaderboard", {}).get("id"))
        report["checks"].append({"api": "create_leaderboard", "status": st_new_lb, "leaderboard_id": new_lb_id})

        if new_lb_id:
            sample_entry = entries[0]
            task_id = int(sample_entry["task_id"])
            dataset_id = int(sample_entry["dataset_id"])
            st_imp, imp_ret = http_json(
                opener,
                "POST",
                "/api/import/from_pool",
                {
                    "data_pool_entry_id": entry_id,
                    "leaderboard_id": new_lb_id,
                    "task_id": task_id,
                    "dataset_id": dataset_id,
                },
            )
            report["checks"].append(
                {
                    "api": "import_from_pool",
                    "status": st_imp,
                    "leaderboard_id": new_lb_id,
                    "task_id": task_id,
                    "dataset_id": dataset_id,
                    "result": imp_ret,
                }
            )

            q = urllib.parse.urlencode({"task_id": task_id, "dataset_id": dataset_id, "metric_name": "avg"})
            st_rank_new, rank_new_ret = http_json(opener, "GET", f"/api/leaderboards/{new_lb_id}/rankings?{q}")
            report["checks"].append(
                {
                    "api": "new_lb_rankings_after_import",
                    "status": st_rank_new,
                    "leaderboard_id": new_lb_id,
                    "count": len((rank_new_ret or {}).get("rankings") or []),
                }
            )

            st_del, _ = http_json(opener, "DELETE", f"/api/leaderboards/{new_lb_id}")
            report["checks"].append({"api": "delete_temp_leaderboard", "status": st_del, "leaderboard_id": new_lb_id})

    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
