"""Role-based access control and permission dependencies."""

from fastapi import HTTPException, Depends, status
from app.auth import get_current_user
from app.models import User


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Require admin role for access."""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user


def require_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Require user to be active and approved."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )
    if not current_user.is_approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account pending admin approval"
        )
    return current_user
