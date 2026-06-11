# LinkedIn Login Flow Fix — Testing Guide

**Date:** March 16, 2026  
**Purpose:** Validate the improved login waiting logic  
**Est. Time:** 15-30 minutes

---

## Pre-Test Setup

### 1. Ensure Services Are Running

```bash
# Terminal 1: Backend API
cd linkedin-backend
source venv/bin/activate
uvicorn app.main:app --reload
# Should show: "Uvicorn running on http://127.0.0.1:8000"

# Terminal 2: Frontend
cd linkedin-ui
npm run dev
# Should show: "Ready in X.XXs"

# Terminal 3: Redis (if using Celery)
redis-server

# Terminal 4: Docker Browser Gateway
docker-compose -f docker-compose-staging.yml up browser_gateway
# Should show: "Uvicorn running on 0.0.0.0:7000"
```

### 2. Check Docker Container Status

```bash
docker ps | grep browser_gateway
# Should show: boostlink_staging_browser_gateway — running
```

### 3. Verify VNC is Accessible

```bash
curl -s http://localhost:6080/vnc.html | head -20
# Should see HTML of noVNC page (not error)
```

---

## Test 1: Standard LinkedIn Login (Basic Flow)

**Goal:** Verify the 4-step wait logic works for normal login

### Steps

1. **Open Frontend**
   - Navigate to `http://localhost:3000`
   - Go to **Accounts** page
   - Click **"+ Add LinkedIn Account"**

2. **Initiate Browser Login**
   - Enter LinkedIn email: `test.account@gmail.com` (or your test account)
   - Click **"Connect LinkedIn"**
   - Wait for modal with noVNC iframe

3. **Log In via VNC**
   - Click inside the VNC iframe to focus it
   - Enter LinkedIn email
   - Click **Next**
   - Enter password
   - Click **Sign in**
   - **Tip:** Use a test account without 2FA for this first test

4. **Monitor Logs**

   **Backend logs (Terminal 1):**
   ```
   [STEP 1] Waiting for URL change to authenticated page...
   [STEP 1] ✓ URL change detected: account_id=..., url=https://www.linkedin.com/feed...
   [STEP 2] Waiting for feed page to fully load...
   [STEP 2] ✓ Network idle state reached
   [STEP 3] Waiting for authenticated UI elements...
   [STEP 3] ✓ Global navigation bar found (user is authenticated)
   [STEP 4] Waiting additional 2 seconds for page stability...
   [STEP 4] ✓ Page stability wait complete
   [LOGIN DETECTION COMPLETE] ...
   [COOKIE EXTRACTION] Total cookies found: ...
   [CRITICAL COOKIES FOUND] account_id=..., cookies=['li_at', 'JSESSIONID', ...]
   [SESSION SAVED TO DISK] ... cookies_count=...
   [LOGIN SUCCESSFUL - COMPLETE] ...
   ```

   **Browser Gateway logs (Terminal 4):**
   ```
   [STEP 1] Waiting for URL change...
   [STEP 1] ✓ URL change detected...
   Browser fingerprint: account_id=..., fingerprint_id=...
   ```

5. **Verify Success**
   - Frontend modal should show **"LinkedIn account connected"**
   - Account appears in **Accounts** list with status **"Connected"**
   - Check `/sessions/account_{id}/session.json` exists on disk

### Expected Result ✅
- Login completes **without timeout**
- All 4 steps progress without errors
- Session file created with valid cookies
- Account status updates to "connected"

---

## Test 2: Login with OTP/2FA

**Goal:** Verify 300-second timeout handles verification delays

### Setup

- Use a LinkedIn account **with 2-factor authentication enabled**
- Have your phone/authenticator app ready

### Steps

1. Click **"+ Add LinkedIn Account"**
2. Enter email, click **"Connect LinkedIn"**
3. Complete standard login (email + password)
4. **When 2FA prompt appears:** Take your time
   - The system will wait up to **5 minutes** for you to enter the code
5. Enter OTP from your phone/authenticator
6. Complete verification

### Monitor Logs

Look for:
```
[STEP 1] Waiting for URL change to authenticated page...
[STEP 1] ✓ URL change detected: account_id=..., url=https://www.linkedin.com/feed/...
```

**Should see URL change AFTER entering OTP**, not before.

### Expected Result ✅
- Even with OTP delay, login completes successfully
- No premature timeout
- Session captured after OTP verification complete

---

## Test 3: Checkpoint/Challenge Page

**Goal:** Verify checkpoint pages are handled gracefully

### What's a Checkpoint?

LinkedIn sometimes shows a "Verify it's you" page after login:
- "We noticed sign in from new location"
- "Confirm this is really you"
- Shows options: phone, email, recovery code

### Steps

1. Click **"+ Add LinkedIn Account"**
2. Complete login credentials
3. **If checkpoint appears:** Approve verification method
4. Complete checkpoint challenge

### Monitor Logs

Look for:
```
[CHECKPOINT/CHALLENGE DETECTED] account_id=... - User completed initial auth but LinkedIn requires additional verification. This is NORMAL. Proceeding to save session.
[SESSION VALIDATION SKIPPED] account_id=... - Skipping feed validation because user is on checkpoint/challenge page.
[SESSION SAVED TO DISK] ...
[LOGIN SUCCESSFUL - COMPLETE] ...
```

### Expected Result ✅
- Checkpoint is recognized as valid state
- Session is saved even though user is on checkpoint page
- No error status returned
- Login marked as "connected"

