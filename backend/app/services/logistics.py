"""Storage and transport business rules.

The route modules stay thin; pricing, crop compatibility, capacity accounting
and lifecycle validation live here so they can be unit tested and reused by the
admin routes.
"""
from datetime import date
from typing import Iterable, Optional

from fastapi import HTTPException
from sqlalchemy import case
from sqlalchemy.orm import Session

from app.core.geo import haversine_km
from app.db.base import utcnow
from app.models import (
    Crop,
    StorageBooking,
    StorageFacility,
    StorageProviderProfile,
    TransportBooking,
    TransportBookingEvent,
    TransportProvider,
    Vehicle,
)

# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
STORAGE_STATUS_ALIASES = {"active": "checked_in"}

STORAGE_TRANSITIONS = {
    "requested": {"confirm", "reject", "cancel"},
    "confirmed": {"check_in", "cancel"},
    "checked_in": {"complete", "cancel"},
    "active": {"complete", "cancel"},
    "completed": set(),
    "rejected": set(),
    "cancelled": set(),
}

STORAGE_ACTION_TARGET = {
    "confirm": "confirmed",
    "reject": "rejected",
    "check_in": "checked_in",
    "complete": "completed",
    "cancel": "cancelled",
}

CAPACITY_HELD_STATUSES = {"confirmed", "checked_in", "active"}


def normalize_storage_status(status: str) -> str:
    return STORAGE_STATUS_ALIASES.get(status, status)


def storage_duration_days(start_date: date, end_date: date) -> int:
    return max(0, (end_date - start_date).days)


def storage_cost_breakdown(
    facility: StorageFacility, quantity_tonnes: float, start_date: date, end_date: date
) -> dict:
    """Deterministic booking estimate: tonnes x price per tonne-month x months."""
    days = storage_duration_days(start_date, end_date)
    months = days / 30.0
    total = round(quantity_tonnes * float(facility.price_per_tonne_month or 0) * months, 2)
    return {
        "duration_days": days,
        "billable_months": round(months, 2),
        "quantity_tonnes": round(quantity_tonnes, 3),
        "price_per_tonne_month": facility.price_per_tonne_month,
        "billing_unit": "tonne_month",
        "total_cost": total,
        "pricing_rule": "quantity_tonnes × price_per_tonne_month × (duration_days ÷ 30)",
    }


def facility_crop_compatibility(facility: StorageFacility, crop: Crop) -> tuple[bool, str]:
    """Explainable crop/facility compatibility check.

    If the provider listed suitable crops, the crop must be on that list. If the
    list is empty we fall back to the crop's storage type and perishability.
    """
    suitable = [str(item).strip().lower() for item in (facility.suitable_crops or []) if str(item).strip()]
    if suitable:
        if crop.name.strip().lower() in suitable:
            return True, f"{crop.name} is listed as suitable for this facility."
        return False, (
            f"{crop.name} is not listed for this {facility.facility_type.replace('_', ' ')} facility. "
            f"Suitable crops: {', '.join(suitable)}."
        )
    if facility.facility_type == "dry":
        if crop.default_storage_type == "dry" and not crop.is_perishable:
            return True, f"{crop.name} is a dry-storage crop and fits this warehouse."
        return False, f"{crop.name} needs {crop.default_storage_type.replace('_', ' ')} storage, not a dry warehouse."
    if crop.default_storage_type == facility.facility_type or crop.is_perishable:
        return True, f"{crop.name} can be stored in a {facility.facility_type.replace('_', ' ')} facility."
    return False, f"{crop.name} requires {crop.default_storage_type.replace('_', ' ')} storage."


