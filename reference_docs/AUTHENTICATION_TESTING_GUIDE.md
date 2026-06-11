# Authentication Flow - Quick Testing Guide

## Prerequisites
- Backend running on http://localhost:8000
- Frontend running on http://localhost:3000
- PostgreSQL and Redis running

---

## Test 1: Login and Token Storage

```
1. Open browser DevTools (F12)
2. Go to Application tab → Storage → LocalStorage → http://localhost:3000
3. Note: localStorage should be EMPTY initially

4. Go to http://localhost:3000 → See "BoostLink" login page
5. Enter valid credentials:
   - Email: test@example.com
   - Password: testpass123

6. Click "Sign In"
   ✓ If successful → Redirected to /dashboard
   ✓ localStorage should now have:
     - "token": "eyJ0eXAi..." (JWT token)
     - "user": {...user object...}

7. If login fails → Check browser console for error message
```

---

## Test 2: Verify Token is Sent with API Calls

```
1. After successful login, open DevTools → Network tab
2. Go to /accounts page (or any protected page)
3. Look at the HTTP requests being made
4. Click any API request (e.g., GET /api/accounts)
5. Check "Request Headers" tab:
   ✓ You should see: Authorization: Bearer eyJ0eXAi...

6. If Authorization header is missing:
   - There's an issue with apiFetch() or token storage
   - Check browser console for errors
```

---

## Test 3: Remote Browser Login Flow (Main Fix)

```
1. Ensure you're logged in (Test 1 passed)
2. Go to /accounts
3. You should see a list of account cards
4. Click "Connect LinkedIn" button (or similar)
5. RemoteBrowserLogin modal should open

✓ If successful:
  - Modal shows "Initializing..."
  - Within 2-3 seconds: "Browser is ready"
  - VNC window embedded in modal
  - Can see Fluxbox desktop

✗ If 401 error:
  - Modal shows red error: "Session expired. Please log in again."
  - Toast notification appears at top-right
  - Auto-redirect to /login after 1 second
  - localStorage token was cleared
  
✗ If 404 error:
  - Modal shows red error: "Account not found."
  - Check that LinkedIn account exists in database

✗ If connection timeout:
  - Check browser console for network errors
  - Verify /api/ws/browser/{token} is proxied correctly through nginx
  - Verify browser_gateway service is running (docker ps)
```

---

## Test 4: Session Expiration (401 Handling)

```
1. Log in successfully (Test 1 passed)
2. Copy the JWT token from localStorage
3. Manually expire the token:
   - In backend database: DELETE FROM sessions WHERE token = '...'
   - OR: Wait for token to naturally expire (set TTL in backend)

4. Go to any protected page (e.g., /campaigns)
5. Try to perform an action that calls an API (e.g., load campaigns list)

✓ If 401 handling works:
  - Toast shows: "Session expired. Please log in again."
  - localStorage token is cleared
  - Page redirects to /login after ~1 second
  - User must log in again

✗ If 401 handling fails:
  - Error shown in modal or console
  - Page doesn't redirect
  - Token not cleared from localStorage
```

---

## Test 5: API Headers Verification (Technical)

```bash
# 1. Login via REST API to get token
curl -X POST http://localhost:8000/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=test@example.com&password=testpass123"

# Returns: { "access_token": "eyJ0eXAi...", "token_type": "bearer" }
# Copy the access_token value

TOKEN="eyJ0eXAi..."

# 2. Test endpoint WITHOUT token (should fail with 401)
curl -X GET http://localhost:8000/accounts
# Response: {"detail":"Not authenticated"}

# 3. Test endpoint WITH token (should succeed with 200)
curl -X GET http://localhost:8000/accounts \
  -H "Authorization: Bearer $TOKEN"
# Response: [{"id": 1, "email": "..."}]

# 4. Test POST /browser/start-login WITH token
curl -X POST http://localhost:8000/browser/start-login \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"account_id": 1}'
# Response: {"session_token": "eyJ0eXAi...", "account_id": 1, "expires_in": 300}

# 5. Test POST /browser/start-login WITHOUT token (should fail)
curl -X POST http://localhost:8000/browser/start-login \
  -H "Content-Type: application/json" \
  -d '{"account_id": 1}'
# Response: {"detail":"Not authenticated"}
```

---

## Test 6: Remove/Clear Auth and Force Fresh Login

```bash
# Via browser console (DevTools)
localStorage.clear()
sessionStorage.clear()
location.reload()

# Should be redirected to /login or show login page
# All private pages should be inaccessible
```

---

## Expected Behavior

### ✅ Correct Flow
1. **Before login**: No token → All requests blocked with 401
2. **After login**: Token in localStorage → All requests include Authorization header
3. **Protected endpoints**: Require valid token → Return 200 or specific error
4. **Expired token**: Detected as 401 → Cleared from storage → Redirect to login
5. **Browser login**: Uses token → Session created → VNC connects → User logs in

### ❌ Signs of Problems
- RemoteBrowserLogin shows 401 error immediately
- Token not saved to localStorage after login
- Authorization header missing from Network tab
- No auto-redirect when session expires
- WebSocket connection fails with auth error

---

## Common Issues & Solutions

### Issue: "API 401: {"detail":"Not authenticated"}" in RemoteBrowserLogin

**Solutions:**
1. Check localStorage has "token" key
2. Verify token format: `localStorage.getItem("token")`
   - Should be long base64 string (JWT)
   - Should NOT be empty or null
3. Check Network tab → POST /api/browser/start-login
   - Should have `Authorization: Bearer ...` header
   - Should NOT have 401 response
4. If server returns different error, check browser console
5. Verify backend is using `Depends(get_current_user)` on protected routes

### Issue: WebSocket won't connect after getting session token

**Solutions:**
1. Check WS URL in browser console:
   - Should be: `ws(s)://host/api/ws/browser/{token}`
   - Should NOT be: `ws(s)://host/api/api/ws/browser/...` (double /api)
2. Verify nginx config has:
   ```
   location /api/ws/browser/ {
       proxy_pass http://browser_gateway:7000/ws/browser/;
       ...
   }
   ```
3. Check browser_gateway service is running
4. Monitor nginx logs: `docker logs container_name`

### Issue: Session expires but no redirect to login

**Solutions:**
1. Check AuthExpiryListener is included in layout:
   - Should see it in page source
   - Should import in app/layout.tsx
2. Check browser console → Should show no errors from AuthExpiryListener
3. Test manually by clearing localStorage and reloading
4. Verify toast library (react-hot-toast) is working

---

## Debug Logging

To enable verbose logging, add console.log statements:

```typescript
// In api.ts apiFetch()
console.log(`[apiFetch] ${method} ${path}`, { token: token.slice(0, 20) + "..." })

// In RemoteBrowserLogin.tsx
console.log("[RemoteBrowserLogin] Token from server:", data.session_token)
console.log("[RemoteBrowserLogin] WebSocket URL:", wsUrl)

// In AuthExpiryListener.tsx
console.log("[AuthExpiryListener] Auth expired, redirecting to login")
```

---

## Success Indicators

✓ Login redirect works  
✓ Token stored in localStorage  
✓ Authorization header in all requests  
✓ RemoteBrowserLogin modal opens  
✓ VNC browser embedded in modal  
✓ Manual LinkedIn login works  
✓ Cookies captured after login  
✓ Session persists for automation  
✓ 401 triggers redirect to login  

If all above are ✓, authentication flow is working correctly!