---

## Test 4: Network Timeout (Failure Case)

**Goal:** Verify timeout handling works when login doesn't complete

### Steps

1. Click **"+ Add LinkedIn Account"**
2. **DO NOT complete login** — just leave the VNC window blank
3. **Wait for 5+ minutes**

### Monitor Logs

```
[LOGIN TIMEOUT] account_id=..., timeout=300s
[TIMEOUT EXCEPTION] account_id=...: ... - Browser automation timed out waiting for login completion. User may not have completed LinkedIn verification (OTP, captcha, checkpoint). Last URL: ...
```

### Expected Result ✅
- After 5 minutes, timeout is triggered
- Error returned to frontend
- Account status set to "login_failed"
- Modal shows timeout message
- User can **"Retry"** or **"Try Again"**

---

## Test 5: Invalid Cookies (Failure Case)

**Goal:** Verify cookie validation catches incomplete auth

### Steps

1. Use **browser devtools** to manually delete `li_at` cookie before login
2. Try to log in normally
3. Monitor behavior

### Expected Result ✅
- Login appears to proceed
- When cookies are extracted, `li_at` is missing
- Error returned: "LinkedIn authentication cookie (li_at) not found"
- Session not saved
- User prompted to retry

---

## Test 6: Session Reuse (Post-Login)

**Goal:** Verify saved session works for automation

### Setup

- Complete **Test 1** first (basic login)
- Account now has valid session file

### Steps

1. Navigate to **Campaigns** page
2. Create a new campaign: `Lead Campaign` type
3. Add test leads
4. Click **Run Campaign**
5. Campaign should use saved session without requiring login again

### Monitor Logs

Automation logs should show:
```
Loading saved session for account_id=...
Session file found at /sessions/account_.../session.json
Browser loaded: authenticated (no login needed)
```

### Expected Result ✅
- Campaign runs immediately with saved session
- No VNC window opens
- Automation executes without login step
- Session reuse works as intended

---

## Test 7: Multiple Accounts Simultaneously

**Goal:** Verify concurrent logins don't interfere

### Setup

- Have 2-3 LinkedIn test accounts ready

### Steps

1. Open multiple browser windows:
   - Window A: `http://localhost:3000`
   - Window B: `http://localhost:3000`
   - Window C: `http://localhost:3000`

2. Initiate login in Window A
3. Wait for Step 1 to complete
4. Initiate login in Window B
5. Wait for both to complete

### Monitor Logs

Each session should have unique `fingerprint_id`:
```
fingerprint_id=1_1710..., account_id=1
fingerprint_id=2_1710..., account_id=2
```

### Expected Result ✅
- Both logins run concurrently without conflicts
- Cookies saved to separate session files
- No interference between sessions

---

## Debugging Checklist

If tests fail, check:

### Logs Not Showing [STEP X] Messages
- [ ] Backend is running with `--reload`
- [ ] Correct Python environment activated (`source venv/bin/activate`)
- [ ] Check for exceptions before [STEP 1] message

### Timeout on [STEP 2] (Network Idle)
- [ ] Click inside VNC iframe to focus it
- [ ] LinkedIn feed may be slow to load
- [ ] This is non-critical — should auto-skip if timeout

### Timeout on [STEP 3] (Global Nav Selector)
- [ ] On checkpoint page? — Normal, logs will say `"(non-critical) - continuing anyway"`
- [ ] Page structure may be different
- [ ] This is non-critical — should auto-skip

### No [STEP 1] Message at All
- [ ] Browser may not be launching
- [ ] Check `docker ps` — is browser_gateway running?
- [ ] Check browser_gateway logs: `docker logs boostlink_staging_browser_gateway`

### Session File Not Created
- [ ] Check directory exists: `ls -la /sessions/account_*/`
- [ ] Check Linux file permissions: `ls -la /sessions/`
- [ ] Backend may not have write permissions

### "li_at Cookie Missing" Error
- [ ] LinkedIn may have redirected back to login
- [ ] User did not complete full authentication
- [ ] Checkpoint page — normal, should continue anyway

---

## Log File Locations

### Backend Logs
```bash
# If running with Uvicorn directly:
tail -f /tmp/uvicorn.log

# Or through docker:
docker logs boostlink_staging_browser_gateway -f
```

### Browser Gateway Logs
```bash
docker logs boostlink_staging_browser_gateway -f | grep -E "\[STEP|LOGIN|COOKIE"
```

### Session Files
```bash
ls -la /sessions/
# Should show: account_1/, account_2/, etc.

ls -la /sessions/account_1/
# Should show: session.json
```

---

## Success Criteria ✅

After running all tests, you should have:

- [x] Successful logins reaching [STEP 4] without timeout
- [x] OTP/2FA delays handled gracefully
- [x] Checkpoint pages processed correctly
- [x] Timeout errors clear and actionable
- [x] Session files created with valid cookies
- [x] Saved sessions reused for automation
- [x] Multiple concurrent logins working
- [x] Detailed logs for debugging

---

## Documentation References

- **Full Fix Details:** `LOGIN_FLOW_FIX_SUMMARY.md` (this repo)
- **Architecture Docs:** `reference_docs/BROWSER_GATEWAY_SUMMARY.md`
- **Browser Gateway Setup:** `.github/copilot-instructions.md` (section 10)
- **Session Architecture:** `.github/copilot-instructions.md` (section 11)

