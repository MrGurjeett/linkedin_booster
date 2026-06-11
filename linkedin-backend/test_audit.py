"""Quick end-to-end test for the LinkedIn AI Backend."""
import uvicorn, threading, time, urllib.request, urllib.parse, urllib.error, json

def run_server():
    uvicorn.run("app.main:app", host="127.0.0.1", port=8098, log_level="error")

t = threading.Thread(target=run_server, daemon=True)
t.start()
time.sleep(3)

BASE = "http://127.0.0.1:8098"
passed = 0
failed = 0

def test(name, fn):
    global passed, failed
    try:
        fn()
        print(f"  PASS: {name}")
        passed += 1
    except Exception as e:
        print(f"  FAIL: {name} -> {e}")
        failed += 1

# 1. Root endpoint
def test_root():
    r = urllib.request.urlopen(BASE + "/")
    data = json.loads(r.read())
    assert data["message"] == "LinkedIn AI Backend Running"

# 2. Docs page
def test_docs():
    r = urllib.request.urlopen(BASE + "/docs")
    assert r.status == 200

# 3. Register
def test_register():
    body = json.dumps({"email": "audit_test@example.com", "password": "testpass123"}).encode()
    req = urllib.request.Request(BASE + "/register", data=body, headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req)
        data = json.loads(r.read())
        assert data["message"] == "User created successfully"
    except urllib.error.HTTPError as e:
        # Already registered is OK
        assert e.code == 400

# 4. Login with form data
token = None
def test_login():
    global token
    body = urllib.parse.urlencode({"username": "audit_test@example.com", "password": "testpass123"}).encode()
    req = urllib.request.Request(BASE + "/login", data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    token = data["access_token"]

# 5. Create campaign (authenticated)
def test_create_campaign():
    body = json.dumps({"name": "AuditTest", "message": "Hello audit"}).encode()
    req = urllib.request.Request(BASE + "/campaigns", data=body, headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    try:
        r = urllib.request.urlopen(req)
        data = json.loads(r.read())
        assert data["name"] == "AuditTest"
        assert "status" in data
    except urllib.error.HTTPError:
        # Campaign may already exist from previous run
        pass

# 6. Get campaigns
def test_get_campaigns():
    req = urllib.request.Request(BASE + "/campaigns", headers={"Authorization": f"Bearer {token}"})
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    assert isinstance(data, list)
    names = [c["name"] for c in data]
    assert "AuditTest" in names
    # Check status field exists
    for c in data:
        assert "status" in c

# 7. Campaign stats
def test_campaign_stats():
    req = urllib.request.Request(BASE + "/campaigns/AuditTest/stats", headers={"Authorization": f"Bearer {token}"})
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    assert "connections_sent" in data
    assert "messages_sent" in data
    assert "replies" in data

# 8. Create lead
def test_create_lead():
    body = json.dumps({"name": "Jane Audit", "company": "AuditCo", "campaign": "AuditTest"}).encode()
    req = urllib.request.Request(BASE + "/leads", data=body, headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    assert data["name"] == "Jane Audit"

# 9. Get leads
def test_get_leads():
    req = urllib.request.Request(BASE + "/leads", headers={"Authorization": f"Bearer {token}"})
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    assert isinstance(data, list)
    assert any(l["name"] == "Jane Audit" for l in data)

# 10. Unauthenticated access blocked
def test_auth_required():
    try:
        urllib.request.urlopen(BASE + "/campaigns")
        assert False, "Should have returned 401"
    except urllib.error.HTTPError as e:
        assert e.code == 401

print("\n=== LinkedIn AI Backend Audit Tests ===\n")
test("Root endpoint", test_root)
test("Docs accessible", test_docs)
test("Register user", test_register)
test("Login (form-urlencoded)", test_login)
test("Create campaign (auth)", test_create_campaign)
test("Get campaigns (auth)", test_get_campaigns)
test("Campaign stats", test_campaign_stats)
test("Create lead (auth)", test_create_lead)
test("Get leads (auth)", test_get_leads)
test("Auth required (401)", test_auth_required)

print(f"\n=== Results: {passed} passed, {failed} failed ===\n")
