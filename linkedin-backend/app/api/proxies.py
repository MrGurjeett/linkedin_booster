"""Proxy management API (admin)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_admin_user
from app.database import get_db
from app.models import Proxy, User
from app.schemas import ProxyCreate, ProxyOut, ProxyUpdate

router = APIRouter(prefix="/proxies", tags=["proxies"])


@router.get("", response_model=list[ProxyOut])
def list_proxies(
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    return db.query(Proxy).order_by(Proxy.id.desc()).all()


@router.post("", response_model=ProxyOut)
def create_proxy(
    payload: ProxyCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    proxy = Proxy(
        host=payload.host,
        port=payload.port,
        username=payload.username,
        password=payload.password,
        type=payload.type,
        status=payload.status,
    )
    db.add(proxy)
    db.commit()
    db.refresh(proxy)
    return proxy


@router.patch("/{proxy_id}", response_model=ProxyOut)
def update_proxy(
    proxy_id: int,
    payload: ProxyUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    proxy = db.query(Proxy).filter(Proxy.id == proxy_id).first()
    if not proxy:
        raise HTTPException(status_code=404, detail="Proxy not found")

    for field in ["host", "port", "username", "password", "type", "status"]:
        value = getattr(payload, field)
        if value is not None:
            setattr(proxy, field, value)

    db.commit()
    db.refresh(proxy)
    return proxy


@router.delete("/{proxy_id}")
def delete_proxy(
    proxy_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    proxy = db.query(Proxy).filter(Proxy.id == proxy_id).first()
    if not proxy:
        raise HTTPException(status_code=404, detail="Proxy not found")

    db.delete(proxy)
    db.commit()
    return {"message": "Proxy deleted", "proxy_id": proxy_id}