def serialize_storage_provider_profile(profile: StorageProviderProfile, include_user: bool = True) -> dict:
    data = {
        "id": profile.id,
        "user_id": profile.user_id,
        "company_name": profile.company_name,
        "contact_person": profile.contact_person,
        "contact_phone": profile.contact_phone,
        "address": profile.address,
        "district": profile.district,
        "state": profile.state,
        "service_areas": profile.service_areas or [],
        "is_active": bool(profile.is_active),
        "is_verified": bool(profile.is_verified),
        "is_demo": bool(profile.is_demo),
        "created_at": profile.created_at.isoformat() if profile.created_at else None,
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }
    if include_user and profile.user:
        data["account"] = {
            "id": profile.user.id,
            "full_name": profile.user.full_name,
            "email": profile.user.email,
            "phone": profile.user.phone,
        }
    return data


def serialize_storage_facility(facility: StorageFacility, include_provider: bool = True) -> dict:
    total = float(facility.total_capacity_tonnes or 0)
    available = float(facility.available_capacity_tonnes or 0)
    occupied = max(0.0, round(total - available, 4))
    data = {
        "id": facility.id,
        "provider_id": facility.provider_id,
        "name": facility.name,
        "facility_type": facility.facility_type,
        "address": facility.address,
        "district": facility.district,
        "state": facility.state,
        "latitude": facility.latitude,
        "longitude": facility.longitude,
        "total_capacity_tonnes": round(total, 3),
        "available_capacity_tonnes": round(available, 3),
        "occupied_capacity_tonnes": occupied,
        "utilization_pct": round(occupied / total * 100, 1) if total else 0.0,
        "price_per_tonne_month": facility.price_per_tonne_month,
        "billing_unit": "tonne_month",
        "suitable_crops": facility.suitable_crops or [],
        "temperature_range": facility.temperature_range,
        "humidity_range": facility.humidity_range,
        "contact_phone": facility.contact_phone,
        "is_active": bool(facility.is_active),
        "is_verified": bool(facility.is_verified),
        "is_demo": bool(facility.is_demo),
        "created_at": facility.created_at.isoformat() if facility.created_at else None,
        "updated_at": facility.updated_at.isoformat() if facility.updated_at else None,
    }
    if include_provider and facility.provider:
        provider_profile = getattr(facility.provider, "storage_provider_profile", None)
        data["provider"] = {
            "id": facility.provider.id,
            "full_name": facility.provider.full_name,
            "company_name": provider_profile.company_name if provider_profile else facility.provider.full_name,
            "phone": facility.provider.phone,
            "is_verified": bool(provider_profile.is_verified) if provider_profile else facility.provider.is_verified,
        }
    return data


def serialize_storage_booking(booking: StorageBooking, include_contact: bool = True) -> dict:
    facility = booking.facility
    data = {
        "id": booking.id,
        "facility_id": booking.facility_id,
        "facility": {
            "id": facility.id,
            "name": facility.name,
            "facility_type": facility.facility_type,
            "district": facility.district,
            "state": facility.state,
            "price_per_tonne_month": facility.price_per_tonne_month,
            "provider_id": facility.provider_id,
        }
        if facility
        else None,
        "farmer_id": booking.farmer_id,
        "farmer": {
            "id": booking.farmer.id,
            "full_name": booking.farmer.full_name,
            "phone": booking.farmer.phone if include_contact else "",
        }
        if booking.farmer
        else None,
        "crop_id": booking.crop_id,
        "crop": booking.crop.name if booking.crop else "",
        "quantity_tonnes": booking.quantity_tonnes,
        "start_date": booking.start_date.isoformat() if booking.start_date else None,
        "end_date": booking.end_date.isoformat() if booking.end_date else None,
        "duration_days": storage_duration_days(booking.start_date, booking.end_date)
        if booking.start_date and booking.end_date
        else 0,
        "total_cost": booking.total_cost,
        "billing_unit": "tonne_month",
        "status": normalize_storage_status(booking.status),
        "stored_status": booking.status,
        "notes": booking.notes,
        "is_demo": bool(booking.is_demo),
        "created_at": booking.created_at.isoformat() if booking.created_at else None,
        "updated_at": booking.updated_at.isoformat() if booking.updated_at else None,
    }
    return data


