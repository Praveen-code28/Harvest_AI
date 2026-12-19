"""Transport providers, vehicles, bookings and manual delivery status tracking."""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.deps import client_ip, get_current_user, get_optional_user, require_roles
from app.core.roles import BUYER_ROLES, RoleName, as_values
from app.core.services import audit, get_or_404, notify, paginate
from app.db.base import utcnow
from app.db.session import get_db
from app.models import Order, TransportBooking, TransportProvider, User, Vehicle
from app.schemas import (
    EstimateRequest,
    TransportBookingAction,
    TransportBookingCreate,
    TransportProviderProfileUpdate,
    VehicleCreate,
    VehicleUpdate,
)
from app.services.logistics import (
    TRANSPORT_ACTIONS,
    TRANSPORT_ACTIVE_STATUSES,
    TRANSPORT_TARGET,
    add_transport_event,
    claim_transport_transition,
    normalize_transport_status,
    serialize_transport_booking,
    serialize_transport_provider,
    serialize_vehicle,
    transport_cost_breakdown,
    transport_distance_km,
)

router = APIRouter(prefix="/transport", tags=["transport"])

PROVIDER_ROLE = RoleName.TRANSPORT_PROVIDER.value
ADMIN_ROLE = RoleName.ADMIN.value
FARMER_ROLES = {RoleName.FARMER.value, RoleName.FPO_ADMIN.value}
REQUESTER_ROLES = FARMER_ROLES | as_values(BUYER_ROLES)


def _provider_for_user(db: Session, user: User, create: bool = False) -> Optional[TransportProvider]:
    provider = db.query(TransportProvider).filter(TransportProvider.user_id == user.id).first()
    if not provider and create and user.role_name == PROVIDER_ROLE:
        provider = TransportProvider(
            user_id=user.id,
            company_name=user.full_name,
            service_areas=[],
            base_rate_per_km=18.0,
            min_charge=500.0,
            is_active=True,
            is_verified=bool(user.is_verified),
            is_demo=False,
        )
        db.add(provider)
        db.flush()
    return provider


def _is_admin(user: User) -> bool:
    return user.role_name == ADMIN_ROLE


def _booking_access(db: Session, booking: TransportBooking, user: User) -> str:
    if _is_admin(user):
        return "admin"
    if booking.requester_id == user.id:
        return "requester"
    if user.role_name == PROVIDER_ROLE:
        provider = _provider_for_user(db, user)
        if provider and booking.provider_id == provider.id:
            return "provider"
    raise HTTPException(status_code=403, detail="You do not have access to this transport booking")


def _validate_vehicle(vehicle: Vehicle, provider_id: int, weight_kg: float) -> None:
    if vehicle.provider_id != provider_id:
        raise HTTPException(status_code=400, detail="The selected vehicle belongs to another transport provider")
    if not vehicle.is_available:
        raise HTTPException(status_code=400, detail="The selected vehicle is currently marked unavailable")
    if float(vehicle.capacity_kg or 0) + 1e-9 < weight_kg:
        raise HTTPException(
            status_code=400,
            detail=f"The selected vehicle carries {vehicle.capacity_kg:g} kg, less than the {weight_kg:g} kg load",
        )


