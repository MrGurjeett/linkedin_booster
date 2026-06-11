"""
Runtime Verification Checklist — LinkedIn AI SaaS Platform
Starts uvicorn, runs all checks, produces a PASS/FAIL report.
"""
import uvicorn, threading, time, urllib.request, urllib.parse, urllib.error, json, subprocess, sys, os

PORT = 8077
BASE = f"http://127.0.0.1:{PORT}"
results = []

def record(name, passed, detail=""):
    results.append((name, passed, detail))
    tag = "PASS" if passed else "FAIL"
    msg = f"  [{tag}] {name}"
    if detail:
        msg += f"  —  {detail}"
    print(msg)

# ────────────────────────────────────────────
# 1. START FASTAPI SERVER
# ────────────────────────────────────────────
print("\n" + "=" * 60)
print("  RUNTIME VERIFICATION — LinkedIn AI Platform")
print("=" * 60)

print("\n[1] FastAPI Server Startup")
def run_server():
    uvicorn.run("app.main:app", host="127.0.0.1", port=PORT, log_level="warning")

server_thread = threading.Thread(target=run_server, daemon=True)
server_thread.start()
time.sleep(3)

try:
    r = urllib.request.urlopen(f"{BASE}/")
    data = json.loads(r.read())
    record("uvicorn starts and serves requests", True, data.get("message", ""))
except Exception as e:
    record("uvicorn starts and serves requests", False, str(e))

try:
    r = urllib.request.urlopen(f"{BASE}/docs")
    record("Swagger /docs accessible", r.status == 200)
except Exception as e:
    record("Swagger /docs accessible", False, str(e))

# ────────────────────────────────────────────
# 2. POSTGRESQL CONNECTION + TABLES
# ────────────────────────────────────────────
print("\n[2] PostgreSQL Connection & Tables")

try:
    out = subprocess.run(["pg_isready"], capture_output=True, text=True, timeout=5)
    record("PostgreSQL is running", out.returncode == 0, out.stdout.strip())
except Exception as e:
    record("PostgreSQL is running", False, str(e))

required_tables = ["users", "campaigns", "leads", "activity_logs"]
try:
    out = subprocess.run(
        ["psql", "-d", "linkedin_automation", "-A", "-t", "-c",
         "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename;"],
        capture_output=True, text=True, timeout=5, env={**os.environ, "PAGER": "cat"}
    )
    found = [t.strip() for t in out.stdout.strip().splitlines() if t.strip()]
    for t in required_tables:
        record(f"Table '{t}' exists", t in found, f"found={found}")
except Exception as e:
    for t in required_tables:
        record(f"Table '{t}' exists", False, str(e))

# Check campaigns.status column
try:
    out = subprocess.run(
        ["psql", "-d", "linkedin_automation", "-A", "-t", "-c",
         "SELECT column_name FROM information_schema.columns WHERE table_name='campaigns';"],
        capture_output=True, text=True, timeout=5, env={**os.environ, "PAGER": "cat"}
    )
    cols = [c.strip() for c in out.stdout.strip().splitlines() if c.strip()]
    record("campaigns.status column exists", "status" in cols, f"columns: {cols}")
except Exception as e:
    record("campaigns.status column exists", False, str(e))

# ────────────────────────────────────────────
# 3. AUTHENTICATION FLOW
# ────────────────────────────────────────────
print("\n[3] Authentication Flow")

test_email = f"runtime_test_{int(time.time())}@test.com"
test_pass = "RuntimePass123"

# Register
try:
    body = json.dumps({"email": test_email, "password": test_pass}).encode()
    req = urllib.request.Request(f"{BASE}/register", data=body, headers={"Content-Type": "application/json"})
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    record("POST /register creates user", data.get("message") == "User created successfully", data.get("message"))
except urllib.error.HTTPError as e:
    record("POST /register creates user", False, f"HTTP {e.code}: {e.read().decode()}")
except Exception as e:
    record("POST /register creates user", False, str(e))

# Duplicate register
try:
    body = json.dumps({"email": test_email, "password": test_pass}).encode()
    req = urllib.request.Request(f"{BASE}/register", data=body, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req)
    record("POST /register rejects duplicate email", False, "Should have returned 400")
except urllib.error.HTTPError as e:
    record("POST /register rejects duplicate email", e.code == 400, f"HTTP {e.code}")
