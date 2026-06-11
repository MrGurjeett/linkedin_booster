import requests
import time

BASE = "http://127.0.0.1:8000"
passed = 0
failed = 0
TOKEN = ""

def test(name, fn):
    global passed, failed
    try:
        fn()
        print(f"  PASS: {name}")
        passed += 1
    except Exception as e:
        print(f"  FAIL: {name} -> {type(e).__name__}: {e}")
        failed += 1

def H():
    return {"Authorization": f"Bearer {TOKEN}"}

# 1. Signup
def t_signup():
    r = requests.post(f"{BASE}/register", json={"email":"verify_cid@test.com","password":"pass123"})
    assert r.status_code in (200, 400), f"got {r.status_code}: {r.text}"
test("Signup", t_signup)

# 2. Login
def t_login():
    global TOKEN
    r = requests.post(f"{BASE}/login", data={"username":"verify_cid@test.com","password":"pass123"})
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
    TOKEN = r.json()["access_token"]
test("Login", t_login)

# 3. Create campaign
def t_create_campaign():
    global CAMP_ID, CAMP_NAME
    CAMP_NAME = f"StatsTest_{int(time.time())}"
    r = requests.post(f"{BASE}/campaigns", json={"name": CAMP_NAME, "message":"Hello!"}, headers=H())
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
    CAMP_ID = r.json()["id"]
test("Create campaign", t_create_campaign)

# 4. Campaign stats endpoint (should NOT return 422)
def t_campaign_stats_no_422():
    r = requests.get(f"{BASE}/campaigns/{CAMP_ID}/stats", headers=H())
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    d = r.json()
    assert "connections" in d, f"Missing 'connections' in {d}"
    assert "messages" in d, f"Missing 'messages' in {d}"
    assert "replies" in d, f"Missing 'replies' in {d}"
    # Stats should be 0 for a fresh campaign
    assert d["connections"] == 0
    assert d["messages"] == 0
    assert d["replies"] == 0
test("Campaign stats endpoint (no 422)", t_campaign_stats_no_422)

# 5. Dashboard stats still works
def t_dashboard_stats():
    r = requests.get(f"{BASE}/dashboard/stats", headers=H())
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
    d = r.json()
    assert "connections" in d and "messages" in d and "replies" in d
test("Dashboard stats", t_dashboard_stats)

# 6. Start campaign (creates activity_log with campaign_id)
def t_start():
    r = requests.post(f"{BASE}/campaigns/{CAMP_ID}/start", headers=H())
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
test("Start campaign", t_start)

# 7. Stop campaign
def t_stop():
    r = requests.post(f"{BASE}/campaigns/{CAMP_ID}/stop", headers=H())
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
test("Stop campaign", t_stop)

# 8. Logs endpoint returns campaign_id and campaign name
def t_logs():
    r = requests.get(f"{BASE}/logs", headers=H())
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
    data = r.json()
    assert isinstance(data, list)
    # Find logs for our campaign
    our_logs = [l for l in data if l.get("campaign_id") == CAMP_ID]
    if our_logs:
        log = our_logs[0]
        assert "campaign_id" in log, "Log missing campaign_id"
        assert "campaign" in log, "Log missing campaign name"
        assert log["campaign_id"] == CAMP_ID
        assert log["campaign"] == CAMP_NAME
test("Logs have campaign_id + name", t_logs)

# 9. Campaign stats after activity
def t_stats_after():
    r = requests.get(f"{BASE}/campaigns/{CAMP_ID}/stats", headers=H())
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
    d = r.json()
    assert isinstance(d["connections"], int)
    assert isinstance(d["messages"], int)
    assert isinstance(d["replies"], int)
test("Campaign stats after activity", t_stats_after)

# 10. List campaigns
def t_list():
    r = requests.get(f"{BASE}/campaigns", headers=H())
    assert r.status_code == 200
    assert isinstance(r.json(), list)
test("List campaigns", t_list)

# 11. Create lead
def t_create_lead():
    global LEAD_ID
    r = requests.post(f"{BASE}/leads", json={"name":"TestLead","company":"Co","campaign":CAMP_NAME}, headers=H())
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
    LEAD_ID = r.json()["id"]
test("Create lead", t_create_lead)

# 12. Delete lead
def t_delete_lead():
    r = requests.delete(f"{BASE}/leads/{LEAD_ID}", headers=H())
    assert r.status_code == 200
test("Delete lead", t_delete_lead)

# 13. Create account
def t_create_account():
    global ACCT_ID
    unique_email = f"acct_{int(time.time())}@test.com"
    r = requests.post(f"{BASE}/accounts", json={"email":unique_email,"status":"connected","daily_limit":50}, headers=H())
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
    ACCT_ID = r.json()["id"]
test("Create account", t_create_account)

# 14. Save settings
def t_save_settings():
    r = requests.post(f"{BASE}/settings", json={
        "openai_api_key":"sk-test-verify",
        "daily_connection_limit":80,
        "daily_message_limit":120,
        "proxy_server":"1.2.3.4:8080",
        "action_delay_seconds":25
    }, headers=H())
    assert r.status_code == 200
test("Save settings", t_save_settings)

# 15. Get settings
def t_get_settings():
    r = requests.get(f"{BASE}/settings", headers=H())
    assert r.status_code == 200
    d = r.json()
    assert d.get("action_delay_seconds") == "25"
test("Get settings", t_get_settings)

# 16. Resume campaign
def t_resume():
    r = requests.post(f"{BASE}/campaigns/{CAMP_ID}/resume", headers=H())
    assert r.status_code == 200
test("Resume campaign", t_resume)

# 17. Stop for delete
def t_stop2():
    r = requests.post(f"{BASE}/campaigns/{CAMP_ID}/stop", headers=H())
    assert r.status_code == 200
test("Stop for delete", t_stop2)

# 18. Delete campaign
def t_delete_campaign():
    r = requests.delete(f"{BASE}/campaigns/{CAMP_ID}", headers=H())
    assert r.status_code == 200
test("Delete campaign", t_delete_campaign)

# 19. Auth guard
def t_no_auth():
    r = requests.get(f"{BASE}/campaigns")
    assert r.status_code == 401
test("Auth guard (no token)", t_no_auth)

# 20. Stats for nonexistent campaign returns 404
def t_stats_404():
    r = requests.get(f"{BASE}/campaigns/999999/stats", headers=H())
    assert r.status_code == 404
test("Stats for missing campaign = 404", t_stats_404)

print(f"\n=== {passed} passed, {failed} failed out of {passed+failed} tests ===")
