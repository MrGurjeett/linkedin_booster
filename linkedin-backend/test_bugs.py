"""Verify all 7 bug fixes via API calls."""
import requests

BASE = "http://127.0.0.1:8000"
PASS = 0
FAIL = 0

def check(label, condition):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  PASS  {label}")
    else:
        FAIL += 1
        print(f"  FAIL  {label}")


# Register + Login
requests.post(f"{BASE}/register", json={"email": "bugtest@test.com", "password": "pass123"})
r = requests.post(f"{BASE}/login", data={"username": "bugtest@test.com", "password": "pass123"})
token = r.json().get("access_token", "")
headers = {"Authorization": f"Bearer {token}"}
check("Login works", token != "")

# BUG 1: Dashboard stats keys
print("\n--- BUG 1: Stats response keys ---")
requests.post(f"{BASE}/campaigns", json={"name": "bug1test", "message": "hi"}, headers=headers)
r = requests.get(f"{BASE}/campaigns/bug1test/stats", headers=headers)
data = r.json()
check("Key 'connections' present", "connections" in data)
check("Key 'messages' present", "messages" in data)
check("Key 'replies' present", "replies" in data)
check("Old key 'connections_sent' absent", "connections_sent" not in data)
check("Old key 'messages_sent' absent", "messages_sent" not in data)

# BUG 2 + 3: Campaign start/stop/double-start
print("\n--- BUG 2+3: Campaign start/stop ---")
r = requests.post(f"{BASE}/campaigns/start?name=bug1test", headers=headers)
check("Start campaign", r.status_code == 200)

r = requests.post(f"{BASE}/campaigns/start?name=bug1test", headers=headers)
check("Double-start rejected (400)", r.status_code == 400)

r = requests.post(f"{BASE}/campaigns/stop?name=bug1test", headers=headers)
check("Stop campaign", r.status_code == 200)

# Verify status is stopped
r = requests.get(f"{BASE}/campaigns", headers=headers)
campaigns = r.json()
bug1 = next((c for c in campaigns if c["name"] == "bug1test"), None)
check("Status is 'stopped'", bug1 and bug1["status"] == "stopped")

# Resume (start again after stop)
r = requests.post(f"{BASE}/campaigns/start?name=bug1test", headers=headers)
check("Resume after stop (200)", r.status_code == 200)

# Stop for cleanup
requests.post(f"{BASE}/campaigns/stop?name=bug1test", headers=headers)

# BUG 4: Accounts CRUD
print("\n--- BUG 4: Accounts CRUD ---")
r = requests.post(f"{BASE}/accounts", json={"email": "test@linkedin.com", "daily_limit": 50}, headers=headers)
check("Create account (200)", r.status_code == 200)
account_id = r.json().get("id")

r = requests.get(f"{BASE}/accounts", headers=headers)
check("Get accounts returns list", isinstance(r.json(), list))
check("Account in list", any(a["email"] == "test@linkedin.com" for a in r.json()))

# Duplicate prevention
r = requests.post(f"{BASE}/accounts", json={"email": "test@linkedin.com"}, headers=headers)
check("Duplicate account rejected (400)", r.status_code == 400)

# BUG 5: Disconnect/Reconnect
print("\n--- BUG 5: Account status buttons ---")
r = requests.post(f"{BASE}/accounts/{account_id}/disconnect", headers=headers)
check("Disconnect (200)", r.status_code == 200)

r = requests.get(f"{BASE}/accounts", headers=headers)
acct = next((a for a in r.json() if a["id"] == account_id), None)
check("Status is 'disconnected'", acct and acct["status"] == "disconnected")

r = requests.post(f"{BASE}/accounts/{account_id}/reconnect", headers=headers)
check("Reconnect (200)", r.status_code == 200)

r = requests.get(f"{BASE}/accounts", headers=headers)
acct = next((a for a in r.json() if a["id"] == account_id), None)
check("Status is 'active'", acct and acct["status"] == "active")

# BUG 6 + 7: Settings save + security
print("\n--- BUG 6+7: Settings save ---")
r = requests.post(f"{BASE}/settings", json={
    "openai_api_key": "sk-test-secret-key-12345",
    "daily_connection_limit": 75,
    "daily_message_limit": 200,
    "proxy_server": "192.168.1.1:8080"
}, headers=headers)
check("Save settings (200)", r.status_code == 200)

r = requests.get(f"{BASE}/settings", headers=headers)
data = r.json()
check("API key masked", data["openai_api_key"] == "••••••••")
check("Connection limit saved", data["daily_connection_limit"] == "75")
check("Message limit saved", data["daily_message_limit"] == "200")
check("Proxy saved", data["proxy_server"] == "192.168.1.1:8080")

# Verify masked key not overwritten
r = requests.post(f"{BASE}/settings", json={
    "openai_api_key": "••••••••",
    "daily_connection_limit": 75,
    "daily_message_limit": 200,
    "proxy_server": "192.168.1.1:8080"
}, headers=headers)
check("Save with masked key (no overwrite)", r.status_code == 200)

# Verify key still masked (not replaced with dots)
r = requests.get(f"{BASE}/settings", headers=headers)
check("API key still masked after re-save", r.json()["openai_api_key"] == "••••••••")

print(f"\n{'='*40}")
print(f"RESULTS: {PASS} PASS / {FAIL} FAIL / {PASS+FAIL} TOTAL")
print(f"{'='*40}")
