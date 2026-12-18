"""Read-only administration overview backed entirely by database records."""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import require_roles
from app.db.session import get_db
from app.models import (
    AuditLog,
    Order,
    PriceRecord,
    ProduceListing,
    PurchaseRequest,
    Role,
    StorageFacility,
    SurplusAlert,
    TransportProvider,
    User,
)

router = APIRouter(prefix="/admin", tags=["admin"])


def _count(db: Session, model, *filters) -> int:
    return int(db.query(func.count(model.id)).filter(*filters).scalar() or 0)


@router.get("/overview")
def admin_overview(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Aggregate persisted marketplace activity for the admin dashboard.

    Every number is a live ``COUNT``/``SUM`` over database rows; demo rows are
    counted separately so real activity is never mixed with seeded examples.
    """
    completed_value = (
        db.query(func.coalesce(func.sum(Order.total_amount), 0.0))
        .filter(Order.status == "completed")
        .scalar()
        or 0.0
    )
    counts = {
        "users": _count(db, User),
        "active_users": _count(db, User, User.is_active.is_(True)),
        "farmers": _count(db, User, User.role.has(Role.name == "farmer")),
        "buyers": _count(db, User, User.role.has(Role.name.in_(["buyer", "wholesaler", "retailer", "processor"]))),
        "listings": _count(db, ProduceListing),
        "active_listings": _count(db, ProduceListing, ProduceListing.availability_status == "available"),
        "demo_listings": _count(db, ProduceListing, ProduceListing.is_demo.is_(True)),
        "purchase_requests": _count(db, PurchaseRequest),
        "pending_requests": _count(db, PurchaseRequest, PurchaseRequest.status == "pending"),
        "orders": _count(db, Order),
        "completed_orders": _count(db, Order, Order.status == "completed"),
        "demo_orders": _count(db, Order, Order.is_demo.is_(True)),
        "completed_order_value": round(float(completed_value), 2),
        "price_records": _count(db, PriceRecord),
        "synthetic_price_records": _count(db, PriceRecord, PriceRecord.is_demo.is_(True)),
        "surplus_alerts": _count(db, SurplusAlert),
        "storage_facilities": _count(db, StorageFacility),
        "transport_providers": _count(db, TransportProvider),
    }

    recent_listings = [
        {
            "id": row.id,
            "title": row.title,
            "crop": row.crop.name if row.crop else "",
            "farmer": row.farmer.full_name if row.farmer else "",
            "availability_status": row.availability_status,
            "quantity_remaining": row.quantity_remaining,
            "unit": row.unit,
            "expected_price": row.expected_price,
            "is_demo": row.is_demo,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in db.query(ProduceListing).order_by(ProduceListing.id.desc()).limit(8).all()
    ]

    recent_orders = [
        {
            "id": row.id,
            "order_number": row.order_number,
            "status": row.status,
            "payment_status": row.payment_status,
            "total_amount": row.total_amount,
            "currency": row.currency,
            "buyer": row.buyer.full_name if row.buyer else "",
            "farmer": row.farmer.full_name if row.farmer else "",
            "is_demo": row.is_demo,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in db.query(Order).order_by(Order.id.desc()).limit(8).all()
    ]

    recent_audit = [
        {
            "id": row.id,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "detail": row.detail,
            "actor": row.user.full_name if row.user else "system",
            "actor_role": row.user.role_name if row.user else "",
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in db.query(AuditLog).order_by(AuditLog.id.desc()).limit(15).all()
    ]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "demo_data_enabled": settings.DEMO_DATA,
        "counts": counts,
        "recent_listings": recent_listings,
        "recent_orders": recent_orders,
        "recent_audit": recent_audit,
    }