def facility_is_available_for(facility: StorageFacility, quantity_tonnes: float) -> bool:
    return bool(facility.is_active) and float(facility.available_capacity_tonnes or 0) + 1e-9 >= quantity_tonnes


def ensure_capacity_available(facility: StorageFacility, quantity_tonnes: float) -> None:
    if not facility.is_active:
        raise HTTPException(status_code=400, detail="This storage facility is not currently accepting bookings")
    available = float(facility.available_capacity_tonnes or 0)
    if quantity_tonnes > available + 1e-9:
        raise HTTPException(
            status_code=400,
            detail=f"Only {available:g} tonnes are currently available at this facility",
        )


def storage_held_capacity(db: Session, facility_id: int) -> float:
    """Tonnes currently committed by confirmed/checked-in bookings."""
    bookings = (
        db.query(StorageBooking)
        .filter(
            StorageBooking.facility_id == facility_id,
            StorageBooking.status.in_(list(CAPACITY_HELD_STATUSES)),
        )
        .all()
    )
    return round(sum(float(booking.quantity_tonnes or 0) for booking in bookings), 6)


def lock_storage_facility(db: Session, facility_id: int) -> Optional[StorageFacility]:
    """Lock one facility row for the rest of the current transaction.

    PostgreSQL emits ``SELECT ... FOR UPDATE`` so capacity edits and booking
    confirmations touching the same facility serialize instead of interleaving
    their held-capacity calculation and capacity update. SQLite has no row
    locks; the dialect omits the clause and its database-level write lock plus
    the conditional UPDATE guards keep the same observable invariants.
    """
    return (
        db.query(StorageFacility)
        .filter(StorageFacility.id == facility_id)
        .populate_existing()
        .with_for_update()
        .one_or_none()
    )


def reserve_storage_capacity(db: Session, facility_id: int, quantity_tonnes: float) -> bool:
    """Atomically hold capacity. Returns False when capacity is insufficient.

    A conditional UPDATE avoids the read-check-write race: two concurrent
    confirmations can never both decrement the same available capacity below
    zero.
    """
    updated = (
        db.query(StorageFacility)
        .filter(
            StorageFacility.id == facility_id,
            StorageFacility.is_active.is_(True),
            StorageFacility.available_capacity_tonnes >= quantity_tonnes,
        )
        .update(
            {
                StorageFacility.available_capacity_tonnes: StorageFacility.available_capacity_tonnes
                - quantity_tonnes,
                StorageFacility.updated_at: utcnow(),
            },
            synchronize_session=False,
        )
    )
    return updated == 1


def release_storage_capacity(db: Session, facility_id: int, quantity_tonnes: float) -> None:
    """Return held capacity, clamped to the facility's total capacity."""
    db.query(StorageFacility).filter(StorageFacility.id == facility_id).update(
        {
            StorageFacility.available_capacity_tonnes: case(
                (
                    StorageFacility.available_capacity_tonnes + quantity_tonnes
                    > StorageFacility.total_capacity_tonnes,
                    StorageFacility.total_capacity_tonnes,
                ),
                else_=StorageFacility.available_capacity_tonnes + quantity_tonnes,
            ),
            StorageFacility.updated_at: utcnow(),
        },
        synchronize_session=False,
    )


def claim_storage_transition(
    db: Session, booking_id: int, from_statuses: Iterable[str], target_status: str
) -> bool:
    """Conditional status transition so an action can only apply once."""
    updated = (
        db.query(StorageBooking)
        .filter(
            StorageBooking.id == booking_id,
            StorageBooking.status.in_(list(from_statuses)),
        )
        .update(
            {StorageBooking.status: target_status, StorageBooking.updated_at: utcnow()},
            synchronize_session=False,
        )
    )
    return updated == 1


# ---------------------------------------------------------------------------
# Transport
# ---------------------------------------------------------------------------
TRANSPORT_STATUS_ALIASES = {"assigned": "pickup_assigned"}

