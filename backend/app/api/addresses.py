from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import User
from app.address_models import BuyerAddress
from app.address_schemas import BuyerAddressCreate, BuyerAddressResponse, BuyerAddressUpdate

router = APIRouter(prefix="/addresses", tags=["buyer addresses"])


def _clear_default(db: Session, user_id: int) -> None:
    db.execute(update(BuyerAddress).where(BuyerAddress.user_id == user_id).values(is_default=False))


@router.get("", response_model=list[BuyerAddressResponse])
def list_addresses(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(BuyerAddress).where(BuyerAddress.user_id == current_user.id).order_by(BuyerAddress.is_default.desc(), BuyerAddress.id.desc())).all())


@router.post("", response_model=BuyerAddressResponse, status_code=status.HTTP_201_CREATED)
def create_address(payload: BuyerAddressCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    count = len(db.scalars(select(BuyerAddress.id).where(BuyerAddress.user_id == current_user.id)).all())
    if count >= 20:
        raise HTTPException(status_code=409, detail="Maximum 20 saved addresses")
    if payload.is_default or count == 0:
        _clear_default(db, current_user.id)
    data = payload.model_dump()
    data["is_default"] = payload.is_default or count == 0
    address = BuyerAddress(user_id=current_user.id, **data)
    db.add(address)
    db.commit()
    db.refresh(address)
    return address


@router.put("/{address_id}", response_model=BuyerAddressResponse)
def update_address(address_id: int, payload: BuyerAddressUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    address = db.scalar(select(BuyerAddress).where(BuyerAddress.id == address_id, BuyerAddress.user_id == current_user.id))
    if address is None:
        raise HTTPException(status_code=404, detail="Address not found")
    keep_default = payload.is_default or address.is_default
    if payload.is_default:
        _clear_default(db, current_user.id)
    data = payload.model_dump()
    data["is_default"] = keep_default
    for key, value in data.items():
        setattr(address, key, value)
    db.commit()
    db.refresh(address)
    return address


@router.post("/{address_id}/default", response_model=BuyerAddressResponse)
def set_default_address(address_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    address = db.scalar(select(BuyerAddress).where(BuyerAddress.id == address_id, BuyerAddress.user_id == current_user.id))
    if address is None:
        raise HTTPException(status_code=404, detail="Address not found")
    _clear_default(db, current_user.id)
    address.is_default = True
    db.commit()
    db.refresh(address)
    return address


@router.delete("/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(address_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    address = db.scalar(select(BuyerAddress).where(BuyerAddress.id == address_id, BuyerAddress.user_id == current_user.id))
    if address is None:
        raise HTTPException(status_code=404, detail="Address not found")
    was_default = address.is_default
    db.delete(address)
    db.flush()
    if was_default:
        replacement = db.scalar(select(BuyerAddress).where(BuyerAddress.user_id == current_user.id).order_by(BuyerAddress.id.desc()).limit(1))
        if replacement:
            replacement.is_default = True
    db.commit()
    return None
