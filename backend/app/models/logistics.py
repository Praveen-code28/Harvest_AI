"""Storage and transport logistics models."""
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import backref, relationship

from app.db.base import Base, TimestampMixin


class StorageProviderProfile(TimestampMixin, Base):
    """Business profile for a ``storage_provider`` account.

    Provider accounts are Users; this table stores business-specific profile
    details separate from transport providers (which already had a table).
    """

    __tablename__ = "storage_provider_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    company_name = Column(String(200), nullable=False)
    contact_person = Column(String(160), default="")
    contact_phone = Column(String(20), default="")
    address = Column(String(300), default="")
    district = Column(String(80), default="", index=True)
    state = Column(String(80), default="", index=True)
    service_areas = Column(JSON, default=list)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    is_demo = Column(Boolean, default=False)

    user = relationship("User", backref=backref("storage_provider_profile", uselist=False))


class StorageFacility(TimestampMixin, Base):
    __tablename__ = "storage_facilities"

    id = Column(Integer, primary_key=True)
    provider_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    facility_type = Column(String(50), default="cold", index=True)  # cold|dry|controlled_atmosphere
    address = Column(String(300), default="")
    district = Column(String(80), default="", index=True)
    state = Column(String(80), default="", index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    total_capacity_tonnes = Column(Float, default=0, nullable=False)
    available_capacity_tonnes = Column(Float, default=0, nullable=False)
    price_per_tonne_month = Column(Float, default=0, nullable=False)
    suitable_crops = Column(JSON, default=list)
    temperature_range = Column(String(50), default="")
    humidity_range = Column(String(50), default="")
    contact_phone = Column(String(20), default="")
    is_active = Column(Boolean, default=True, index=True)
    is_verified = Column(Boolean, default=False)
    is_demo = Column(Boolean, default=False)

    provider = relationship("User")
    bookings = relationship("StorageBooking", back_populates="facility", cascade="all, delete-orphan")
    inventory = relationship("StorageInventory", back_populates="facility", cascade="all, delete-orphan")


class StorageInventory(TimestampMixin, Base):
    __tablename__ = "storage_inventory"

    id = Column(Integer, primary_key=True)
    facility_id = Column(
        Integer, ForeignKey("storage_facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_id = Column(Integer, ForeignKey("crops.id"), nullable=False, index=True)
    farmer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    quantity_tonnes = Column(Float, nullable=False)
    stored_from = Column(Date, nullable=True)
    stored_until = Column(Date, nullable=True)
    condition = Column(String(60), default="good")

    facility = relationship("StorageFacility", back_populates="inventory")
    crop = relationship("Crop")
    farmer = relationship("User")


class StorageBooking(TimestampMixin, Base):
    __tablename__ = "storage_bookings"

    id = Column(Integer, primary_key=True)
    facility_id = Column(Integer, ForeignKey("storage_facilities.id"), nullable=False, index=True)
    farmer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    crop_id = Column(Integer, ForeignKey("crops.id"), nullable=False, index=True)
    quantity_tonnes = Column(Float, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    total_cost = Column(Float, default=0, nullable=False)
    status = Column(String(30), default="pending", index=True)
    notes = Column(Text, default="")
    is_demo = Column(Boolean, default=False)

    facility = relationship("StorageFacility", back_populates="bookings")
    farmer = relationship("User")
    crop = relationship("Crop")


class TransportProvider(TimestampMixin, Base):
    __tablename__ = "transport_providers"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    company_name = Column(String(200), nullable=False)
    service_areas = Column(JSON, default=list)
    base_rate_per_km = Column(Float, default=18.0)
    min_charge = Column(Float, default=500.0)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    is_demo = Column(Boolean, default=False)

    user = relationship("User")
    vehicles = relationship("Vehicle", back_populates="provider", cascade="all, delete-orphan")
    bookings = relationship("TransportBooking", back_populates="provider")


class Vehicle(TimestampMixin, Base):
    __tablename__ = "vehicles"

    id = Column(Integer, primary_key=True)
    provider_id = Column(
        Integer, ForeignKey("transport_providers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    registration_number = Column(String(40), nullable=False)
    vehicle_type = Column(String(50), default="truck")
    capacity_kg = Column(Float, default=1000, nullable=False)
    refrigerated = Column(Boolean, default=False)
    is_available = Column(Boolean, default=True, index=True)
    driver_name = Column(String(120), default="")
    driver_phone = Column(String(20), default="")
    supported_produce_types = Column(JSON, default=list)

    provider = relationship("TransportProvider", back_populates="vehicles")
    bookings = relationship("TransportBooking", back_populates="vehicle")


class TransportBooking(TimestampMixin, Base):
    __tablename__ = "transport_bookings"

    id = Column(Integer, primary_key=True)
    provider_id = Column(Integer, ForeignKey("transport_providers.id"), nullable=False, index=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True, index=True)
    requester_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    pickup_location = Column(String(300), nullable=False)
    pickup_latitude = Column(Float, nullable=True)
    pickup_longitude = Column(Float, nullable=True)
    drop_location = Column(String(300), nullable=False)
    drop_latitude = Column(Float, nullable=True)
    drop_longitude = Column(Float, nullable=True)
    distance_km = Column(Float, default=0)
    scheduled_date = Column(Date, nullable=True)
    cargo_description = Column(String(300), default="")
    weight_kg = Column(Float, default=0)
    estimated_cost = Column(Float, default=0)
    status = Column(String(30), default="requested", index=True)
    tracking_note = Column(String(300), default="")
    is_demo = Column(Boolean, default=False)

    provider = relationship("TransportProvider", back_populates="bookings")
    vehicle = relationship("Vehicle", back_populates="bookings")
    order = relationship("Order", back_populates="transport_bookings")
    requester = relationship("User")
    events = relationship(
        "TransportBookingEvent",
        back_populates="booking",
        cascade="all, delete-orphan",
        order_by="TransportBookingEvent.id",
    )


class TransportBookingEvent(TimestampMixin, Base):
    """Append-only delivery status history for a transport booking.

    These are manual status updates recorded by the provider/admin. They are
    not GPS pings and no live tracking integration is claimed.
    """

    __tablename__ = "transport_booking_events"

    id = Column(Integer, primary_key=True)
    booking_id = Column(
        Integer, ForeignKey("transport_bookings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status = Column(String(30), nullable=False)
    note = Column(String(500), default="")
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    booking = relationship("TransportBooking", back_populates="events")
    actor = relationship("User")