TRANSPORT_ACTIONS = {
    "accept": {"requested"},
    "reject": {"requested"},
    "assign_vehicle": {"accepted", "pickup_assigned", "assigned"},
    "pick_up": {"pickup_assigned", "assigned"},
    "start_transit": {"picked_up"},
    "deliver": {"in_transit"},
    "cancel": {"requested", "accepted", "pickup_assigned", "assigned", "picked_up", "in_transit"},
}

TRANSPORT_TARGET = {
    "accept": "accepted",
    "reject": "rejected",
    "assign_vehicle": "pickup_assigned",
    "pick_up": "picked_up",
    "start_transit": "in_transit",
    "deliver": "delivered",
    "cancel": "cancelled",
}

TRANSPORT_ACTIVE_STATUSES = {
    "requested",
    "accepted",
    "pickup_assigned",
    "assigned",
    "picked_up",
    "in_transit",
}


def normalize_transport_status(status: str) -> str:
    return TRANSPORT_STATUS_ALIASES.get(status, status)


def transport_distance_km(
    distance_km: float,
    pickup_latitude: Optional[float],
    pickup_longitude: Optional[float],
    drop_latitude: Optional[float],
    drop_longitude: Optional[float],
) -> float:
    if distance_km and distance_km > 0:
        return round(float(distance_km), 1)
    computed = haversine_km(pickup_latitude, pickup_longitude, drop_latitude, drop_longitude)
    return float(computed or 0)


def transport_cost_breakdown(provider: TransportProvider, distance_km: float) -> dict:
    base = float(provider.base_rate_per_km or 18)
    minimum = float(provider.min_charge or 0)
    variable = round(base * distance_km, 2)
    total = round(max(minimum, variable), 2)
    return {
        "distance_km": round(distance_km, 1),
        "base_rate_per_km": base,
        "min_charge": minimum,
        "variable_cost": variable,
        "estimated_cost": total,
        "pricing_rule": "max(min_charge, base_rate_per_km × distance_km)",
        "note": "Estimate only. The provider confirms the final trip cost; no live GPS tracking is included.",
    }


def serialize_vehicle(vehicle: Vehicle, include_provider: bool = False) -> dict:
    data = {
        "id": vehicle.id,
        "provider_id": vehicle.provider_id,
        "registration_number": vehicle.registration_number,
        "vehicle_type": vehicle.vehicle_type,
        "capacity_kg": vehicle.capacity_kg,
        "refrigerated": bool(vehicle.refrigerated),
        "is_available": bool(vehicle.is_available),
        "driver_name": vehicle.driver_name,
        "driver_phone": vehicle.driver_phone,
        "supported_produce_types": vehicle.supported_produce_types or [],
        "created_at": vehicle.created_at.isoformat() if vehicle.created_at else None,
        "updated_at": vehicle.updated_at.isoformat() if vehicle.updated_at else None,
    }
    if include_provider and vehicle.provider:
        data["provider"] = {
            "id": vehicle.provider.id,
            "company_name": vehicle.provider.company_name,
        }
    return data


def serialize_transport_provider(
    provider: TransportProvider, include_vehicles: bool = True, public_only: bool = False
) -> dict:
    vehicles = list(provider.vehicles or [])
    if public_only:
        vehicles = [v for v in vehicles if v.is_available]
    data = {
        "id": provider.id,
        "user_id": provider.user_id,
        "company_name": provider.company_name,
        "service_areas": provider.service_areas or [],
        "base_rate_per_km": provider.base_rate_per_km,
        "min_charge": provider.min_charge,
        "is_active": bool(provider.is_active),
        "is_verified": bool(provider.is_verified),
        "is_demo": bool(provider.is_demo),
        "contact_name": provider.user.full_name if provider.user else "",
        "contact_phone": provider.user.phone if provider.user else "",
        "vehicle_count": len(vehicles),
        "available_vehicle_count": sum(1 for v in vehicles if v.is_available),
        "max_capacity_kg": max([float(v.capacity_kg or 0) for v in vehicles], default=0),
        "created_at": provider.created_at.isoformat() if provider.created_at else None,
    }
    if include_vehicles:
        data["vehicles"] = [serialize_vehicle(v) for v in vehicles]
    return data


