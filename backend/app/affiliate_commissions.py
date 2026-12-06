from sqlalchemy import update
from sqlalchemy.orm import Session

from app.affiliate_models import AffiliateCommission


def mark_order_commissions_paid(db: Session, order_id: int) -> None:
    """Move attributed commissions to a delivery hold after payment verification."""
    db.execute(
        update(AffiliateCommission)
        .where(AffiliateCommission.order_id == order_id,
               AffiliateCommission.status == "pending_payment")
        .values(status="pending_delivery")
        .execution_options(synchronize_session=False)
    )


def release_order_commissions(db: Session, order_id: int) -> None:
    """Make commissions payable only after verified payment and delivery completion."""
    db.execute(
        update(AffiliateCommission)
        .where(AffiliateCommission.order_id == order_id,
               AffiliateCommission.status == "pending_delivery")
        .values(status="payable")
        .execution_options(synchronize_session=False)
    )


def reverse_order_commissions(db: Session, order_id: int) -> None:
    """Void commissions for cancelled or refunded orders."""
    db.execute(
        update(AffiliateCommission)
        .where(AffiliateCommission.order_id == order_id,
               AffiliateCommission.status.in_(["pending_payment", "pending_delivery", "payable"]))
        .values(status="reversed")
        .execution_options(synchronize_session=False)
    )


def void_unpaid_order_commissions(db: Session, order_id: int) -> None:
    db.execute(
        update(AffiliateCommission)
        .where(AffiliateCommission.order_id == order_id,
               AffiliateCommission.status == "pending_payment")
        .values(status="void")
        .execution_options(synchronize_session=False)
    )
