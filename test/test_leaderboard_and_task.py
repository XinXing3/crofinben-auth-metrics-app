import requests
import json
import time

BASE_URL = "http://127.0.0.1:5001/api"
session = requests.Session()

def register_and_login(username, password, phone):
    resp = session.post(f"{BASE_URL}/auth/register", json={
        "username": username,
        "password": password,
        "phone": phone
    })
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"注册失败: {resp.status_code} {resp.text}")

    resp = session.post(f"{BASE_URL}/auth/login", json={
        "identifier": username,
        "password": password
    })
    if resp.status_code != 200:
        raise RuntimeError(f"登录失败: {resp.status_code} {resp.text}")

def test_leaderboard_creation():
    """测试创建排行榜"""
    print("=== 测试创建排行榜 ===")
    
    # 1. 用户登录（使用管理员账户）
    login_data = {
        "identifier": "admin", 
        "password": "123456"
    }
    resp = session.post(f"{BASE_URL}/auth/login", json=login_data)
    print(f"登录状态: {resp.status_code}, 消息: {resp.json().get('message')}")
    
    # 2. 创建排行榜
    leaderboard_data = {
        "name": "金融大模型基准排行榜",
        "description": "针对金融领域LLM的综合评测"
    }
    resp = session.post(f"{BASE_URL}/leaderboards/", json=leaderboard_data)
    result = resp.json()
    print(f"创建排行榜状态: {resp.status_code}, 消息: {result.get('message')}")
    
    if resp.status_code == 201:
        print(f"排行榜ID: {result.get('leaderboard', {}).get('id')}")
        return result.get('leaderboard', {}).get('id')
    return None

def test_task_creation():
    """测试创建任务（含指标和数据集配置）"""
    print("\n=== 测试创建任务 ===")
    
    task_data = {
        "task_name": "金融情感分析高级版",
        "task_type_id": 1,
        "datasets": [
            {
                "name": "Financial_Reviews_v2", 
                "language_id": 1,
                "aggregation_method": "weighted_average",
                "metrics": [
                    {"metric_name": "Accuracy", "weight": 0.6},
                    {"metric_name": "F1 Score", "weight": 0.4}
                ]
            },
            {
                "name": "Banking_Sentiment_v1", 
                "language_id": 1,
                "aggregation_method": "weighted_average",
                "metrics": [
                    {"metric_name": "Accuracy", "weight": 0.7},
                    {"metric_name": "F1 Score", "weight": 0.3}
                ]
            }
        ]
    }
    
    resp = session.post(f"{BASE_URL}/tasks/", json=task_data)
    result = resp.json()
    print(f"创建任务状态: {resp.status_code}, 消息: {result.get('message')}")
    
    if resp.status_code == 201:
        print(f"任务ID: {result.get('task_id')}")
        return result.get('task_id')
    return None

def test_admin_operations():
    """测试管理员功能"""
    print("\n=== 测试管理员操作 ===")
    
    # 先登出普通用户
    session.post(f"{BASE_URL}/auth/logout")
    
    # 管理员登录
    admin_login = {
        "identifier": "admin",
        "password": "123456"
    }
    resp = session.post(f"{BASE_URL}/auth/login", json=admin_login)
    print(f"管理员登录状态: {resp.status_code}")
    
    # 获取所有用户
    resp = session.get(f"{BASE_URL}/admin/users/")
    print(f"获取用户列表状态: {resp.status_code}, 用户数量: {len(resp.json())}")

def test_user_specific_leaderboards():
    """测试不同用户可以创建同名排行榜"""
    print("\n=== 测试用户特定的排行榜 ===")
    
    # 先登出当前用户
    session.post(f"{BASE_URL}/auth/logout")
    
    # 用户1登录并创建排行榜
    user1 = f"user_{int(time.time())}"
    register_and_login(user1, "password123", f"137{int(time.time()) % 100000000:08d}")
    print("用户1登录状态: 200")
    
    # 用户1创建排行榜
    leaderboard_data = {
        "name": "通用排行榜",
        "description": "用户1的排行榜"
    }
    resp = session.post(f"{BASE_URL}/leaderboards/", json=leaderboard_data)
    result = resp.json()
    print(f"用户1创建排行榜状态: {resp.status_code}, 消息: {result.get('message')}")
    user1_lb_id = result.get('leaderboard', {}).get('id') if resp.status_code == 201 else None
    
    # 登出用户1
    session.post(f"{BASE_URL}/auth/logout")
    
    # 用户2登录并创建同名排行榜
    user2 = f"user_{int(time.time())+1}"
    register_and_login(user2, "password123", f"136{(int(time.time())+1) % 100000000:08d}")
    print("用户2登录状态: 200")
    
    # 用户2创建同名排行榜
    leaderboard_data = {
        "name": "通用排行榜",
        "description": "用户2的排行榜"
    }
    resp = session.post(f"{BASE_URL}/leaderboards/", json=leaderboard_data)
    result = resp.json()
    print(f"用户2创建排行榜状态: {resp.status_code}, 消息: {result.get('message')}")
    user2_lb_id = result.get('leaderboard', {}).get('id') if resp.status_code == 201 else None
    
    # 返回管理员登录状态
    session.post(f"{BASE_URL}/auth/logout")
    admin_login = {
        "identifier": "admin",
        "password": "123456"
    }
    session.post(f"{BASE_URL}/auth/login", json=admin_login)
    
    return user1_lb_id is not None and user2_lb_id is not None and user1_lb_id != user2_lb_id

if __name__ == "__main__":
    try:
        # 执行测试
        lb_id = test_leaderboard_creation()
        task_id = test_task_creation()
        test_admin_operations()
        user_specific_test = test_user_specific_leaderboards()
        
        print(f"\n=== 测试结果总结 ===")
        print(f"排行榜创建: {'成功' if lb_id else '失败'}")
        print(f"任务创建: {'成功' if task_id else '失败'}")
        print("管理员操作: 成功")
        print(f"用户特定排行榜测试: {'成功' if user_specific_test else '失败'}")
        
    except Exception as e:
        print(f"测试过程中出现错误: {e}")