def serialize_transport_event(event: TransportBookingEvent) -> dict:
    return {
        "id": event.id,
        "status": normalize_transport_status(event.status),
        "stored_status": event.status,
        "note": event.note,
        "actor": event.actor.full_name if event.actor else "system",
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }


def serialize_transport_booking(booking: TransportBooking, include_events: bool = True) -> dict:
    vehicle = booking.vehicle
    provider = booking.provider
    data = {
        "id": booking.id,
        "provider_id": booking.provider_id,
        "provider": {
            "id": provider.id,
            "company_name": provider.company_name,
            "base_rate_per_km": provider.base_rate_per_km,
            "min_charge": provider.min_charge,
        }
        if provider
        else None,
        "vehicle_id": booking.vehicle_id,
        "vehicle": serialize_vehicle(vehicle) if vehicle else None,
        "order_id": booking.order_id,
        "requester_id": booking.requester_id,
        "requester": {
            "id": booking.requester.id,
            "full_name": booking.requester.full_name,
            "phone": booking.requester.phone,
        }
        if booking.requester
        else None,
        "pickup_location": booking.pickup_location,
        "pickup_latitude": booking.pickup_latitude,
        "pickup_longitude": booking.pickup_longitude,
        "drop_location": booking.drop_location,
        "drop_latitude": booking.drop_latitude,
        "drop_longitude": booking.drop_longitude,
        "distance_km": booking.distance_km,
        "scheduled_date": booking.scheduled_date.isoformat() if booking.scheduled_date else None,
        "cargo_description": booking.cargo_description,
        "weight_kg": booking.weight_kg,
        "estimated_cost": booking.estimated_cost,
        "status": normalize_transport_status(booking.status),
        "stored_status": booking.status,
        "tracking_note": booking.tracking_note,
        "is_demo": bool(booking.is_demo),
        "created_at": booking.created_at.isoformat() if booking.created_at else None,
        "updated_at": booking.updated_at.isoformat() if booking.updated_at else None,
        "tracking_note_only": True,
        "tracking_disclaimer": (
            "Status history comes from manual provider updates. No live GPS tracking integration is configured."
        ),
    }
    if include_events:
        events = list(booking.events or [])
        if not events:
            # Seed/legacy rows predate the event log. Show their current state
            # honestly instead of inventing intermediate timestamps.
            data["events"] = [
                {
                    "id": None,
                    "status": normalize_transport_status(booking.status),
                    "stored_status": booking.status,
                    "note": booking.tracking_note or "Current status (recorded before status history was enabled).",
                    "actor": "system",
                    "created_at": (booking.updated_at or booking.created_at).isoformat()
                    if (booking.updated_at or booking.created_at)
                    else None,
                }
            ]
        else:
            data["events"] = [serialize_transport_event(event) for event in events]
    return data


def claim_transport_transition(
    db: Session, booking_id: int, from_statuses: Iterable[str], target_status: str, note: str
) -> bool:
    values = {TransportBooking.status: target_status, TransportBooking.updated_at: utcnow()}
    if note:
        values[TransportBooking.tracking_note] = note
    updated = (
        db.query(TransportBooking)
        .filter(
            TransportBooking.id == booking_id,
            TransportBooking.status.in_(list(from_statuses)),
        )
        .update(values, synchronize_session=False)
    )
    return updated == 1


def add_transport_event(
    db: Session, booking_id: int, status: str, note: str = "", actor_id: Optional[int] = None
) -> TransportBookingEvent:
    event = TransportBookingEvent(
        booking_id=booking_id,
        status=status,
        note=(note or "")[:500],
        actor_id=actor_id,
    )
    db.add(event)
    return event
