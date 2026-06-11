import requests
import time
import sys

BASE = "http://127.0.0.1:8000"

r = requests.post(f"{BASE}/register", json={"email": "leadwarm9@test.com", "password": "pass123"})
r = requests.post(f"{BASE}/login", data={"username": "leadwarm9@test.com", "password": "pass123"})
token = r.json().get("access_token", "")
H = {"Authorization": f"Bearer {token}"}

errors = []

def check(cond, label, detail=""):
    if cond:
        print(f"  PASS: {label}")
    else:
        print(f"  FAIL: {label} {detail}")
        errors.append(label)

# 1. Create lead campaign with all new fields
r = requests.post(f"{BASE}/campaigns", json={
    "name": "Test Lead Cmp LW1",
    "type": "lead",
    "connection_limit": 30,
    "message_limit": 20,
    "profile_visit_limit": 10,
    "like_limit": 5,
    "comment_limit": 2,
    "delay_seconds": 0,
}, headers=H)
check(r.status_code == 200, "Create lead campaign", r.text)
cid = r.json().get("id") if r.ok else None
check(r.ok and r.json().get("type") == "lead", "Lead campaign type='lead'", r.text)

# 2. Create warmup campaign
r = requests.post(f"{BASE}/campaigns", json={
    "name": "Test Warmup Cmp LW1",
    "type": "warmup",
    "profile_visit_limit": 3,
    "like_limit": 2,
    "comment_limit": 1,
    "delay_seconds": 0,
}, headers=H)
check(r.status_code == 200, "Create warmup campaign", r.text)
wid = r.json().get("id") if r.ok else None
check(r.ok and r.json().get("type") == "warmup", "Warmup campaign type='warmup'", r.text)

# 3. Create lead with linkedin_url and campaign_id
r = requests.post(f"{BASE}/leads", json={
    "name": "Jane Doe LW",
    "company": "Acme Corp",
    "linkedin_url": "https://linkedin.com/in/janedoelw",
    "campaign_id": cid,
}, headers=H)
check(r.status_code == 200, "Create lead with linkedin_url", r.text)
lid = r.json().get("id") if r.ok else None
url_back = r.json().get("linkedin_url", "") if r.ok else ""
check(url_back == "https://linkedin.com/in/janedoelw", "Lead linkedin_url stored correctly", url_back)

# 4. Campaign stats include profile_visits/likes/comments
if cid:
    r = requests.get(f"{BASE}/campaigns/{cid}/stats", headers=H)
    check(r.status_code == 200, "Campaign stats endpoint", r.text)
    stats = r.json() if r.ok else {}
    check("profile_visits" in stats, "Stats has profile_visits", str(stats))
    check("likes" in stats, "Stats has likes", str(stats))
    check("comments" in stats, "Stats has comments", str(stats))

# 5. Start warmup campaign (routes to warmup runner in tasks.py)
if wid:
    r = requests.post(f"{BASE}/campaigns/{wid}/start", headers=H)
    check(r.status_code == 200, "Start warmup campaign", r.text)
    time.sleep(3)
    r2 = requests.get(f"{BASE}/campaigns/{wid}/stats", headers=H)
    stats2 = r2.json() if r2.ok else {}
    print(f"    Warmup stats after run: {stats2}")

# 6. Start lead campaign (routes to lead runner in tasks.py)
if cid:
    r = requests.post(f"{BASE}/campaigns/{cid}/start", headers=H)
    check(r.status_code == 200, "Start lead campaign", r.text)
    time.sleep(3)
    r2 = requests.get(f"{BASE}/campaigns/{cid}/stats", headers=H)
    stats2 = r2.json() if r2.ok else {}
    print(f"    Lead campaign stats after run: {stats2}")

# Cleanup
for campaign_id in [cid, wid]:
    if campaign_id:
        requests.post(f"{BASE}/campaigns/{campaign_id}/stop", headers=H)
        requests.delete(f"{BASE}/campaigns/{campaign_id}", headers=H)
if lid:
    requests.delete(f"{BASE}/leads/{lid}", headers=H)

print()
if errors:
    print(f"=== {len(errors)} FAILED: {errors} ===")
    sys.exit(1)
else:
    print("=== Lead/Warmup feature tests: ALL PASSED ===")
