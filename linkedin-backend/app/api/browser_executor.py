from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import verify_worker
from app.database import get_db
from app.schemas import BrowserExecuteRequest, BrowserExecuteResponse
from app.services.browser_gateway_manager import BrowserGatewayManager

router = APIRouter(prefix="/browser", tags=["browser-executor"])


@router.post("/execute", response_model=BrowserExecuteResponse, dependencies=[Depends(verify_worker)])
def execute_browser_action(
    payload: BrowserExecuteRequest,
    db: Session = Depends(get_db),
):
    manager = BrowserGatewayManager(db)
    result = manager.execute_action(
        account_id=payload.account_id,
        action=payload.action,
        target=payload.target,
        campaign_id=payload.campaign_id,
    )
    return BrowserExecuteResponse(**result)
