from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Account
from app.schemas import AccountCreate
from app.auth import get_current_user

router = APIRouter()


@router.post("/accounts")
def create_account(
    account: AccountCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    existing = db.query(Account).filter(Account.email == account.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Account already exists")
    db_account = Account(email=account.email, daily_limit=account.daily_limit)
    db.add(db_account)
    db.commit()
    db.refresh(db_account)
    return db_account


@router.get("/accounts")
def get_accounts(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    return db.query(Account).all()


@router.post("/accounts/{account_id}/disconnect")
def disconnect_account(
    account_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    account = db.query(Account).filter(Account.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    account.status = "disconnected"
    db.commit()
    return {"message": f"Account '{account.email}' disconnected"}


@router.post("/accounts/{account_id}/reconnect")
def reconnect_account(
    account_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    account = db.query(Account).filter(Account.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    account.status = "active"
    db.commit()
    return {"message": f"Account '{account.email}' reconnected"}