except Exception as e:
    record("POST /register rejects duplicate email", False, str(e))

# Login with form data
token = None
try:
    body = urllib.parse.urlencode({"username": test_email, "password": test_pass}).encode()
    req = urllib.request.Request(f"{BASE}/login", data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    has_token = "access_token" in data
    correct_type = data.get("token_type") == "bearer"
    token = data.get("access_token")
    record("POST /login returns access_token", has_token and correct_type, f"token_type={data.get('token_type')}")
except urllib.error.HTTPError as e:
    record("POST /login returns access_token", False, f"HTTP {e.code}: {e.read().decode()}")
except Exception as e:
    record("POST /login returns access_token", False, str(e))

# Wrong password
try:
    body = urllib.parse.urlencode({"username": test_email, "password": "wrongpass"}).encode()
    req = urllib.request.Request(f"{BASE}/login", data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    urllib.request.urlopen(req)
    record("POST /login rejects bad password", False, "Should have returned 401")
except urllib.error.HTTPError as e:
    record("POST /login rejects bad password", e.code == 401, f"HTTP {e.code}")
except Exception as e:
    record("POST /login rejects bad password", False, str(e))

# ────────────────────────────────────────────
# 4. ROUTE PROTECTION (401 without token)
# ────────────────────────────────────────────
print("\n[4] Route Protection (401 without token)")

for endpoint in ["/campaigns", "/leads"]:
    try:
        urllib.request.urlopen(f"{BASE}{endpoint}")
        record(f"GET {endpoint} requires auth", False, "Returned 200 without token")
    except urllib.error.HTTPError as e:
        record(f"GET {endpoint} requires auth", e.code == 401, f"HTTP {e.code}")
    except Exception as e:
        record(f"GET {endpoint} requires auth", False, str(e))

# ────────────────────────────────────────────
# 5. CAMPAIGN API
# ────────────────────────────────────────────
print("\n[5] Campaign API")

auth_header = {"Authorization": f"Bearer {token}"} if token else {}
campaign_name = f"RuntimeCampaign_{int(time.time())}"

# Create campaign
try:
    body = json.dumps({"name": campaign_name, "message": "Runtime test message"}).encode()
    req = urllib.request.Request(f"{BASE}/campaigns", data=body,
                                headers={**auth_header, "Content-Type": "application/json"})
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    campaign_id = data.get("id")
    record("POST /campaigns creates campaign", data.get("name") == campaign_name, f"name={data.get('name')}, id={campaign_id}, status={data.get('status')}")
except Exception as e:
    campaign_id = None
    record("POST /campaigns creates campaign", False, str(e))

# Fetch campaigns
try:
    req = urllib.request.Request(f"{BASE}/campaigns", headers=auth_header)
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    found = any(c["name"] == campaign_name for c in data)
    has_status = all("status" in c for c in data)
    record("GET /campaigns returns list with status field", found and has_status, f"count={len(data)}, has_status={has_status}")
except Exception as e:
    record("GET /campaigns returns list with status field", False, str(e))

# Start campaign
try:
    req = urllib.request.Request(
        f"{BASE}/campaigns/{campaign_id}/start",
        data=b"", headers=auth_header, method="POST")
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    record("POST /campaigns/{id}/start dispatches task", "started" in data.get("message", "").lower(), data.get("message"))
except Exception as e:
    record("POST /campaigns/{id}/start dispatches task", False, str(e))

# Verify status changed to running
try:
    req = urllib.request.Request(f"{BASE}/campaigns", headers=auth_header)
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    camp = next((c for c in data if c["name"] == campaign_name), None)
    record("Campaign status updated to 'running'", camp and camp.get("status") == "running", f"status={camp.get('status') if camp else 'not found'}")
except Exception as e:
    record("Campaign status updated to 'running'", False, str(e))

# Start nonexistent campaign → 404
try:
    req = urllib.request.Request(
        f"{BASE}/campaigns/start?name=nonexistent_campaign_xyz",
        data=b"", headers=auth_header, method="POST")
    urllib.request.urlopen(req)
    record("POST /campaigns/start unknown name → 404", False, "Should have returned 404")
except urllib.error.HTTPError as e:
    record("POST /campaigns/start unknown name → 404", e.code == 404, f"HTTP {e.code}")
except Exception as e:
    record("POST /campaigns/start unknown name → 404", False, str(e))

# ────────────────────────────────────────────
# 6. LEADS API
# ────────────────────────────────────────────
print("\n[6] Leads API")

lead_name = f"RuntimeLead_{int(time.time())}"

try:
    body = json.dumps({"name": lead_name, "company": "TestCorp", "campaign": campaign_name}).encode()
    req = urllib.request.Request(f"{BASE}/leads", data=body,
                                headers={**auth_header, "Content-Type": "application/json"})
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    record("POST /leads creates lead", data.get("name") == lead_name, f"name={data.get('name')}")
except Exception as e:
    record("POST /leads creates lead", False, str(e))

try:
    req = urllib.request.Request(f"{BASE}/leads", headers=auth_header)
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    found = any(l["name"] == lead_name for l in data)
    record("GET /leads returns list", found, f"count={len(data)}")
except Exception as e:
    record("GET /leads returns list", False, str(e))

# ────────────────────────────────────────────
# 7. CAMPAIGN STATS ENDPOINT
# ────────────────────────────────────────────
print("\n[7] Campaign Stats")

try:
    req = urllib.request.Request(
        f"{BASE}/campaigns/{campaign_id}/stats",
        headers=auth_header)
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    has_keys = all(k in data for k in ["connections", "messages", "replies"])
    record("GET /campaigns/{id}/stats returns counts", has_keys, json.dumps(data))
except Exception as e:
    record("GET /campaigns/{id}/stats returns counts", False, str(e))

# ────────────────────────────────────────────
# 8. ACTIVITY LOGGING (direct DB check)
# ────────────────────────────────────────────
print("\n[8] Activity Logging (DB write)")

try:
    # Import and call log_activity directly
    sys.path.insert(0, os.getcwd())
    from app.services.logger import log_activity
    log_activity(campaign_id, "connection_sent", "test_target", "success")
    log_activity(campaign_id, "message_sent", "test_target", "success")
    log_activity(campaign_id, "reply_received", "test_target", "success")

    out = subprocess.run(
        ["psql", "-d", "linkedin_automation", "-A", "-t", "-c",
         f"SELECT count(*) FROM activity_logs WHERE campaign_id={campaign_id};"],
        capture_output=True, text=True, timeout=5, env={**os.environ, "PAGER": "cat"}
    )
    count_str = out.stdout.strip().splitlines()[-1].strip() if out.stdout.strip() else "0"
    count = int(count_str)
    record("log_activity() writes to activity_logs", count >= 3, f"rows={count}")
except Exception as e:
    record("log_activity() writes to activity_logs", False, str(e))

# Now re-check stats to see if they reflect the logs
try:
    req = urllib.request.Request(
        f"{BASE}/campaigns/{campaign_id}/stats",
        headers=auth_header)
    r = urllib.request.urlopen(req)
    data = json.loads(r.read())
    ok = data["connections"] >= 1 and data["messages"] >= 1 and data["replies"] >= 1
    record("Stats reflect activity log counts", ok, json.dumps(data))
except Exception as e:
    record("Stats reflect activity log counts", False, str(e))

# ────────────────────────────────────────────
# 9. REDIS CHECK
# ────────────────────────────────────────────
print("\n[9] Redis")

try:
    out = subprocess.run(["redis-cli", "ping"], capture_output=True, text=True, timeout=5)
    record("Redis server responds to PING", out.stdout.strip() == "PONG", out.stdout.strip())
except Exception as e:
    record("Redis server responds to PING", False, str(e))

# ────────────────────────────────────────────
# 10. CELERY WORKER (config check)
# ────────────────────────────────────────────
print("\n[10] Celery Worker Configuration")

try:
    from app.celery_worker import celery as celery_app
    broker = celery_app.conf.broker_url
    includes = celery_app.conf.include
    record("Celery broker configured", "redis://localhost:6379" in (broker or ""), f"broker={broker}")
    record("Celery includes app.tasks", "app.tasks" in (includes or []), f"include={includes}")
except Exception as e:
    record("Celery configuration", False, str(e))

try:
    from app.tasks import run_campaign as rc
    record("run_campaign task importable", callable(rc), f"task_name={rc.name}")
except Exception as e:
    record("run_campaign task importable", False, str(e))

# ────────────────────────────────────────────
# 11. CORS CHECK
# ────────────────────────────────────────────
print("\n[11] CORS")

for origin in ["http://localhost:3000", "http://127.0.0.1:3000"]:
    try:
        req = urllib.request.Request(f"{BASE}/", method="OPTIONS",
                                    headers={"Origin": origin,
                                             "Access-Control-Request-Method": "GET"})
        r = urllib.request.urlopen(req)
        acao = r.headers.get("access-control-allow-origin", "")
        record(f"CORS allows {origin}", origin in acao, f"ACAO={acao}")
    except Exception as e:
        record(f"CORS allows {origin}", False, str(e))

# ────────────────────────────────────────────
# 12. FRONTEND CHECK (build/config)
# ────────────────────────────────────────────
print("\n[12] Frontend Configuration")

ui_dir = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "linkedin-ui"))
pages = [
    "src/app/page.tsx",
    "src/app/login/page.tsx",
    "src/app/dashboard/page.tsx",
    "src/app/campaigns/page.tsx",
    "src/app/leads/page.tsx",
    "src/app/accounts/page.tsx",
    "src/app/settings/page.tsx",
]
for p in pages:
    full = os.path.join(ui_dir, p)
    record(f"Frontend page exists: {p}", os.path.isfile(full))

