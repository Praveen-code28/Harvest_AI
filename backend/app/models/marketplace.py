"""Marketplace: listings, purchase requests, orders, payments, reviews, disputes."""
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.db.base import Base, TimestampMixin


class ProduceListing(TimestampMixin, Base):
    __tablename__ = "produce_listings"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    crop_id = Column(Integer, ForeignKey("crops.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, default="")
    quantity_available = Column(Float, nullable=False)
    quantity_reserved = Column(Float, default=0, nullable=False)
    unit = Column(String(20), default="kg", nullable=False)
    quality_grade = Column(String(10), default="A", nullable=False)
    harvest_date = Column(Date, nullable=True)
    expected_price = Column(Float, nullable=False)  # per unit
    min_order_quantity = Column(Float, default=1, nullable=False)
    village = Column(String(120), default="")
    district = Column(String(80), default="", index=True)
    state = Column(String(80), default="", index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    is_organic = Column(String(10), default="no")
    availability_status = Column(String(30), default="available", index=True)
    is_surplus = Column(Boolean, default=False, index=True)
    primary_image_url = Column(String(500), default="")
    views_count = Column(Integer, default=0)
    is_demo = Column(Boolean, default=False, index=True)

    farmer = relationship("User", backref="listings")
    crop = relationship("Crop", back_populates="listings", lazy="joined")
    images = relationship("ProductImage", back_populates="listing", cascade="all, delete-orphan")
    purchase_requests = relationship("PurchaseRequest", back_populates="listing")
    order_items = relationship("OrderItem", back_populates="listing")

    @property
    def quantity_remaining(self) -> float:
        return max(0.0, float(self.quantity_available or 0) - float(self.quantity_reserved or 0))


class ProductImage(TimestampMixin, Base):
    __tablename__ = "product_images"

    id = Column(Integer, primary_key=True)
    listing_id = Column(
        Integer, ForeignKey("produce_listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url = Column(String(500), nullable=False)
    alt_text = Column(String(200), default="")
    is_primary = Column(Boolean, default=False)

    listing = relationship("ProduceListing", back_populates="images")


class PurchaseRequest(TimestampMixin, Base):
    __tablename__ = "purchase_requests"

    id = Column(Integer, primary_key=True)
    buyer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    listing_id = Column(Integer, ForeignKey("produce_listings.id"), nullable=False, index=True)
    requested_quantity = Column(Float, nullable=False)
    unit = Column(String(20), default="kg")
    offered_price = Column(Float, nullable=False)
    message = Column(Text, default="")
    needed_by = Column(Date, nullable=True)
    delivery_location = Column(String(300), default="")
    status = Column(String(30), default="pending", nullable=False, index=True)
    response_note = Column(Text, default="")
    is_demo = Column(Boolean, default=False)

    buyer = relationship("User", foreign_keys=[buyer_id])
    farmer = relationship("User", foreign_keys=[farmer_id])
    listing = relationship("ProduceListing", back_populates="purchase_requests")
    order = relationship("Order", back_populates="purchase_request", uselist=False)


class Order(TimestampMixin, Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    order_number = Column(String(40), unique=True, nullable=False, index=True)
    buyer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    farmer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    purchase_request_id = Column(
        Integer, ForeignKey("purchase_requests.id"), nullable=True, unique=True
    )
    status = Column(String(30), default="pending", nullable=False, index=True)
    subtotal = Column(Float, default=0, nullable=False)
    transport_cost = Column(Float, default=0, nullable=False)
    total_amount = Column(Float, default=0, nullable=False)
    currency = Column(String(5), default="INR")
    delivery_address = Column(String(400), default="")
    delivery_latitude = Column(Float, nullable=True)
    delivery_longitude = Column(Float, nullable=True)
    expected_delivery_date = Column(Date, nullable=True)
    notes = Column(Text, default="")
    payment_status = Column(String(30), default="unpaid", index=True)
    cancellation_reason = Column(Text, default="")
    placed_at = Column(DateTime, nullable=True)
    accepted_at = Column(DateTime, nullable=True)
    confirmed_at = Column(DateTime, nullable=True)
    dispatched_at = Column(DateTime, nullable=True)
    delivered_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    cancelled_at = Column(DateTime, nullable=True)
    is_demo = Column(Boolean, default=False)

    buyer = relationship("User", foreign_keys=[buyer_id])
    farmer = relationship("User", foreign_keys=[farmer_id])
    purchase_request = relationship("PurchaseRequest", back_populates="order")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="order", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="order", cascade="all, delete-orphan")
    disputes = relationship("Dispute", back_populates="order", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="order", cascade="all, delete-orphan")
    transport_bookings = relationship("TransportBooking", back_populates="order")


class OrderItem(TimestampMixin, Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    listing_id = Column(Integer, ForeignKey("produce_listings.id"), nullable=False, index=True)
    crop_name = Column(String(120), nullable=False)
    quantity = Column(Float, nullable=False)
    unit = Column(String(20), default="kg")
    unit_price = Column(Float, nullable=False)
    line_total = Column(Float, nullable=False)

    order = relationship("Order", back_populates="items")
    listing = relationship("ProduceListing", back_populates="order_items")


class Payment(TimestampMixin, Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    amount = Column(Float, nullable=False)
    method = Column(String(30), default="mock")  # mock|upi|bank|card
    status = Column(String(30), default="pending", index=True)
    provider_ref = Column(String(120), default="")
    paid_at = Column(DateTime, nullable=True)
    is_mock = Column(Boolean, default=True)

    order = relationship("Order", back_populates="payments")


class Transaction(TimestampMixin, Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    txn_type = Column(String(30), default="sale", index=True)  # sale|payout|refund|fee
    amount = Column(Float, nullable=False)
    status = Column(String(30), default="pending", index=True)
    reference = Column(String(120), default="")
    description = Column(String(300), default="")

    order = relationship("Order", back_populates="transactions")
    user = relationship("User")


class Dispute(TimestampMixin, Base):
    __tablename__ = "disputes"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    raised_by = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    reason = Column(String(200), nullable=False)
    description = Column(Text, default="")
    status = Column(String(30), default="open", index=True)
    resolution = Column(Text, default="")
    resolved_at = Column(DateTime, nullable=True)

    order = relationship("Order", back_populates="disputes")
    user = relationship("User")


class Review(TimestampMixin, Base):
    __tablename__ = "reviews"
    __table_args__ = (UniqueConstraint("order_id", "reviewer_id", name="uq_review_per_order"),)

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    reviewee_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, default="")

    order = relationship("Order", back_populates="reviews")
    reviewer = relationship("User", foreign_keys=[reviewer_id])
    reviewee = relationship("User", foreign_keys=[reviewee_id])
