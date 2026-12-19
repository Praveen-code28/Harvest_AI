"""Storage provider profiles, facilities, discovery and capacity-safe bookings."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.deps import client_ip, get_current_user, get_optional_user, require_roles
from app.core.geo import haversine_km
from app.core.roles import RoleName
from app.core.services import audit, get_or_404, notify, paginate
from app.db.base import utcnow
from app.db.session import get_db
from app.models import Crop, StorageBooking, StorageFacility, StorageProviderProfile, User
from app.schemas import (
    StorageBookingAction,
    StorageBookingCreate,
    StorageFacilityCreate,
    StorageFacilityUpdate,
    StorageProviderProfileUpdate,
    StorageQuoteRequest,
)
from app.services.logistics import (
    CAPACITY_HELD_STATUSES,
    STORAGE_ACTION_TARGET,
    STORAGE_TRANSITIONS,
    claim_storage_transition,
    ensure_capacity_available,
    facility_crop_compatibility,
    normalize_storage_status,
    release_storage_capacity,
    reserve_storage_capacity,
    serialize_storage_booking,
    serialize_storage_facility,
    serialize_storage_provider_profile,
    storage_cost_breakdown,
    storage_held_capacity,
    lock_storage_facility,
)

router = APIRouter(prefix="/storage", tags=["storage"])

FARMER_ROLES = {RoleName.FARMER.value, RoleName.FPO_ADMIN.value}
PROVIDER_ROLE = RoleName.STORAGE_PROVIDER.value
ADMIN_ROLE = RoleName.ADMIN.value


def _provider_profile(db: Session, user: User, create: bool = False) -> Optional[StorageProviderProfile]:
    profile = db.query(StorageProviderProfile).filter(StorageProviderProfile.user_id == user.id).first()
    if not profile and create:
        profile = StorageProviderProfile(
            user_id=user.id,
            company_name=user.full_name,
            contact_person=user.full_name,
            contact_phone=user.phone or "",
            service_areas=[],
            is_active=True,
            is_verified=bool(user.is_verified),
            is_demo=False,
        )
        db.add(profile)
        db.flush()
    return profile


def _is_admin(user: User) -> bool:
    return user.role_name == ADMIN_ROLE


def _require_facility_owner(facility: StorageFacility, user: User) -> None:
    if _is_admin(user):
        return
    if user.role_name != PROVIDER_ROLE or facility.provider_id != user.id:
        raise HTTPException(status_code=403, detail="You can only manage your own storage facilities")


def _booking_access(booking: StorageBooking, user: User) -> str:
    if _is_admin(user):
        return "admin"
    if booking.farmer_id == user.id:
        return "farmer"
    if user.role_name == PROVIDER_ROLE and booking.facility and booking.facility.provider_id == user.id:
        return "provider"
    raise HTTPException(status_code=403, detail="You do not have access to this storage booking")


def _compatibility_or_400(facility: StorageFacility, crop: Crop) -> None:
    compatible, reason = facility_crop_compatibility(facility, crop)
    if not compatible:
        raise HTTPException(status_code=400, detail=reason)


def _validate_dates(start_date: date, end_date: date) -> None:
    if end_date <= start_date:
        raise HTTPException(status_code=400, detail="End date must be after the start date")
    if start_date < date.today():
        raise HTTPException(status_code=400, detail="Storage start date cannot be in the past")


# ---------------------------------------------------------------------------
# Provider profile and dashboard
# ---------------------------------------------------------------------------
@router.get("/provider/profile")
def get_provider_profile(
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    profile = _provider_profile(db, user, create=True)
    db.commit()
    db.refresh(profile)
    return serialize_storage_provider_profile(profile)


@router.patch("/provider/profile")
def update_provider_profile(
    payload: StorageProviderProfileUpdate,
    request: Request,
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    profile = _provider_profile(db, user, create=True)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if value is not None:
            setattr(profile, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    audit(db, user, "storage_provider_profile_updated", "storage_provider_profile", profile.id, ", ".join(data.keys()), client_ip(request))
    db.commit()
    db.refresh(profile)
    return serialize_storage_provider_profile(profile)


@router.get("/provider/overview")
def provider_overview(
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    profile = _provider_profile(db, user, create=True)
    db.commit()
    db.refresh(profile)
    facilities = (
        db.query(StorageFacility)
        .filter(StorageFacility.provider_id == user.id)
        .order_by(StorageFacility.created_at.desc())
        .all()
    )
    bookings = (
        db.query(StorageBooking)
        .join(StorageFacility, StorageBooking.facility_id == StorageFacility.id)
        .filter(StorageFacility.provider_id == user.id)
        .order_by(StorageBooking.created_at.desc())
        .all()
    )
    status_counts: dict[str, int] = {}
    for booking in bookings:
        key = normalize_storage_status(booking.status)
        status_counts[key] = status_counts.get(key, 0) + 1
    total_capacity = sum(float(f.total_capacity_tonnes or 0) for f in facilities)
    available_capacity = sum(float(f.available_capacity_tonnes or 0) for f in facilities)
    occupied_capacity = max(0.0, total_capacity - available_capacity)
    booked_value = sum(
        float(b.total_cost or 0)
        for b in bookings
        if normalize_storage_status(b.status) in {"confirmed", "checked_in", "completed"}
    )
    completed_value = sum(
        float(b.total_cost or 0) for b in bookings if normalize_storage_status(b.status) == "completed"
    )
    return {
        "generated_at": utcnow().isoformat(),
        "profile": serialize_storage_provider_profile(profile),
        "facilities": [serialize_storage_facility(f) for f in facilities],
        "recent_bookings": [serialize_storage_booking(b) for b in bookings[:10]],
        "summary": {
            "facilities": len(facilities),
            "active_facilities": sum(1 for f in facilities if f.is_active),
            "total_capacity_tonnes": round(total_capacity, 3),
            "available_capacity_tonnes": round(available_capacity, 3),
            "occupied_capacity_tonnes": round(occupied_capacity, 3),
            "utilization_pct": round(occupied_capacity / total_capacity * 100, 1) if total_capacity else 0.0,
            "bookings": len(bookings),
            "pending_requests": status_counts.get("requested", 0),
            "confirmed_bookings": status_counts.get("confirmed", 0),
            "checked_in_bookings": status_counts.get("checked_in", 0),
            "completed_bookings": status_counts.get("completed", 0),
            "cancelled_bookings": status_counts.get("cancelled", 0),
            "demo_bookings": sum(1 for b in bookings if b.is_demo),
            "booked_value": round(booked_value, 2),
            "completed_value": round(completed_value, 2),
        },
        "note": (
            "Capacity, booking and value figures are aggregated from database rows for this provider. "
            "Booking value is an estimate based on the listed tonne-month price, not a settled payment."
        ),
    }


# ---------------------------------------------------------------------------
# Facility discovery and management
# ---------------------------------------------------------------------------
@router.get("/facilities")
def list_facilities(
    q: Optional[str] = None,
    facility_type: Optional[str] = None,
    district: Optional[str] = None,
    state: Optional[str] = None,
    crop_id: Optional[int] = None,
    min_available_tonnes: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    near_lat: Optional[float] = None,
    near_lng: Optional[float] = None,
    radius_km: Optional[float] = Query(default=None, gt=0),
    sort: str = "distance",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    query = db.query(StorageFacility).filter(StorageFacility.is_active.is_(True))
    if facility_type:
        query = query.filter(StorageFacility.facility_type == facility_type)
    if district:
        query = query.filter(StorageFacility.district.ilike(f"%{district.strip()}%"))
    if state:
        query = query.filter(StorageFacility.state.ilike(f"%{state.strip()}%"))
    if min_available_tonnes is not None:
        query = query.filter(StorageFacility.available_capacity_tonnes >= min_available_tonnes)
    if max_price is not None:
        query = query.filter(StorageFacility.price_per_tonne_month <= max_price)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            StorageFacility.name.ilike(like)
            | StorageFacility.address.ilike(like)
            | StorageFacility.district.ilike(like)
        )
    crop = db.get(Crop, crop_id) if crop_id else None
    if crop_id and not crop:
        raise HTTPException(status_code=404, detail="Crop not found")

    items = []
    for facility in query.all():
        if crop:
            compatible, reason = facility_crop_compatibility(facility, crop)
            if not compatible:
                continue
        else:
            reason = ""
        data = serialize_storage_facility(facility)
        if crop:
            data["compatibility"] = {"compatible": True, "reason": reason}
        if near_lat is not None and near_lng is not None:
            distance = haversine_km(near_lat, near_lng, facility.latitude, facility.longitude)
            if radius_km and (distance is None or distance > radius_km):
                continue
            data["distance_km"] = distance
        items.append(data)

    if sort == "price_asc":
        items.sort(key=lambda i: i["price_per_tonne_month"])
    elif sort == "price_desc":
        items.sort(key=lambda i: -i["price_per_tonne_month"])
    elif sort == "capacity":
        items.sort(key=lambda i: -i["available_capacity_tonnes"])
    elif near_lat is not None and near_lng is not None:
        items.sort(key=lambda i: i.get("distance_km") if i.get("distance_km") is not None else 1e9)
    else:
        items.sort(key=lambda i: -i["available_capacity_tonnes"])

    total = len(items)
    start = (page - 1) * page_size
    return {
        "items": items[start : start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
        "note": "Facilities listed here are provided by platform storage providers. Demo records are labelled.",
    }


@router.get("/facilities/{facility_id}")
def get_facility(
    facility_id: int,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    facility = get_or_404(db, StorageFacility, facility_id, "Storage facility")
    if not facility.is_active and not (
        user and (_is_admin(user) or (user.role_name == PROVIDER_ROLE and facility.provider_id == user.id))
    ):
        raise HTTPException(status_code=404, detail="Storage facility not found")
    return serialize_storage_facility(facility)


@router.post("/facilities", status_code=201)
def create_facility(
    payload: StorageFacilityCreate,
    request: Request,
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    _provider_profile(db, user, create=True)
    facility = StorageFacility(
        provider_id=user.id,
        name=payload.name.strip(),
        facility_type=payload.facility_type,
        address=payload.address.strip(),
        district=payload.district.strip(),
        state=payload.state.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        total_capacity_tonnes=payload.total_capacity_tonnes,
        available_capacity_tonnes=payload.available_capacity_tonnes
        if payload.available_capacity_tonnes is not None
        else payload.total_capacity_tonnes,
        price_per_tonne_month=payload.price_per_tonne_month,
        suitable_crops=payload.suitable_crops,
        temperature_range=payload.temperature_range.strip(),
        humidity_range=payload.humidity_range.strip(),
        contact_phone=payload.contact_phone.strip(),
        is_active=True,
        # Facility verification is a separate administrator decision; never
        # inherit it from the provider account.
        is_verified=False,
        is_demo=False,
    )
    db.add(facility)
    db.commit()
    db.refresh(facility)
    audit(db, user, "storage_facility_created", "storage_facility", facility.id, facility.name, client_ip(request))
    db.commit()
    return serialize_storage_facility(facility)


@router.patch("/facilities/{facility_id}")
def update_facility(
    facility_id: int,
    payload: StorageFacilityUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    facility = get_or_404(db, StorageFacility, facility_id, "Storage facility")
    _require_facility_owner(facility, user)
    # Serialize against booking confirmations/cancellations on this facility:
    # the held-capacity calculation and the update below must both happen
    # while the facility row is locked. Re-read fresh values after locking.
    locked = lock_storage_facility(db, facility.id)
    if locked is not None:
        facility = locked
    data = payload.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(status_code=400, detail="Provide at least one field to update")
    old_total = float(facility.total_capacity_tonnes or 0)
    old_available = float(facility.available_capacity_tonnes or 0)
    occupied = max(0.0, old_total - old_available)
    new_total = float(data["total_capacity_tonnes"]) if data.get("total_capacity_tonnes") is not None else old_total
    if data.get("total_capacity_tonnes") is not None and new_total < occupied - 1e-9:
        raise HTTPException(
            status_code=400,
            detail=f"Total capacity cannot be below the {occupied:g} tonnes currently occupied",
        )
    if data.get("available_capacity_tonnes") is not None:
        available = float(data["available_capacity_tonnes"])
    elif data.get("total_capacity_tonnes") is not None:
        available = max(0.0, new_total - occupied)
        data["available_capacity_tonnes"] = available
    else:
        available = old_available
    if available > new_total + 1e-9:
        raise HTTPException(status_code=400, detail="Available capacity cannot exceed total capacity")
    if {"available_capacity_tonnes", "total_capacity_tonnes"} & set(data):
        held = storage_held_capacity(db, facility.id)
        max_available = max(0.0, new_total - held)
        if available > max_available + 1e-9:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Available capacity cannot exceed {max_available:g} tonnes while {held:g} tonnes "
                    "is held by confirmed or checked-in bookings"
                ),
            )
    for key, value in data.items():
        setattr(facility, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    audit(db, user, "storage_facility_updated", "storage_facility", facility.id, ", ".join(data.keys()), client_ip(request))
    db.commit()
    db.refresh(facility)
    return serialize_storage_facility(facility)


@router.delete("/facilities/{facility_id}")
def deactivate_facility(
    facility_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    facility = get_or_404(db, StorageFacility, facility_id, "Storage facility")
    _require_facility_owner(facility, user)
    active = (
        db.query(StorageBooking)
        .filter(
            StorageBooking.facility_id == facility.id,
            StorageBooking.status.in_(["requested", "confirmed", "checked_in", "active"]),
        )
        .count()
    )
    if active:
        raise HTTPException(
            status_code=400,
            detail="This facility has active or pending bookings. Resolve them before deactivating it.",
        )
    facility.is_active = False
    db.commit()
    audit(db, user, "storage_facility_deactivated", "storage_facility", facility.id, facility.name, client_ip(request))
    db.commit()
    return {"message": "Storage facility deactivated", "id": facility.id}


@router.post("/quote")
def quote_booking(
    payload: StorageQuoteRequest,
    db: Session = Depends(get_db),
):
    facility = get_or_404(db, StorageFacility, payload.facility_id, "Storage facility")
    if not facility.is_active:
        # Match the public facility detail endpoint: inactive facilities and
        # their provider contact details must not be disclosed by a quote.
        raise HTTPException(status_code=404, detail="Storage facility not found")
    crop = get_or_404(db, Crop, payload.crop_id, "Crop")
    compatible, reason = facility_crop_compatibility(facility, crop)
    capacity_ok = facility_is_available(facility, payload.quantity_tonnes)
    dates_ok = payload.start_date >= date.today() and payload.end_date > payload.start_date
    cost = storage_cost_breakdown(facility, payload.quantity_tonnes, payload.start_date, payload.end_date)
    return {
        "facility": serialize_storage_facility(facility),
        "crop": {"id": crop.id, "name": crop.name, "default_storage_type": crop.default_storage_type},
        "compatibility": {"compatible": compatible, "reason": reason},
        "capacity": {
            "requested_tonnes": payload.quantity_tonnes,
            "available_tonnes": facility.available_capacity_tonnes,
            "capacity_ok": capacity_ok,
        },
        "dates_ok": dates_ok,
        "cost": cost,
        "can_book": bool(facility.is_active and compatible and capacity_ok and dates_ok),
        "note": "Estimate only. Capacity is held when the provider confirms the booking, not when it is requested.",
    }


def facility_is_available(facility: StorageFacility, quantity_tonnes: float) -> bool:
    return bool(facility.is_active) and float(facility.available_capacity_tonnes or 0) + 1e-9 >= quantity_tonnes


# ---------------------------------------------------------------------------
# Storage bookings
# ---------------------------------------------------------------------------
@router.post("/bookings", status_code=201)
def create_booking(
    payload: StorageBookingCreate,
    request: Request,
    user: User = Depends(require_roles(*FARMER_ROLES)),
    db: Session = Depends(get_db),
):
    facility = get_or_404(db, StorageFacility, payload.facility_id, "Storage facility")
    crop = get_or_404(db, Crop, payload.crop_id, "Crop")
    if not facility.is_active:
        raise HTTPException(status_code=400, detail="This storage facility is not currently accepting bookings")
    _validate_dates(payload.start_date, payload.end_date)
    _compatibility_or_400(facility, crop)
    ensure_capacity_available(facility, payload.quantity_tonnes)
    cost = storage_cost_breakdown(facility, payload.quantity_tonnes, payload.start_date, payload.end_date)
    booking = StorageBooking(
        facility_id=facility.id,
        farmer_id=user.id,
        crop_id=crop.id,
        quantity_tonnes=payload.quantity_tonnes,
        start_date=payload.start_date,
        end_date=payload.end_date,
        total_cost=cost["total_cost"],
        status="requested",
        notes=payload.notes.strip(),
        is_demo=False,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    notify(
        db,
        facility.provider_id,
        "New storage booking request",
        f"{user.full_name} requested {payload.quantity_tonnes:g} t of {crop.name} at {facility.name} "
        f"from {payload.start_date} to {payload.end_date}.",
        "storage",
        "/storage/provider",
    )
    audit(
        db,
        user,
        "storage_booking_requested",
        "storage_booking",
        booking.id,
        f"{facility.name} | {payload.quantity_tonnes:g} t {crop.name}",
        client_ip(request),
    )
    db.commit()
    db.refresh(booking)
    return serialize_storage_booking(booking)


@router.get("/bookings")
def list_bookings(
    status: Optional[str] = None,
    facility_id: Optional[int] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(StorageBooking)
    if _is_admin(user):
        pass
    elif user.role_name in FARMER_ROLES:
        query = query.filter(StorageBooking.farmer_id == user.id)
    elif user.role_name == PROVIDER_ROLE:
        query = query.join(StorageFacility, StorageBooking.facility_id == StorageFacility.id).filter(
            StorageFacility.provider_id == user.id
        )
    else:
        raise HTTPException(status_code=403, detail="Storage bookings are not available for this role")
    if facility_id:
        query = query.filter(StorageBooking.facility_id == facility_id)
    if status:
        normalized = normalize_storage_status(status)
        aliases = [normalized] + [raw for raw, canonical in {"active": "checked_in"}.items() if canonical == normalized]
        query = query.filter(StorageBooking.status.in_(aliases))
    query = query.order_by(StorageBooking.created_at.desc())
    result = paginate(query, page, page_size)
    result["items"] = [serialize_storage_booking(b) for b in result["items"]]
    return result


@router.get("/bookings/{booking_id}")
def get_booking(
    booking_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = get_or_404(db, StorageBooking, booking_id, "Storage booking")
    _booking_access(booking, user)
    return serialize_storage_booking(booking)


@router.post("/bookings/{booking_id}/status")
def update_booking_status(
    booking_id: int,
    payload: StorageBookingAction,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = get_or_404(db, StorageBooking, booking_id, "Storage booking")
    access = _booking_access(booking, user)
    action = payload.action
    if action not in STORAGE_TRANSITIONS.get(booking.status, set()):
        raise HTTPException(
            status_code=400,
            detail=f"Action '{action}' is not allowed from booking status '{normalize_storage_status(booking.status)}'",
        )
    if action == "cancel":
        if access not in {"farmer", "provider", "admin"}:
            raise HTTPException(status_code=403, detail="You cannot cancel this booking")
    elif access not in {"provider", "admin"}:
        raise HTTPException(status_code=403, detail="Only the storage provider can perform this action")

    target = STORAGE_ACTION_TARGET[action]
    previous = booking.status
    facility = booking.facility
    crop = booking.crop
    if not facility or not crop:
        raise HTTPException(status_code=400, detail="Booking is missing its facility or crop")
    # Lock the facility before claiming the booking so every capacity change
    # (confirm reserve, cancel/complete release, manual edit) takes row locks
    # in the same order and a concurrent edit cannot miss a held booking.
    locked = lock_storage_facility(db, facility.id)
    if locked is not None:
        facility = locked

    if action == "confirm":
        _validate_dates(booking.start_date, booking.end_date)
        _compatibility_or_400(facility, crop)
        claimed = claim_storage_transition(db, booking.id, [previous], target)
        if not claimed:
            db.rollback()
            raise HTTPException(status_code=409, detail="This booking was already processed by another request")
        if not reserve_storage_capacity(db, facility.id, float(booking.quantity_tonnes)):
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Capacity is no longer available at this facility. The booking was not confirmed.",
            )
    elif action in {"check_in", "complete", "reject"}:
        claimed = claim_storage_transition(db, booking.id, [previous], target)
        if not claimed:
            db.rollback()
            raise HTTPException(status_code=409, detail="This booking was already processed by another request")
        if action == "complete" and previous in CAPACITY_HELD_STATUSES:
            release_storage_capacity(db, facility.id, float(booking.quantity_tonnes))
    elif action == "cancel":
        claimed = claim_storage_transition(db, booking.id, [previous], target)
        if not claimed:
            db.rollback()
            raise HTTPException(status_code=409, detail="This booking was already processed by another request")
        if previous in CAPACITY_HELD_STATUSES:
            release_storage_capacity(db, facility.id, float(booking.quantity_tonnes))
    else:  # pragma: no cover - guarded by Literal schema
        raise HTTPException(status_code=400, detail="Unsupported action")

    db.flush()
    db.refresh(booking)
    if payload.note:
        booking.notes = (booking.notes + f"\n[{utcnow():%Y-%m-%d %H:%M}] {payload.note.strip()}").strip()
    action_titles = {
        "confirm": "Storage booking confirmed",
        "reject": "Storage booking rejected",
        "check_in": "Produce checked in",
        "complete": "Storage booking completed",
        "cancel": "Storage booking cancelled",
    }
    if action == "cancel":
        recipient = facility.provider_id if access == "farmer" else booking.farmer_id
        link = "/storage/provider" if access == "farmer" else "/storage"
    else:
        recipient = booking.farmer_id
        link = "/storage"
    notify(
        db,
        recipient,
        action_titles[action],
        f"{crop.name} at {facility.name} ({booking.quantity_tonnes:g} t) is now "
        f"{normalize_storage_status(target).replace('_', ' ')}."
        + (f" Note: {payload.note.strip()}" if payload.note else ""),
        "storage",
        link,
    )
    audit(
        db,
        user,
        f"storage_booking_{target}",
        "storage_booking",
        booking.id,
        payload.note[:300],
        client_ip(request),
    )
    db.commit()
    db.refresh(booking)
    return serialize_storage_booking(booking)
