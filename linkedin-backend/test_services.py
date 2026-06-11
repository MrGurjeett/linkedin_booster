"""
Service integration test — verifies every backend API endpoint.
"""
import urllib.request
import urllib.parse
import json

BASE = "http://127.0.0.1:8000"


def get(path, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    req = urllib.request.Request(f"{BASE}{path}", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def post(path, data=None, token=None, form=False):
    if form:
        body = urllib.parse.urlencode(data).encode()
        ct = "application/x-www-form-urlencoded"
    else:
        body = json.dumps(data or {}).encode()
        ct = "application/json"
    headers = {"Content-Type": ct}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{BASE}{path}", data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def delete(path, token):
    headers = {"Authorization": f"Bearer {token}"}
    req = urllib.request.Request(f"{BASE}{path}", headers=headers, method="DELETE")
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def put(path, data, token):
    body = json.dumps(data).encode()
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    req = urllib.request.Request(f"{BASE}{path}", data=body, headers=headers, method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


results = {}

# 1. Health
s, d = get("/")
results["GET /"] = ("✅" if s == 200 else "❌", s, str(d)[:60])

# 2. Register (200 = created, 400 = already exists — both ok)
s, d = post("/register", {"email": "svctest@example.com", "password": "Test1234"})
results["POST /register"] = ("✅" if s in (200, 400) else "❌", s, str(d)[:60])

# 3. Login
s, d = post("/login", {"username": "svctest@example.com", "password": "Test1234"}, form=True)
token = d.get("access_token", "")
results["POST /login"] = ("✅" if s == 200 and token else "❌", s, "token=" + token[:30] + "...")

# 4. Auth guard — no token should give 401
s, d = get("/campaigns")
results["GET /campaigns (no auth → 401)"] = ("✅" if s == 401 else "❌", s, str(d)[:60])

# 5. Dashboard stats
s, d = get("/dashboard/stats", token)
results["GET /dashboard/stats"] = ("✅" if s == 200 else "❌", s, str(d)[:60])

# 6. Campaigns list
s, d = get("/campaigns", token)
results["GET /campaigns"] = ("✅" if s == 200 else "❌", s, f"{len(d)} campaigns")

# 7. Create campaign
s, d = post("/campaigns", {"name": "SVC_TEST_CAMP", "message": "hi", "type": "lead"}, token)
results["POST /campaigns"] = ("✅" if s == 200 else "❌", s, str(d)[:60])
new_camp_id = d.get("id") if s == 200 else None

# 8. Campaign stats for known campaign
s, d = get("/campaigns/34/stats", token)
results["GET /campaigns/34/stats"] = ("✅" if s == 200 else "❌", s, str(d)[:60])

# 9. Start campaign (may fail if already running — 400 is ok)
s, d = post("/campaigns/34/start", token=token)
results["POST /campaigns/34/start"] = ("✅" if s in (200, 400) else "❌", s, str(d)[:60])

# 10. Stop campaign
s, d = post("/campaigns/34/stop", token=token)
results["POST /campaigns/34/stop"] = ("✅" if s in (200, 400) else "❌", s, str(d)[:60])

# 11. Delete test campaign
if new_camp_id:
    s, d = delete(f"/campaigns/{new_camp_id}", token)
    results[f"DELETE /campaigns/{new_camp_id}"] = ("✅" if s == 200 else "❌", s, str(d)[:60])

# 12. Leads list
s, d = get("/leads", token)
results["GET /leads"] = ("✅" if s == 200 else "❌", s,
    f"{len(d)} leads, last_action={d[-1].get('last_action') if d else 'n/a'}")

# 13. Leads filtered
s, d = get("/leads?campaign_id=34", token)
results["GET /leads?campaign_id=34"] = ("✅" if s == 200 else "❌", s, f"{len(d)} leads")

# 14. Create lead
s, d = post("/leads", {
    "name": "SvcTest Lead", "company": "TestCo",
    "campaign": "test", "linkedin_url": "https://linkedin.com/in/svctest"
}, token)
results["POST /leads"] = ("✅" if s == 200 else "❌", s, str(d)[:60])
new_lead_id = d.get("id") if s == 200 else None

# 15. PUT /leads/{id}
if new_lead_id:
    s, d = put(f"/leads/{new_lead_id}", {"status": "contacted", "last_action": "profile_visited"}, token)
    results[f"PUT /leads/{new_lead_id}"] = ("✅" if s == 200 else "❌", s, str(d)[:60])

# 16. DELETE lead
if new_lead_id:
    s, d = delete(f"/leads/{new_lead_id}", token)
    results[f"DELETE /leads/{new_lead_id}"] = ("✅" if s == 200 else "❌", s, str(d)[:60])

# 17. Accounts list
s, d = get("/accounts", token)
results["GET /accounts"] = ("✅" if s == 200 else "❌", s, f"{len(d)} accounts")

# 18. Create account
s, d = post("/accounts", {"email": "svctest_acc@example.com", "daily_limit": 50}, token)
results["POST /accounts"] = ("✅" if s in (200, 400) else "❌", s, str(d)[:60])
new_acc_id = d.get("id") if s == 200 else None

# 19. Disconnect
if new_acc_id:
    s, d = post(f"/accounts/{new_acc_id}/disconnect", token=token)
    results[f"POST /accounts/{new_acc_id}/disconnect"] = ("✅" if s == 200 else "❌", s, str(d)[:60])

# 20. Reconnect
if new_acc_id:
    s, d = post(f"/accounts/{new_acc_id}/reconnect", token=token)
    results[f"POST /accounts/{new_acc_id}/reconnect"] = ("✅" if s == 200 else "❌", s, str(d)[:60])

# 21. Settings GET
s, d = get("/settings", token)
results["GET /settings"] = ("✅" if s == 200 else "❌", s, str(d)[:60])

# 22. Settings POST
s, d = post("/settings", {"openai_api_key": "svc-test-key", "daily_connection_limit": 10}, token)
results["POST /settings"] = ("✅" if s == 200 else "❌", s, str(d)[:60])

# 23. Logs GET
s, d = get("/logs", token)
results["GET /logs"] = ("✅" if s == 200 else "❌", s, f"{len(d)} entries")

# 24. POST /logs — no auth (internal endpoint)
s, d = post("/logs", {"campaign_id": 34, "action": "svc_test", "target": "service_test", "status": "ok"})
results["POST /logs (no auth)"] = ("✅" if s == 201 else "❌", s, str(d)[:60])

# 25. POST /logs — wrong schema should 422
s, d = post("/logs", {"bad_field": "oops"})
results["POST /logs (bad schema → 422)"] = ("✅" if s == 422 else "❌", s, str(d)[:60])

# 26. Non-existent campaign 404
s, d = get("/campaigns/99999/stats", token)
results["GET /campaigns/99999/stats (→ 404)"] = ("✅" if s == 404 else "❌", s, str(d)[:60])


# ---------- REPORT ----------
print()
print("=" * 72)
print(f"  {'ENDPOINT':<45} {'STATUS':<5} HTTP")
print("=" * 72)
for k, (icon, code, detail) in results.items():
    print(f"  {icon} {k:<44} {str(code):<5} {detail}")

passed = sum(1 for icon, _, _ in results.values() if icon == "✅")
failed = sum(1 for icon, _, _ in results.values() if icon == "❌")
print("=" * 72)
print(f"  PASSED: {passed}/{passed + failed}   FAILED: {failed}")
print("=" * 72)