# Check login page calls correct endpoint
try:
    with open(os.path.join(ui_dir, "src/app/login/page.tsx")) as f:
        content = f.read()
    has_url = "http://127.0.0.1:8000/login" in content
    has_form = "application/x-www-form-urlencoded" in content
    has_localstorage = 'localStorage.setItem("token"' in content
    has_redirect = 'router.push("/dashboard")' in content
    record("Login calls POST /login with form-urlencoded", has_url and has_form)
    record("Login stores token in localStorage", has_localstorage)
    record("Login redirects to /dashboard", has_redirect)
except Exception as e:
    record("Login page check", False, str(e))

# Check protected routes redirect
for page_path in ["src/app/dashboard/page.tsx", "src/app/campaigns/page.tsx",
                  "src/app/leads/page.tsx", "src/app/accounts/page.tsx",
                  "src/app/settings/page.tsx"]:
    try:
        with open(os.path.join(ui_dir, page_path)) as f:
            content = f.read()
        has_guard = 'localStorage.getItem("token")' in content and 'router.push("/login")' in content
        short = page_path.split("/")[-2]
        record(f"/{short} redirects to /login if no token", has_guard)
    except Exception as e:
        record(f"Route guard in {page_path}", False, str(e))

# Check dashboard fetches stats
try:
    with open(os.path.join(ui_dir, "src/app/dashboard/page.tsx")) as f:
        content = f.read()
    has_stats = "/stats" in content
    has_cards = "connections_sent" in content and "messages_sent" in content and "replies" in content
    record("Dashboard fetches /campaigns/{name}/stats", has_stats)
    record("Dashboard renders stat cards", has_cards)
