from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Settings
from app.schemas import SettingsUpdate
from app.auth import get_current_user, require_auth

router = APIRouter()

SETTINGS_KEYS = [
    "openai_api_key",
    "daily_connection_limit",
    "daily_message_limit",
    "daily_profile_visit_limit",
    "daily_like_limit",
    "daily_comment_limit",
    "action_delay_seconds",
    "proxy_server",
]


@router.get("/settings")
def get_settings(
    db: Session = Depends(get_db),
    _auth=Depends(require_auth),
):
    result = {}
    for key in SETTINGS_KEYS:
        row = db.query(Settings).filter(Settings.key == key).first()
        if row:
            # Never return the actual API key — only indicate if it's set
            if key == "openai_api_key":
                result[key] = "••••••••" if row.value else ""
            else:
                result[key] = row.value
        else:
            result[key] = ""
    return result


@router.post("/settings")
def save_settings(
    settings: SettingsUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    data = settings.model_dump()
    for key, value in data.items():
        # Skip masked API key value so we don't overwrite with dots
        if key == "openai_api_key" and value == "••••••••":
            continue
        row = db.query(Settings).filter(Settings.key == key).first()
        if row:
            row.value = str(value)
        else:
            db.add(Settings(key=key, value=str(value)))
    db.commit()
    return {"message": "Settings saved"}
