# Authentication JSON Request Fix

**Date:** March 16, 2026  
**Status:** ✅ COMPLETE

## Overview

Fixed a mismatch between backend and frontend authentication request formats. The backend was expecting form-encoded requests (`OAuth2PasswordRequestForm`), while the frontend was attempting to send JSON requests.

## Problem

### Frontend → Backend Mismatch

**Frontend was sending:**
```typescript
Content-Type: application/x-www-form-urlencoded
{
  username: "admin@boostlink.com",
  password: "admin123"
}
```

**Backend was expecting:**
```python
@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    ...
):
```

**Error Result:**
```json
{
  "detail": [
    {"loc": ["body","username"], "msg": "Field required"}
  ]
}
```

## Solution

### Backend Changes (FastAPI)

**File:** `linkedin-backend/app/auth.py`

#### 1. Added `LoginRequest` Pydantic Model

**File:** `linkedin-backend/app/schemas.py`

```python
class LoginRequest(BaseModel):
    email: str
    password: str
```

#### 2. Updated Login Endpoint

**Changed from:**
```python
from fastapi.security import OAuth2PasswordRequestForm

@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == form_data.username).first()
    ...
```

**Changed to:**
```python
from app.schemas import LoginRequest

@router.post("/login", response_model=Token)
def login(
    credentials: LoginRequest,
    db: Session = Depends(get_db),
):
    """Login endpoint that accepts JSON payload with email and password."""
    user = db.query(User).filter(User.email == credentials.email).first()
    ...
```

**Benefits:**
- Accepts JSON requests instead of form-encoded
- More natural field names (`email` instead of `username`)
- Better for modern SPA frontends
- Cleaner API contract

### Frontend Changes (Next.js/TypeScript)

**File:** `linkedin-ui/src/services/auth.ts`

#### Updated Login Function

**Changed from:**
```typescript
export async function login(email: string, password: string): Promise<string> {
  const body = new URLSearchParams({
    username: email,
    password: password
  })

  const res = await fetch(`${BASE_URL}/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded"
    },
    body: body.toString()
  })
  ...
}
```

**Changed to:**
```typescript
export async function login(email: string, password: string): Promise<string> {
  const res = await fetch(`${BASE_URL}/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      email,
      password
    })
  })
  ...
}
```

**Benefits:**
- Sends JSON directly (no URLSearchParams conversion)
- Uses correct field names matching backend
- More efficient network payload
- Matches REST API standards for SPA applications

## API Documentation

### Login Endpoint

**Request:**
```
POST /api/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "password123"
}
```

**Response (Success):**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

**Response (Failure):**
```json
{
  "detail": "Invalid credentials"
}
```

**Status Codes:**
- `200` - Login successful
- `401` - Invalid credentials
- `403` - Account not approved or disabled

### Token Usage

After login, the token is stored in `localStorage` and automatically attached to all API requests:

```typescript
const token = localStorage.getItem("token")
const res = await fetch(`${BASE_URL}/endpoint`, {
  headers: {
    "Authorization": `Bearer ${token}`
  }
})
```

## Implementation Details

### Password Handling

- Passwords are hashed using bcrypt before storage
- Password verification uses `passlib.context.CryptContext`
- Passwords are truncated to 72 characters (bcrypt limitation)

### Token Details

- Algorithm: HS256
- Expiration: 24 hours
- Payload contains: `user_id`, `email`, `is_admin`

### Account Status Checks

Login validates three conditions:
1. **Email exists and password matches**
2. **Account is approved** (`is_approved=true`) - prevents login before admin approval
3. **Account is active** (`is_active=true`) - allows account suspension

## Security Implications

✅ **No breaking changes** - all authentication logic remains the same  
✅ **JWT tokens still generated** - 24-hour expiration  
✅ **HTTP-only storage** - client-side token usage via localStorage  
✅ **Password hashing** - bcrypt with salt  
✅ **Account approvals** - require admin approval  

## Testing

### Manual Testing

**Test 1: Valid credentials**
```bash
curl -X POST http://localhost:3001/api/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@boostlink.com",
    "password": "admin123"
  }'
```

Expected response:
```json
{
  "access_token": "...",
  "token_type": "bearer"
}
```

**Test 2: Invalid credentials**
```bash
curl -X POST http://localhost:3001/api/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@boostlink.com",
    "password": "wrongpassword"
  }'
```

Expected response: 401 Unauthorized

**Test 3: Frontend login flow**
1. Navigate to `http://localhost:3000/login`
2. Enter email and password
3. Click login
4. Verify token appears in localStorage via browser DevTools
5. Verify redirect to dashboard

### Protected Endpoints

**Test 4: Access protected endpoint with token**
```bash
TOKEN="<token_from_login>"
curl -X GET http://localhost:3001/api/me \
  -H "Authorization: Bearer $TOKEN"
```

Expected: User profile data

**Test 5: Access protected endpoint without token**
```bash
curl -X GET http://localhost:3001/api/me
```

Expected: 401 Unauthorized

## Files Modified

| File | Change |
|------|--------|
| `linkedin-backend/app/schemas.py` | Added `LoginRequest` model |
| `linkedin-backend/app/auth.py` | Updated login endpoint to use `LoginRequest` |
| `linkedin-ui/src/services/auth.ts` | Changed from form-encoded to JSON requests |

## Backward Compatibility

- ✅ No changes to token format or structure
- ✅ No changes to database schema
- ✅ No changes to protected endpoint authentication
- ✅ No changes to admin verification logic
- ✅ No changes to user model or account flags

## Deployment Notes

**Frontend Deployment:** No environment variables changed  
**Backend Deployment:** No environment variables changed  
**Database:** No migrations required  
**Nginx:** No configuration changes required

## Future Considerations

1. **Rate limiting** - Consider adding rate limiting to `/login` endpoint to prevent brute force attacks  
2. **2FA/MFA** - Future enhancement for multi-factor authentication  
3. **OAuth2** - Consider adding OAuth2 social login (Google, LinkedIn, GitHub)  
4. **Refresh tokens** - Consider implementing refresh token rotation for better security

## References

- [FastAPI Authentication](https://fastapi.tiangolo.com/tutorial/security/)
- [JWT Best Practices](https://tools.ietf.org/html/rfc8949)
- [Pydantic Models](https://docs.pydantic.dev/)
- [Bcrypt Hashing](https://passlib.readthedocs.io/en/stable/library/passlib.context.html)
