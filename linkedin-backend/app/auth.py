import os
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Depends, Header
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from passlib.context import CryptContext

from app.database import get_db
from app.models import User
from app.schemas import UserCreate, UserOut, Token, LoginRequest

router = APIRouter()

# ── configuration ────────────────────────────────────────────────────────────
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-me-in-production")

# Invite code system control
ENABLE_INVITE_CODE = os.getenv("ENABLE_INVITE_CODE", "false").lower() == "true"
INVITE_CODE_ENV = os.getenv("INVITE_CODE", "")

WORKER_API_KEY = os.getenv("WORKER_API_KEY", "")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login", auto_error=False)


# ── token helpers ─────────────────────────────────────────────────────────────
def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode["exp"] = expire
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str | None) -> dict:
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


# ── auth dependencies ─────────────────────────────────────────────────────────
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    payload = verify_token(token)
    user_id: int = payload.get("user_id")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")
    return user


def get_admin_user(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


def verify_worker(x_api_key: str = Header(default=None)) -> None:
    """Dependency for worker-only endpoints — verified by API key header."""
    if not WORKER_API_KEY:
        raise HTTPException(status_code=500, detail="WORKER_API_KEY not configured on server")
    if not x_api_key or x_api_key != WORKER_API_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized worker")


def require_auth(
    x_api_key: str = Header(default=None),
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
):
    """Dual-auth: accept either a valid JWT (user) or a valid API key (worker).
    Used on endpoints accessed by both the frontend and automation workers.
    """
    # --- try API key first (fast path, no DB hit) ---
    if x_api_key:
        if not WORKER_API_KEY:
            raise HTTPException(status_code=500, detail="WORKER_API_KEY not configured on server")
        if x_api_key == WORKER_API_KEY:
            return None  # worker authenticated — no user object needed
        raise HTTPException(status_code=401, detail="Unauthorized worker")

    # --- fall back to JWT ---
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return get_current_user(token=token, db=db)


# ── public endpoints ──────────────────────────────────────────────────────────
@router.post("/register")
def register(user: UserCreate, db: Session = Depends(get_db)):
    """
    Register a new user account.
    
    Invite code behavior:
    - If ENABLE_INVITE_CODE=false: invite code is NOT required
    - If ENABLE_INVITE_CODE=true: invite code IS required and must match INVITE_CODE env var
    - If ENABLE_INVITE_CODE=true but INVITE_CODE is not configured: returns HTTP 500
    """
    # ── Validate invite code if enabled ──
    if ENABLE_INVITE_CODE:
        if not INVITE_CODE_ENV:
            raise HTTPException(
                status_code=500,
                detail="Invite code system enabled but INVITE_CODE not configured"
            )
        
        if not user.invite_code or user.invite_code != INVITE_CODE_ENV:
            raise HTTPException(
                status_code=400,
                detail="Invalid invite code"
            )
    
    # ── Check email uniqueness ──
    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # ── Create user account ──
    db_user = User(
        email=user.email,
        password_hash=pwd_context.hash(user.password[:72]),
        is_active=True,
        is_approved=False,
        is_admin=False,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return {"message": "Registration successful. Awaiting admin approval."}


@router.post("/login", response_model=Token)
def login(
    credentials: LoginRequest,
    db: Session = Depends(get_db),
):
    """Login endpoint that accepts JSON payload with email and password.
    
    Request body:
    {
        "email": "user@example.com",
        "password": "password123"
    }
    
    Returns:
    {
        "access_token": "...",
        "token_type": "bearer"
    }
    """
    user = db.query(User).filter(User.email == credentials.email).first()
    if not user or not pwd_context.verify(credentials.password[:72], user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not user.is_approved:
        raise HTTPException(status_code=403, detail="Account pending admin approval")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    token = create_access_token({
        "user_id": user.id,
        "email": user.email,
        "is_admin": user.is_admin,
    })
    return {"access_token": token, "token_type": "bearer"}


@router.post("/logout")
def logout():
    """Logout endpoint.
    
    Note: JWT-based authentication doesn't require server-side logout.
    The frontend should remove the token from localStorage.
    This endpoint is provided for completeness and as an audit marker.
    """
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserOut)
def get_current_user_info(
    current_user: User = Depends(get_current_user),
):
    """Get current user information."""
    return current_user


# ── admin endpoints ───────────────────────────────────────────────────────────
@router.get("/admin/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    return db.query(User).order_by(User.created_at.desc()).all()


@router.patch("/admin/users/{user_id}/approve")
def approve_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Approve user account for first login."""
    if user_id == admin.id:
        raise HTTPException(
            status_code=400,
            detail="Cannot modify your own account"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    user.is_approved = True
    db.commit()
    db.refresh(user)
    return {"message": f"User '{user.email}' approved successfully", "user": user}


@router.patch("/admin/users/{user_id}/disable")
def disable_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Disable user account."""
    if user_id == admin.id:
        raise HTTPException(
            status_code=400,
            detail="Cannot disable your own account"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    user.is_active = False
    db.commit()
    db.refresh(user)
    return {"message": f"User '{user.email}' disabled", "user": user}


@router.patch("/admin/users/{user_id}/enable")
def enable_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Enable a previously disabled user account."""
    if user_id == admin.id:
        raise HTTPException(
            status_code=400,
            detail="Cannot modify your own account"
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_active = True
    db.commit()
    db.refresh(user)
    return {"message": f"User '{user.email}' enabled", "user": user}


@router.delete("/admin/users/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Delete user account."""
    if user_id == admin.id:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete your own account"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    email = user.email
    db.delete(user)
    db.commit()
    return {"message": f"User '{email}' deleted successfully"}
