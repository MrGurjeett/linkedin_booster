"""Verify all 7 functional fixes."""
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
requests.post(f"{BASE}/register", json={"email": "fix7test@test.com", "password": "pass123"})
r = requests.post(f"{BASE}/login", data={"username": "fix7test@test.com", "password": "pass123"})
token = r.json().get("access_token", "")
H = {"Authorization": f"Bearer {token}"}
check("Login", token != "")

# === FIX 1+2+3: Campaign id-based endpoints ===
print("\n--- FIX 1+2+3: Campaign id-based endpoints ---")
r = requests.post(f"{BASE}/campaigns", json={"name": "fix7camp", "message": "hello"}, headers=H)
camp = r.json()
cid = camp.get("id")
check("Create campaign returns id", cid is not None)

# Start by id
r = requests.post(f"{BASE}/campaigns/{cid}/start", headers=H)
check("POST /campaigns/{id}/start => 200", r.status_code == 200)

# Double start rejected
r = requests.post(f"{BASE}/campaigns/{cid}/start", headers=H)
check("Double start => 400", r.status_code == 400)

# Stop by id
r = requests.post(f"{BASE}/campaigns/{cid}/stop", headers=H)
check("POST /campaigns/{id}/stop => 200", r.status_code == 200)

r = requests.get(f"{BASE}/campaigns", headers=H)
camp_list = r.json()
c = next((x for x in camp_list if x["id"] == cid), None)
check("Status is 'stopped' after stop", c and c["status"] == "stopped")

# Stop non-running rejected
r = requests.post(f"{BASE}/campaigns/{cid}/stop", headers=H)
check("Stop non-running => 400", r.status_code == 400)

# Resume by id
r = requests.post(f"{BASE}/campaigns/{cid}/resume", headers=H)
check("POST /campaigns/{id}/resume => 200", r.status_code == 200)

r = requests.get(f"{BASE}/campaigns", headers=H)
c = next((x for x in r.json() if x["id"] == cid), None)
check("Status is 'running' after resume", c and c["status"] == "running")

# Stop before delete
requests.post(f"{BASE}/campaigns/{cid}/stop", headers=H)

# === FIX 4: Delete campaign ===
print("\n--- FIX 4: DELETE /campaigns/{id} ---")
# Cannot delete running campaign
requests.post(f"{BASE}/campaigns/{cid}/resume", headers=H)
r = requests.delete(f"{BASE}/campaigns/{cid}", headers=H)
check("Cannot delete running campaign => 400", r.status_code == 400)

requests.post(f"{BASE}/campaigns/{cid}/stop", headers=H)
r = requests.delete(f"{BASE}/campaigns/{cid}", headers=H)
check("Delete stopped campaign => 200", r.status_code == 200)

r = requests.get(f"{BASE}/campaigns", headers=H)
check("Campaign removed from list", not any(x["id"] == cid for x in r.json()))

# Delete non-existent
r = requests.delete(f"{BASE}/campaigns/99999", headers=H)
check("Delete non-existent => 404", r.status_code == 404)

# === FIX 5: Delete lead ===
print("\n--- FIX 5: DELETE /leads/{id} ---")
r = requests.post(f"{BASE}/leads", json={"name": "Test Lead", "company": "Corp", "campaign": "x"}, headers=H)
lid = r.json().get("id")
check("Create lead returns id", lid is not None)

r = requests.delete(f"{BASE}/leads/{lid}", headers=H)
check("Delete lead => 200", r.status_code == 200)

r = requests.get(f"{BASE}/leads", headers=H)
check("Lead removed from list", not any(x["id"] == lid for x in r.json()))

r = requests.delete(f"{BASE}/leads/99999", headers=H)
check("Delete non-existent lead => 404", r.status_code == 404)

# === FIX 6: Settings (already works, just verify summary flow) ===
print("\n--- FIX 6: Settings masked summary ---")
r = requests.post(f"{BASE}/settings", json={
    "openai_api_key": "sk-secret-12345",
    "daily_connection_limit": 75,
    "daily_message_limit": 200,
    "proxy_server": "10.0.0.1:8080"
}, headers=H)
check("Save settings => 200", r.status_code == 200)

r = requests.get(f"{BASE}/settings", headers=H)
data = r.json()
check("API key masked in response", data["openai_api_key"] == "••••••••")
check("Connection limit returned", data["daily_connection_limit"] == "75")
check("Message limit returned", data["daily_message_limit"] == "200")
check("Proxy returned", data["proxy_server"] == "10.0.0.1:8080")

# === FIX 7: Dashboard stats (aggregated from activity_logs) ===
print("\n--- FIX 7: GET /dashboard/stats ---")
r = requests.get(f"{BASE}/dashboard/stats", headers=H)
check("GET /dashboard/stats => 200", r.status_code == 200)
data = r.json()
check("Has 'connections' key", "connections" in data)
check("Has 'messages' key", "messages" in data)
check("Has 'replies' key", "replies" in data)
check("connections is int", isinstance(data["connections"], int))
check("messages is int", isinstance(data["messages"], int))
check("replies is int", isinstance(data["replies"], int))

# Old per-campaign stats endpoint should be gone
r = requests.get(f"{BASE}/campaigns/somecampaign/stats", headers=H)
check("Old /campaigns/{name}/stats removed (404)", r.status_code == 404)

print(f"\n{'='*40}")
print(f"RESULTS: {PASS} PASS / {FAIL} FAIL / {PASS+FAIL} TOTAL")
print(f"{'='*40}")
