from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import User, UserProfile
from app.schemas import ProfileOut, ProfileUpdate

router = APIRouter(tags=["profile"])


def _get_or_create_profile(db: Session, user_id: int) -> UserProfile:
    profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.get("/profile", response_model=ProfileOut)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, current_user.id)
    return ProfileOut(
        name=profile.name or "",
        mobile=profile.mobile or "",
        primary_email=current_user.email,
        alternate_email=profile.alternate_email or "",
        address=profile.address or "",
    )


@router.patch("/profile", response_model=ProfileOut)
def patch_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, current_user.id)

    profile.name = payload.name or ""
    profile.mobile = payload.mobile or ""
    profile.alternate_email = payload.alternate_email or ""
    profile.address = payload.address or ""

    db.add(profile)
    db.commit()
    db.refresh(profile)

    return ProfileOut(
        name=profile.name or "",
        mobile=profile.mobile or "",
        primary_email=current_user.email,
        alternate_email=profile.alternate_email or "",
        address=profile.address or "",
    )