# ---------------------------------------------------------------------------
# Provider profile and dashboard
# ---------------------------------------------------------------------------
@router.get("/provider/profile")
def get_provider_profile(
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    provider = _provider_for_user(db, user, create=True)
    db.commit()
    db.refresh(provider)
    return serialize_transport_provider(provider)


@router.patch("/provider/profile")
def update_provider_profile(
    payload: TransportProviderProfileUpdate,
    request: Request,
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    provider = _provider_for_user(db, user, create=True)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if value is not None:
            setattr(provider, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    audit(db, user, "transport_provider_profile_updated", "transport_provider", provider.id, ", ".join(data.keys()), client_ip(request))
    db.commit()
    db.refresh(provider)
    return serialize_transport_provider(provider)


@router.get("/provider/overview")
def provider_overview(
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    provider = _provider_for_user(db, user, create=True)
    db.commit()
    db.refresh(provider)
    vehicles = list(provider.vehicles or [])
    bookings = (
        db.query(TransportBooking)
        .filter(TransportBooking.provider_id == provider.id)
        .order_by(TransportBooking.created_at.desc())
        .all()
    )
    status_counts: dict[str, int] = {}
    for booking in bookings:
        key = normalize_transport_status(booking.status)
        status_counts[key] = status_counts.get(key, 0) + 1
    delivered_value = sum(
        float(b.estimated_cost or 0)
        for b in bookings
        if normalize_transport_status(b.status) == "delivered"
    )
    return {
        "generated_at": utcnow().isoformat(),
        "provider": serialize_transport_provider(provider),
        "vehicles": [serialize_vehicle(v) for v in vehicles],
        "recent_bookings": [serialize_transport_booking(b, include_events=False) for b in bookings[:10]],
        "summary": {
            "vehicles": len(vehicles),
            "available_vehicles": sum(1 for v in vehicles if v.is_available),
            "refrigerated_vehicles": sum(1 for v in vehicles if v.refrigerated),
            "bookings": len(bookings),
            "pending_requests": status_counts.get("requested", 0),
            "accepted_bookings": status_counts.get("accepted", 0),
            "assigned_bookings": status_counts.get("pickup_assigned", 0),
            "in_transit_bookings": status_counts.get("in_transit", 0),
            "delivered_bookings": status_counts.get("delivered", 0),
            "cancelled_bookings": status_counts.get("cancelled", 0),
            "demo_bookings": sum(1 for b in bookings if b.is_demo),
            "delivered_value": round(delivered_value, 2),
        },
        "note": (
            "Delivery statuses are manually updated by the provider. Estimated cost is not a settled payment "
            "and no live GPS tracking is configured."
        ),
    }


# ---------------------------------------------------------------------------
# Vehicle management
# ---------------------------------------------------------------------------
@router.get("/provider/vehicles")
def list_vehicles(
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    provider = _provider_for_user(db, user, create=True)
    db.commit()
    db.refresh(provider)
    return {"items": [serialize_vehicle(v) for v in provider.vehicles], "total": len(provider.vehicles)}


@router.post("/provider/vehicles", status_code=201)
def create_vehicle(
    payload: VehicleCreate,
    request: Request,
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    provider = _provider_for_user(db, user, create=True)
    registration = payload.registration_number.strip().upper()
    duplicate = (
        db.query(Vehicle)
        .filter(Vehicle.provider_id == provider.id, Vehicle.registration_number == registration)
        .first()
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="A vehicle with this registration number already exists")
    vehicle = Vehicle(
        provider_id=provider.id,
        registration_number=registration,
        vehicle_type=payload.vehicle_type,
        capacity_kg=payload.capacity_kg,
        refrigerated=payload.refrigerated,
        is_available=True,
        driver_name=payload.driver_name.strip(),
        driver_phone=payload.driver_phone.strip(),
        supported_produce_types=payload.supported_produce_types,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    audit(db, user, "vehicle_created", "vehicle", vehicle.id, f"{vehicle.registration_number} | {vehicle.capacity_kg:g} kg", client_ip(request))
    db.commit()
    return serialize_vehicle(vehicle)


@router.patch("/provider/vehicles/{vehicle_id}")
def update_vehicle(
    vehicle_id: int,
    payload: VehicleUpdate,
    request: Request,
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    provider = _provider_for_user(db, user)
    if not provider:
        raise HTTPException(status_code=404, detail="Transport provider profile not found")
    vehicle = get_or_404(db, Vehicle, vehicle_id, "Vehicle")
    if vehicle.provider_id != provider.id:
        raise HTTPException(status_code=403, detail="You can only manage your own vehicles")
    data = payload.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(status_code=400, detail="Provide at least one field to update")
    if data.get("capacity_kg") is not None:
        active_loads = (
            db.query(TransportBooking)
            .filter(
                TransportBooking.vehicle_id == vehicle.id,
                TransportBooking.status.in_(list(TRANSPORT_ACTIVE_STATUSES)),
            )
            .all()
        )
        for booking in active_loads:
            if float(data["capacity_kg"]) + 1e-9 < float(booking.weight_kg or 0):
                raise HTTPException(
                    status_code=400,
                    detail=f"Capacity cannot be below active booking load ({booking.weight_kg:g} kg)",
                )
    for key, value in data.items():
        setattr(vehicle, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    audit(db, user, "vehicle_updated", "vehicle", vehicle.id, ", ".join(data.keys()), client_ip(request))
    db.commit()
    db.refresh(vehicle)
    return serialize_vehicle(vehicle)


@router.delete("/provider/vehicles/{vehicle_id}")
def delete_vehicle(
    vehicle_id: int,
    request: Request,
    user: User = Depends(require_roles(PROVIDER_ROLE)),
    db: Session = Depends(get_db),
):
    provider = _provider_for_user(db, user)
    if not provider:
        raise HTTPException(status_code=404, detail="Transport provider profile not found")
    vehicle = get_or_404(db, Vehicle, vehicle_id, "Vehicle")
    if vehicle.provider_id != provider.id:
        raise HTTPException(status_code=403, detail="You can only manage your own vehicles")
    bookings = db.query(TransportBooking).filter(TransportBooking.vehicle_id == vehicle.id).count()
    if bookings:
        raise HTTPException(
            status_code=400,
            detail="This vehicle is referenced by delivery history. Mark it unavailable instead of deleting it.",
        )
    db.delete(vehicle)
    db.commit()
    audit(db, user, "vehicle_deleted", "vehicle", vehicle_id, vehicle.registration_number, client_ip(request))
    db.commit()
    return {"message": "Vehicle removed", "id": vehicle_id}


# ---------------------------------------------------------------------------
# Provider discovery and cost estimate
# ---------------------------------------------------------------------------
@router.get("/providers")
def list_providers(
    q: Optional[str] = None,
    service_area: Optional[str] = None,
    vehicle_type: Optional[str] = None,
    refrigerated: Optional[bool] = None,
    min_capacity_kg: Optional[float] = Query(default=None, ge=0),
    sort: str = "price",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    query = db.query(TransportProvider).filter(TransportProvider.is_active.is_(True))
    providers = query.all()
    items = []
    for provider in providers:
        if q:
            like = q.strip().lower()
            haystack = " ".join(
                [provider.company_name or ""] + [str(a) for a in (provider.service_areas or [])]
            ).lower()
            if like not in haystack:
                continue
        if service_area:
            areas = [str(a).strip().lower() for a in (provider.service_areas or [])]
            if service_area.strip().lower() not in areas:
                continue
        available = [v for v in provider.vehicles if v.is_available]
        if vehicle_type:
            available = [v for v in available if v.vehicle_type == vehicle_type]
        if refrigerated is not None:
            available = [v for v in available if bool(v.refrigerated) == refrigerated]
        if min_capacity_kg is not None:
            available = [v for v in available if float(v.capacity_kg or 0) >= min_capacity_kg]
        if not available:
            continue
        data = serialize_transport_provider(provider, include_vehicles=True, public_only=True)
        data["vehicles"] = [serialize_vehicle(v) for v in available]
        data["available_vehicle_count"] = len(available)
        data["max_capacity_kg"] = max([float(v.capacity_kg or 0) for v in available], default=0)
        if not user:
            data["contact_phone"] = ""
        items.append(data)
    if sort == "price":
        items.sort(key=lambda i: (i["base_rate_per_km"], -i["max_capacity_kg"]))
    elif sort == "capacity":
        items.sort(key=lambda i: -i["max_capacity_kg"])
    elif sort == "verified":
        items.sort(key=lambda i: (not i["is_verified"], i["base_rate_per_km"]))
    total = len(items)
    start = (page - 1) * page_size
    return {
        "items": items[start : start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
        "note": "Rates are provider-configured estimates. Confirm the trip cost with the provider before dispatch.",
    }


@router.get("/providers/{provider_id}")
def get_provider(
    provider_id: int,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    provider = get_or_404(db, TransportProvider, provider_id, "Transport provider")
    if not provider.is_active:
        raise HTTPException(status_code=404, detail="Transport provider not found")
    data = serialize_transport_provider(provider, include_vehicles=True, public_only=True)
    if not user:
        data["contact_phone"] = ""
    return data


@router.post("/estimate")
def estimate_transport(
    payload: EstimateRequest,
    db: Session = Depends(get_db),
):
    provider = None
    if payload.provider_id:
        provider = get_or_404(db, TransportProvider, payload.provider_id, "Transport provider")
        if not provider.is_active:
            raise HTTPException(status_code=400, detail="This transport provider is not accepting bookings")
    distance = transport_distance_km(
        payload.distance_km,
        payload.pickup_latitude,
        payload.pickup_longitude,
        payload.drop_latitude,
        payload.drop_longitude,
    )
    if distance <= 0:
        raise HTTPException(
            status_code=400,
            detail="Provide a positive distance_km or complete pickup and drop coordinates",
        )
    if provider is None:
        provider = TransportProvider(company_name="Platform default rate", base_rate_per_km=18.0, min_charge=500.0)
    cost = transport_cost_breakdown(provider, distance)
    vehicles = []
    if payload.provider_id and payload.weight_kg:
        vehicles = [
            serialize_vehicle(v)
            for v in provider.vehicles
            if v.is_available and float(v.capacity_kg or 0) + 1e-9 >= payload.weight_kg
        ]
    return {
        "provider_id": payload.provider_id,
        "provider_name": provider.company_name,
        "weight_kg": payload.weight_kg,
        "cost": cost,
        "eligible_vehicles": vehicles,
        "note": "Estimate only. No live GPS tracking is included.",
    }


# ---------------------------------------------------------------------------
# Transport bookings and delivery lifecycle
# ---------------------------------------------------------------------------
@router.post("/bookings", status_code=201)
def create_booking(
    payload: TransportBookingCreate,
    request: Request,
    user: User = Depends(require_roles(*REQUESTER_ROLES)),
    db: Session = Depends(get_db),
):
    provider = get_or_404(db, TransportProvider, payload.provider_id, "Transport provider")
    if not provider.is_active:
        raise HTTPException(status_code=400, detail="This transport provider is not accepting bookings")
    distance = transport_distance_km(
        payload.distance_km,
        payload.pickup_latitude,
        payload.pickup_longitude,
        payload.drop_latitude,
        payload.drop_longitude,
    )
    if distance <= 0:
        raise HTTPException(
            status_code=400,
            detail="Provide a positive distance_km or complete pickup and drop coordinates",
        )
    if payload.scheduled_date and payload.scheduled_date < date.today():
        raise HTTPException(status_code=400, detail="Scheduled pickup date cannot be in the past")

    vehicle = None
    if payload.vehicle_id:
        vehicle = get_or_404(db, Vehicle, payload.vehicle_id, "Vehicle")
        _validate_vehicle(vehicle, provider.id, payload.weight_kg)
    else:
        capable = [
            v
            for v in provider.vehicles
            if v.is_available and float(v.capacity_kg or 0) + 1e-9 >= payload.weight_kg
        ]
        if not capable:
            raise HTTPException(
                status_code=400,
                detail=f"This provider has no available vehicle with capacity for a {payload.weight_kg:g} kg load",
            )

    if payload.order_id:
        order = get_or_404(db, Order, payload.order_id, "Order")
        if user.id not in {order.buyer_id, order.farmer_id} and not _is_admin(user):
            raise HTTPException(status_code=403, detail="You are not a party to this order")
        existing = (
            db.query(TransportBooking)
            .filter(
                TransportBooking.order_id == order.id,
                TransportBooking.status.in_(list(TRANSPORT_ACTIVE_STATUSES)),
            )
            .first()
        )
        if existing:
            raise HTTPException(status_code=409, detail="This order already has an active transport booking")

    cost = transport_cost_breakdown(provider, distance)
    booking = TransportBooking(
        provider_id=provider.id,
        vehicle_id=vehicle.id if vehicle else None,
        order_id=payload.order_id,
        requester_id=user.id,
        pickup_location=payload.pickup_location.strip(),
        pickup_latitude=payload.pickup_latitude,
        pickup_longitude=payload.pickup_longitude,
        drop_location=payload.drop_location.strip(),
        drop_latitude=payload.drop_latitude,
        drop_longitude=payload.drop_longitude,
        distance_km=distance,
        scheduled_date=payload.scheduled_date,
        cargo_description=payload.cargo_description.strip(),
        weight_kg=payload.weight_kg,
        estimated_cost=cost["estimated_cost"],
        status="requested",
        tracking_note="Booking requested; awaiting provider acceptance.",
        is_demo=False,
    )
    db.add(booking)
    db.flush()
    add_transport_event(db, booking.id, "requested", "Booking requested by customer.", user.id)
    db.commit()
    db.refresh(booking)
    notify(
        db,
        provider.user_id,
        "New transport booking request",
        f"{user.full_name} requested a {payload.weight_kg:g} kg trip from {booking.pickup_location} "
        f"to {booking.drop_location} on {payload.scheduled_date or 'a date to be confirmed'}.",
        "transport",
        "/transport/provider",
    )
    audit(db, user, "transport_booking_requested", "transport_booking", booking.id, f"{booking.pickup_location} → {booking.drop_location}", client_ip(request))
    db.commit()
    db.refresh(booking)
    return serialize_transport_booking(booking)


@router.get("/bookings")
def list_bookings(
    status: Optional[str] = None,
    provider_id: Optional[int] = None,
    order_id: Optional[int] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(TransportBooking)
    if _is_admin(user):
        pass
    elif user.role_name == PROVIDER_ROLE:
        provider = _provider_for_user(db, user)
        if not provider:
            return {"items": [], "total": 0, "page": page, "page_size": page_size, "pages": 1}
        query = query.filter(TransportBooking.provider_id == provider.id)
    elif user.role_name in REQUESTER_ROLES:
        query = query.filter(TransportBooking.requester_id == user.id)
    else:
        raise HTTPException(status_code=403, detail="Transport bookings are not available for this role")
    if provider_id:
        query = query.filter(TransportBooking.provider_id == provider_id)
    if order_id:
        query = query.filter(TransportBooking.order_id == order_id)
    if status:
        normalized = normalize_transport_status(status)
        aliases = [normalized] + [raw for raw, canonical in {"assigned": "pickup_assigned"}.items() if canonical == normalized]
        query = query.filter(TransportBooking.status.in_(aliases))
    query = query.order_by(TransportBooking.created_at.desc())
    result = paginate(query, page, page_size)
    result["items"] = [serialize_transport_booking(b, include_events=False) for b in result["items"]]
    return result


@router.get("/bookings/{booking_id}")
def get_booking(
    booking_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = get_or_404(db, TransportBooking, booking_id, "Transport booking")
    _booking_access(db, booking, user)
    return serialize_transport_booking(booking, include_events=True)


@router.get("/bookings/{booking_id}/tracking")
def track_booking(
    booking_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = get_or_404(db, TransportBooking, booking_id, "Transport booking")
    _booking_access(db, booking, user)
    data = serialize_transport_booking(booking, include_events=True)
    return {
        "booking_id": booking.id,
        "status": data["status"],
        "vehicle": data["vehicle"],
        "events": data["events"],
        "tracking_note": booking.tracking_note,
        "disclaimer": data["tracking_disclaimer"],
        "order_id": booking.order_id,
    }


@router.post("/bookings/{booking_id}/status")
def update_booking_status(
    booking_id: int,
    payload: TransportBookingAction,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = get_or_404(db, TransportBooking, booking_id, "Transport booking")
    access = _booking_access(db, booking, user)
    action = payload.action
    if action not in TRANSPORT_ACTIONS or booking.status not in TRANSPORT_ACTIONS[action]:
        raise HTTPException(
            status_code=400,
            detail=f"Action '{action}' is not allowed from booking status '{normalize_transport_status(booking.status)}'",
        )
    provider_actions = {"accept", "reject", "assign_vehicle", "pick_up", "start_transit", "deliver"}
    if action in provider_actions and access not in {"provider", "admin"}:
        raise HTTPException(status_code=403, detail="Only the transport provider can perform this action")
    if action == "cancel" and access == "requester" and booking.status not in {
        "requested",
        "accepted",
        "pickup_assigned",
        "assigned",
    }:
        raise HTTPException(status_code=403, detail="After pickup, only the provider or an administrator can cancel this trip")

    target = TRANSPORT_TARGET[action]
    vehicle_id = payload.vehicle_id
    if action == "assign_vehicle" and not vehicle_id:
        raise HTTPException(status_code=400, detail="Select a vehicle to assign")
    if action in {"accept", "assign_vehicle"}:
        candidate_id = vehicle_id or booking.vehicle_id
        if candidate_id:
            vehicle = get_or_404(db, Vehicle, candidate_id, "Vehicle")
            _validate_vehicle(vehicle, booking.provider_id, float(booking.weight_kg or 0))
            vehicle_id = vehicle.id
            target = "pickup_assigned"
        elif action == "assign_vehicle":
            raise HTTPException(status_code=400, detail="Select a vehicle to assign")
    if action in {"pick_up", "start_transit", "deliver"} and not booking.vehicle_id and not vehicle_id:
        raise HTTPException(status_code=400, detail="Assign a vehicle before updating pickup/delivery status")

    default_notes = {
        "accept": "Booking accepted by the transport provider.",
        "reject": "Booking rejected by the transport provider.",
        "assign_vehicle": "Vehicle assigned and pickup scheduled.",
        "pick_up": "Produce picked up from the pickup location.",
        "start_transit": "Vehicle is in transit to the drop location.",
        "deliver": "Delivery completed and cargo handed over.",
        "cancel": "Booking cancelled.",
    }
    note = (payload.note.strip() or default_notes[action])[:500]
    claimed = claim_transport_transition(db, booking.id, [booking.status], target, note)
    if not claimed:
        db.rollback()
        raise HTTPException(status_code=409, detail="This booking was already updated by another request")
    if vehicle_id:
        db.query(TransportBooking).filter(TransportBooking.id == booking.id).update(
            {TransportBooking.vehicle_id: vehicle_id}, synchronize_session=False
        )
    add_transport_event(db, booking.id, target, note, user.id)

    title = {
        "accept": "Transport booking accepted",
        "reject": "Transport booking rejected",
        "assign_vehicle": "Vehicle assigned",
        "pick_up": "Produce picked up",
        "start_transit": "Delivery in transit",
        "deliver": "Delivery completed",
        "cancel": "Transport booking cancelled",
    }[action]
    if action == "cancel":
        recipient = booking.provider.user_id if access == "requester" else booking.requester_id
        link = "/transport/provider" if access == "requester" else "/transport"
    else:
        recipient = booking.requester_id
        link = "/transport"
    notify(
        db,
        recipient,
        title,
        f"Trip {booking.pickup_location} → {booking.drop_location} ({booking.weight_kg:g} kg): {note}",
        "transport",
        link,
    )
    if action == "deliver" and booking.order_id:
        order = db.get(Order, booking.order_id)
        if order:
            for party_id in {order.buyer_id, order.farmer_id}:
                if party_id != recipient:
                    notify(
                        db,
                        party_id,
                        "Order delivery completed",
                        f"Transport for order {order.order_number} was marked delivered.",
                        "order",
                        "/buyer" if party_id == order.buyer_id else "/farmer",
                    )
    audit(db, user, f"transport_booking_{target}", "transport_booking", booking.id, note, client_ip(request))
    db.commit()
    db.refresh(booking)
    return serialize_transport_booking(booking, include_events=True)
