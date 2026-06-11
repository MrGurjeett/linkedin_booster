import requests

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

def t_signup():
    r = requests.post(f"{BASE}/register", json={"email":"verify7@test.com","password":"pass123"})
    assert r.status_code in (200, 400), f"got {r.status_code}: {r.text}"
test("Signup", t_signup)

def t_login():
    global TOKEN
    r = requests.post(f"{BASE}/login", data={"username":"verify7@test.com","password":"pass123"})
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
    TOKEN = r.json()["access_token"]
test("Login", t_login)

def t_create_campaign():
    global CAMP_ID
    r = requests.post(f"{BASE}/campaigns", json={"name":"VerifyCamp7","message":"Hello!"}, headers=H())
    assert r.status_code == 200
    CAMP_ID = r.json()["id"]
test("Create campaign", t_create_campaign)

def t_list_campaigns():
    r = requests.get(f"{BASE}/campaigns", headers=H())
    assert r.status_code == 200
    assert isinstance(r.json(), list)
test("List campaigns", t_list_campaigns)

def t_campaign_stats():
    r = requests.get(f"{BASE}/campaigns/{CAMP_ID}/stats", headers=H())
    assert r.status_code == 200
    d = r.json()
    assert "connections" in d and "messages" in d and "replies" in d
test("Campaign stats endpoint", t_campaign_stats)

def t_dashboard_stats():
    r = requests.get(f"{BASE}/dashboard/stats", headers=H())
    assert r.status_code == 200
    d = r.json()
    assert "connections" in d and "messages" in d and "replies" in d
test("Dashboard stats", t_dashboard_stats)

def t_logs():
    r = requests.get(f"{BASE}/logs", headers=H())
    assert r.status_code == 200
    assert isinstance(r.json(), list)
test("Logs endpoint", t_logs)

def t_create_lead():
    global LEAD_ID
    r = requests.post(f"{BASE}/leads", json={"name":"TestLead","company":"Co","campaign":"VerifyCamp7"}, headers=H())
    assert r.status_code == 200
    LEAD_ID = r.json()["id"]
test("Create lead", t_create_lead)

def t_list_leads():
    r = requests.get(f"{BASE}/leads", headers=H())
    assert r.status_code == 200
test("List leads", t_list_leads)

def t_delete_lead():
    r = requests.delete(f"{BASE}/leads/{LEAD_ID}", headers=H())
    assert r.status_code == 200
test("Delete lead", t_delete_lead)

def t_create_account():
    global ACCT_ID
    import time
    unique_email = f"acct_{int(time.time())}@test.com"
    r = requests.post(f"{BASE}/accounts", json={"email":unique_email,"status":"connected","daily_limit":50}, headers=H())
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
    ACCT_ID = r.json()["id"]
test("Create account", t_create_account)

def t_list_accounts():
    r = requests.get(f"{BASE}/accounts", headers=H())
    assert r.status_code == 200
test("List accounts", t_list_accounts)

def t_disconnect():
    r = requests.post(f"{BASE}/accounts/{ACCT_ID}/disconnect", headers=H())
    assert r.status_code == 200
    assert "disconnected" in r.json().get("message", "").lower() or r.json().get("status") == "disconnected"
test("Disconnect account", t_disconnect)

def t_reconnect():
    r = requests.post(f"{BASE}/accounts/{ACCT_ID}/reconnect", headers=H())
    assert r.status_code == 200
    assert "reconnected" in r.json().get("message", "").lower() or r.json().get("status") == "connected"
test("Reconnect account", t_reconnect)

def t_save_settings():
    r = requests.post(f"{BASE}/settings", json={
        "openai_api_key":"sk-test-verify",
        "daily_connection_limit":80,
        "daily_message_limit":120,
        "proxy_server":"1.2.3.4:8080",
        "action_delay_seconds":25
    }, headers=H())
    assert r.status_code == 200
test("Save settings with action_delay", t_save_settings)

def t_get_settings():
    r = requests.get(f"{BASE}/settings", headers=H())
    assert r.status_code == 200
    d = r.json()
    assert d.get("action_delay_seconds") == "25"
    # Key should be masked (either *** or bullet chars)
    key_val = d.get("openai_api_key", "")
    assert key_val != "sk-test-verify", "API key should be masked"
test("Get settings (action_delay + masked key)", t_get_settings)

def t_start():
    r = requests.post(f"{BASE}/campaigns/{CAMP_ID}/start", headers=H())
    assert r.status_code == 200
test("Start campaign", t_start)

def t_stop():
    r = requests.post(f"{BASE}/campaigns/{CAMP_ID}/stop", headers=H())
    assert r.status_code == 200
test("Stop campaign", t_stop)

def t_resume():
    r = requests.post(f"{BASE}/campaigns/{CAMP_ID}/resume", headers=H())
    assert r.status_code == 200
test("Resume campaign", t_resume)

def t_stop2():
    r = requests.post(f"{BASE}/campaigns/{CAMP_ID}/stop", headers=H())
    assert r.status_code == 200
test("Stop for delete", t_stop2)

def t_delete_campaign():
    r = requests.delete(f"{BASE}/campaigns/{CAMP_ID}", headers=H())
    assert r.status_code == 200
test("Delete campaign", t_delete_campaign)

def t_no_auth():
    r = requests.get(f"{BASE}/campaigns")
    assert r.status_code == 401
test("Auth guard (no token)", t_no_auth)

def t_logs_after():
    r = requests.get(f"{BASE}/logs", headers=H())
    assert r.status_code == 200
test("Logs after activity", t_logs_after)

print(f"\n=== {passed} passed, {failed} failed out of {passed+failed} tests ===")