except Exception as e:
    record("Dashboard check", False, str(e))

# ────────────────────────────────────────────
# CLEANUP TEST DATA
# ────────────────────────────────────────────
try:
    subprocess.run(
        ["psql", "-d", "linkedin_automation", "-A", "-t", "-c",
         f"DELETE FROM activity_logs WHERE campaign_id={campaign_id};"
         f"DELETE FROM leads WHERE name='{lead_name}';"
         f"DELETE FROM campaigns WHERE name='{campaign_name}';"
         f"DELETE FROM users WHERE email='{test_email}';"],
        capture_output=True, text=True, timeout=5, env={**os.environ, "PAGER": "cat"}
    )
except:
    pass

# ────────────────────────────────────────────
# FINAL REPORT
# ────────────────────────────────────────────
print("\n" + "=" * 60)
total = len(results)
passed = sum(1 for _, p, _ in results if p)
failed = sum(1 for _, p, _ in results if not p)

if failed > 0:
    print("\n  FAILED CHECKS:")
    for name, ok, detail in results:
        if not ok:
            print(f"    ✗ {name}")
            if detail:
                print(f"      → {detail}")

print(f"\n  TOTAL: {total}  |  PASS: {passed}  |  FAIL: {failed}")
if failed == 0:
    print("  ✅ ALL RUNTIME CHECKS PASSED")
else:
    print(f"  ⚠️  {failed} CHECK(S) NEED ATTENTION")
print("=" * 60 + "\n")
