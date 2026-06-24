import requests
import time

BASE_URL = "http://127.0.0.1:5001/api"
SESSION = requests.Session()


def register_and_login():
    username = f"local_import_{int(time.time())}"
    phone = f"135{int(time.time()) % 100000000:08d}"
    password = "password123"

    r = SESSION.post(f"{BASE_URL}/auth/register", json={"username": username, "password": password, "phone": phone})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"register failed: {r.status_code} {r.text}")

    r = SESSION.post(f"{BASE_URL}/auth/login", json={"identifier": username, "password": password})
    if r.status_code != 200:
        raise RuntimeError(f"login failed: {r.status_code} {r.text}")


def create_leaderboard():
    name = f"本地自动导入榜-{int(time.time())}"
    r = SESSION.post(f"{BASE_URL}/leaderboards/", json={"name": name, "description": "FR-03/FR-04 自动识别与排序测试"})
    if r.status_code != 201:
        raise RuntimeError(f"create leaderboard failed: {r.status_code} {r.text}")
    return r.json()["leaderboard"]["id"]


def local_scan_import(lb_id, dry_run):
    payload = {
        "leaderboard_id": lb_id,
        "task_name": "FinSP",
        "dataset_name": "FilACL18",
        "root_dir": r"d:\ProgramData\crofinben-auth-metrics-app\Results_json\SEA",
        "dataset_json_name": "FilACL18.json",
        "results_task_key": "flare_fbp",
        "dry_run": dry_run,
    }
    r = SESSION.post(f"{BASE_URL}/import/local_scan", json=payload)
    print("local_scan status:", r.status_code)
    print(r.json())
    if r.status_code not in (200, 201):
        raise RuntimeError(f"local_scan failed: {r.status_code} {r.text}")


def check_rankings(lb_id):
    params = {"task_name": "FinSP", "dataset_name": "FilACL18"}
    r = SESSION.get(f"{BASE_URL}/leaderboards/{lb_id}/rankings", params=params)
    print("rankings status:", r.status_code)
    body = r.json()
    print(body)
    if r.status_code != 200:
        raise RuntimeError(f"rankings failed: {r.status_code} {r.text}")
    if body.get("count", 0) <= 0:
        raise RuntimeError("rankings empty")
    names = [x["model_name"] for x in body.get("rankings", [])]
    if not any(n.lower().startswith("gpt") for n in names):
        raise RuntimeError("expected at least one gpt* model in rankings")


if __name__ == "__main__":
    register_and_login()
    lb_id = create_leaderboard()
    local_scan_import(lb_id, dry_run=True)
    local_scan_import(lb_id, dry_run=False)
    check_rankings(lb_id)

