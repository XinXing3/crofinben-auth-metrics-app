import requests
import json
import io
import time
from pathlib import Path

BASE_URL = "http://127.0.0.1:5001/api"
SESSION = requests.Session()

def test_register_and_login():
    username = f"import_tester_{int(time.time())}"
    phone = f"139{int(time.time()) % 100000000:08d}"
    password = "password123"
 
    register_url = f"{BASE_URL}/auth/register"
    register_data = {
        "username": username,
        "password": password,
        "phone": phone
    }
    register_resp = SESSION.post(register_url, json=register_data)
    print(f"Register Status: {register_resp.status_code}")
    print(f"Register Response: {register_resp.json()}")
    if register_resp.status_code not in (200, 201):
        raise RuntimeError("register failed")
 
    login_url = f"{BASE_URL}/auth/login"
    login_data = {
        "identifier": username,
        "password": password
    }
    login_resp = SESSION.post(login_url, json=login_data)
    print(f"Login Status: {login_resp.status_code}")
    print(f"Login Response: {login_resp.json()}")
    if login_resp.status_code != 200:
        raise RuntimeError("login failed")
    return username
 
def test_create_leaderboard():
    url = f"{BASE_URL}/leaderboards/"
    name = f"导入测试榜-{int(time.time())}"
    data = {"name": name, "description": "FR-01 导入测试"}
    response = SESSION.post(url, json=data)
    print(f"Create Leaderboard Status: {response.status_code}")
    body = response.json()
    print(f"Create Leaderboard Response: {body}")
    if response.status_code != 201:
        raise RuntimeError(f"create leaderboard failed: {body}")
    return body["leaderboard"]["id"]

def test_import_text_dry_run(leaderboard_id):
    url = f"{BASE_URL}/import/text"
    results_text = """hf-causal-vllm (use_accelerate=True,pretrained=/gemini/pretrain/baichuan_7B_5d86e56,tokenizer=/gemini/pretrain/baichuan_7B_5d86e56,use_fast=False,max_gen_toks=1024,dtype=float16,trust_remote_code=True), limit: None, provide_description: False, num_fewshot: 0, batch_size: 8
|  Task   |Version| Metric | Value |   |Stderr|
|---------|------:|--------|------:|---|-----:|
|flare_fbp|      1|acc     | 0.0134|±  |0.0037|
|         |       |missing | 0.9402|±  |0.0076|
|         |       |f1      | 0.0228|   |      |
|         |       |macro_f1| 0.0298|   |      |
|         |       |mcc     |-0.0133|   |      |"""
    payload = {
        "leaderboard_id": leaderboard_id,
        "task_name": "FinSP",
        "dataset_name": "FilACL18",
        "model_name": "Baichuan-7B",
        "results_text": results_text,
        "dry_run": True
    }
    response = SESSION.post(url, json=payload)
    print(f"Import Text (dry_run) Status: {response.status_code}")
    print(f"Import Text (dry_run) Response: {response.json()}")
    return response.status_code
 
def test_import_json_filacl18_combo(leaderboard_id, dry_run=False):
    url = f"{BASE_URL}/import/json"
    filacl18_path = Path(r"d:\ProgramData\crofinben-auth-metrics-app\Results_json\SEA\Baichuan-7B\FilACL18.json")
    file_bytes = filacl18_path.read_bytes()
    files = {'file': ('FilACL18.json', io.BytesIO(file_bytes), 'application/json')}
 
    results_text = """hf-causal-vllm (use_accelerate=True,pretrained=/gemini/pretrain/baichuan_7B_5d86e56,tokenizer=/gemini/pretrain/baichuan_7B_5d86e56,use_fast=False,max_gen_toks=1024,dtype=float16,trust_remote_code=True), limit: None, provide_description: False, num_fewshot: 0, batch_size: 8
|  Task   |Version| Metric | Value |   |Stderr|
|---------|------:|--------|------:|---|-----:|
|flare_fbp|      1|acc     | 0.0134|±  |0.0037|
|         |       |missing | 0.9402|±  |0.0076|
|         |       |f1      | 0.0228|   |      |
|         |       |macro_f1| 0.0298|   |      |
|         |       |mcc     |-0.0133|   |      |"""
 
    form = {
        "leaderboard_id": str(leaderboard_id),
        "task_name": "FinSP",
        "dataset_name": "FilACL18",
        "model_name": "Baichuan-7B",
        "results_text": results_text,
        "dry_run": "true" if dry_run else "false",
    }
    response = SESSION.post(url, files=files, data=form)
    print(f"Import JSON (FilACL18, {'dry_run' if dry_run else 'commit'}) Status: {response.status_code}")
    print(f"Import JSON Response: {response.json()}")
    return response.status_code

def test_import_history():
    url = f"{BASE_URL}/import/history"
    response = SESSION.get(url)
    print(f"Import History Status: {response.status_code}")
    print(f"Import History Response: {response.json()}")
    return response.status_code

if __name__ == "__main__":
    try:
        print("--- Register & Login ---")
        test_register_and_login()
        lb_id = test_create_leaderboard()
        
        print("\n--- Testing Import (text dry-run) ---")
        test_import_text_dry_run(lb_id)
 
        print("\n--- Testing Import (json combo dry-run) ---")
        test_import_json_filacl18_combo(lb_id, dry_run=True)
 
        print("\n--- Testing Import (json combo commit) ---")
        test_import_json_filacl18_combo(lb_id, dry_run=False)
 
        print("\n--- Testing Import History ---")
        test_import_history()
        
    except Exception as e:
        print(f"Error: {e}")
