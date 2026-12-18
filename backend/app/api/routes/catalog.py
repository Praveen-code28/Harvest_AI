"""Crop catalogue endpoints."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.core.services import audit
from app.db.session import get_db
from app.models import Crop, CropCategory, User
from app.schemas import CropCreate

router = APIRouter(prefix="/catalog", tags=["catalog"])


def serialize_crop(c: Crop) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "local_names": c.local_names or {},
        "category_id": c.category_id,
        "category": c.category.name if c.category else "",
        "unit": c.unit,
        "is_perishable": c.is_perishable,
        "shelf_life_days": c.shelf_life_days,
        "default_storage_type": c.default_storage_type,
        "description": c.description,
    }


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    cats = db.query(CropCategory).order_by(CropCategory.name).all()
    counts = dict(db.query(Crop.category_id, func.count(Crop.id)).group_by(Crop.category_id).all())
    return [
        {
            "id": c.id,
            "name": c.name,
            "slug": c.slug,
            "description": c.description,
            "icon": c.icon,
            "crop_count": counts.get(c.id, 0),
        }
        for c in cats
    ]


@router.get("/crops")
def list_crops(
    category_id: Optional[int] = None,
    q: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Crop)
    if category_id:
        query = query.filter(Crop.category_id == category_id)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(Crop.name.ilike(like))
    crops = query.order_by(Crop.name).all()
    return [serialize_crop(c) for c in crops]


@router.post("/crops", status_code=201)
def create_crop(payload: CropCreate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    if db.query(Crop).filter(func.lower(Crop.name) == payload.name.strip().lower()).first():
        raise HTTPException(status_code=409, detail="A crop with this name already exists")
    if not db.get(CropCategory, payload.category_id):
        raise HTTPException(status_code=404, detail="Crop category not found")
    crop = Crop(
        name=payload.name.strip(),
        category_id=payload.category_id,
        unit=payload.unit,
        local_names=payload.local_names,
        is_perishable=payload.is_perishable,
        shelf_life_days=payload.shelf_life_days,
        default_storage_type=payload.default_storage_type,
        description=payload.description,
    )
    db.add(crop)
    db.commit()
    db.refresh(crop)
    audit(db, user, "crop_created", "crop", crop.id, crop.name)
    db.commit()
    return serialize_crop(crop)
