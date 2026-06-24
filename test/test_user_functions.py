import requests
import json
import io

BASE_URL = "http://127.0.0.1:5001/api"

def test_user_flow():
    session = requests.Session()
    
    print("--- 1. Testing Registration (Phone Auth) ---")
    reg_data = {
        "username": "newuser",
        "phone": "13812345678",
        "password": "password123",
        "email": "newuser@example.com"
    }
    resp = session.post(f"{BASE_URL}/auth/register", json=reg_data)
    print(f"Register Status: {resp.status_code}, Msg: {resp.json().get('message')}")

    print("\n--- 2. Testing Login (Phone Auth) ---")
    login_data = {
        "identifier": "13812345678", # Login via phone
        "password": "password123"
    }
    resp = session.post(f"{BASE_URL}/auth/login", json=login_data)
    print(f"Login Status: {resp.status_code}, Msg: {resp.json().get('message')}")
    
    if resp.status_code == 200:
        print("\n--- 3. Testing Create Leaderboard ---")
        lb_data = {"name": "Test Leaderboard", "description": "A benchmark for LLMs"}
        resp = session.post(f"{BASE_URL}/leaderboards/", json=lb_data)
        print(f"Create LB Status: {resp.status_code}, Msg: {resp.json().get('message')}")
        lb_id = resp.json().get('leaderboard', {}).get('id')

        print("\n--- 4. Testing Logout ---")
        resp = session.post(f"{BASE_URL}/auth/logout")
        print(f"Logout Status: {resp.status_code}, Msg: {resp.json().get('message')}")

def test_admin_flow():
    session = requests.Session()
    
    print("\n--- 5. Testing Admin Login ---")
    login_data = {
        "identifier": "admin",
        "password": "123456"
    }
    resp = session.post(f"{BASE_URL}/auth/login", json=login_data)
    print(f"Admin Login Status: {resp.status_code}, Msg: {resp.json().get('message')}")

    if resp.status_code == 200:
        print("\n--- 6. Testing Admin: Get All Users ---")
        resp = session.get(f"{BASE_URL}/admin/users/")
        print(f"Get Users Status: {resp.status_code}, Count: {len(resp.json())}")

        print("\n--- 7. Testing Admin: Delete Leaderboard ---")
        # Get all LBs
        lbs = session.get(f"{BASE_URL}/leaderboards/").json()
        if lbs:
            lb_id = lbs[0]['id']
            resp = session.delete(f"{BASE_URL}/leaderboards/{lb_id}")
            print(f"Admin Delete LB Status: {resp.status_code}, Msg: {resp.json().get('message')}")

if __name__ == "__main__":
    try:
        test_user_flow()
        test_admin_flow()
    except Exception as e:
        print(f"Error: {e}")
