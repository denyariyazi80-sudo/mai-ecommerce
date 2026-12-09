"""D1-native buyer saved-address management."""
from fastapi import APIRouter, Depends, HTTPException, status

from app.d1 import D1Database, get_d1
from app.d1_dependencies import get_current_user_d1
from app.address_schemas import BuyerAddressCreate, BuyerAddressResponse, BuyerAddressUpdate

router = APIRouter(prefix="/addresses", tags=["D1 buyer addresses"])


async def _get(db: D1Database, user_id: int, address_id: int) -> dict:
    row = await db.first(
        "SELECT * FROM buyer_addresses WHERE id=? AND user_id=?",
        (address_id, user_id),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Address not found")
    return row


@router.get("", response_model=list[BuyerAddressResponse])
async def list_addresses(
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    rows = await db.all(
        "SELECT * FROM buyer_addresses WHERE user_id=? ORDER BY is_default DESC, id DESC",
        (user["id"],),
    )
    return [BuyerAddressResponse.model_validate(row) for row in rows]


@router.post("", response_model=BuyerAddressResponse, status_code=status.HTTP_201_CREATED)
async def create_address(
    payload: BuyerAddressCreate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    count = await db.first("SELECT COUNT(*) AS total FROM buyer_addresses WHERE user_id=?", (user["id"],))
    if count["total"] >= 20:
        raise HTTPException(status_code=409, detail="Maximum 20 saved addresses")
    make_default = payload.is_default or count["total"] == 0
    values = payload.model_dump()
    statements = []
    if make_default:
        statements.append((
            "UPDATE buyer_addresses SET is_default=0 WHERE user_id=?",
            (user["id"],),
        ))
    columns = (
        "recipient_name, phone, label, province, city, district, postal_code, "
        "address_line, notes, is_default, user_id"
    )
    statements.append((
        f"INSERT INTO buyer_addresses ({columns}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            values["recipient_name"].strip(), values["phone"].strip(), values["label"].strip(),
            values["province"].strip(), values["city"].strip(), values["district"].strip(),
            values["postal_code"].strip(), values["address_line"].strip(),
            values["notes"].strip(), int(make_default), user["id"],
        ),
    ))
    await db.batch(statements)
    row = await db.first(
        "SELECT * FROM buyer_addresses WHERE user_id=? ORDER BY id DESC LIMIT 1",
        (user["id"],),
    )
    return BuyerAddressResponse.model_validate(row)


@router.put("/{address_id}", response_model=BuyerAddressResponse)
async def update_address(
    address_id: int,
    payload: BuyerAddressUpdate,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    current = await _get(db, user["id"], address_id)
    values = payload.model_dump()
    make_default = bool(payload.is_default or current["is_default"])
    statements = []
    if make_default:
        statements.append((
            "UPDATE buyer_addresses SET is_default=0 WHERE user_id=?",
            (user["id"],),
        ))
    statements.append((
        """UPDATE buyer_addresses SET recipient_name=?, phone=?, label=?, province=?,
           city=?, district=?, postal_code=?, address_line=?, notes=?, is_default=?,
           updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
           WHERE id=? AND user_id=?""",
        (
            values["recipient_name"].strip(), values["phone"].strip(), values["label"].strip(),
            values["province"].strip(), values["city"].strip(), values["district"].strip(),
            values["postal_code"].strip(), values["address_line"].strip(),
            values["notes"].strip(), int(make_default), address_id, user["id"],
        ),
    ))
    await db.batch(statements)
    return BuyerAddressResponse.model_validate(await _get(db, user["id"], address_id))


@router.post("/{address_id}/default", response_model=BuyerAddressResponse)
async def set_default_address(
    address_id: int,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    await _get(db, user["id"], address_id)
    await db.batch([
        ("UPDATE buyer_addresses SET is_default=0 WHERE user_id=?", (user["id"],)),
        ("UPDATE buyer_addresses SET is_default=1, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND user_id=?", (address_id, user["id"])),
    ])
    return BuyerAddressResponse.model_validate(await _get(db, user["id"], address_id))


@router.delete("/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_address(
    address_id: int,
    user: dict = Depends(get_current_user_d1),
    db: D1Database = Depends(get_d1),
):
    row = await _get(db, user["id"], address_id)
    statements = [
        ("DELETE FROM buyer_addresses WHERE id=? AND user_id=?", (address_id, user["id"])),
    ]
    if row["is_default"]:
        statements.append((
            """UPDATE buyer_addresses SET is_default=1
               WHERE id=(SELECT id FROM buyer_addresses WHERE user_id=?
                         ORDER BY id DESC LIMIT 1)""",
            (user["id"],),
        ))
    await db.batch(statements)
    return None
