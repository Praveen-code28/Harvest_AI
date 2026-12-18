"""Price intelligence, forecasts, recommendations and surplus alerts."""
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base, TimestampMixin


class PriceRecord(TimestampMixin, Base):
    __tablename__ = "price_records"

    id = Column(Integer, primary_key=True)
    crop_id = Column(Integer, ForeignKey("crops.id"), nullable=False, index=True)
    market_name = Column(String(120), nullable=False, index=True)
    state = Column(String(80), default="", index=True)
    district = Column(String(80), default="", index=True)
    price_date = Column(Date, nullable=False, index=True)
    min_price = Column(Float, nullable=False)
    max_price = Column(Float, nullable=False)
    modal_price = Column(Float, nullable=False)
    unit = Column(String(20), default="kg")
    arrivals_tonnes = Column(Float, default=0)
    source = Column(String(80), default="synthetic_demo", index=True)
    data_kind = Column(String(20), default="historical", index=True)
    is_demo = Column(Boolean, default=True)

    crop = relationship("Crop", back_populates="price_records")


class ForecastResult(TimestampMixin, Base):
    __tablename__ = "forecast_results"

    id = Column(Integer, primary_key=True)
    crop_id = Column(Integer, ForeignKey("crops.id"), nullable=False, index=True)
    market_name = Column(String(120), default="", index=True)
    forecast_type = Column(String(30), default="price", index=True)  # price|demand
    horizon_days = Column(Integer, default=14)
    model_name = Column(String(80), default="ridge_seasonal")
    metrics = Column(JSON, default=dict)
    points = Column(JSON, default=list)
    summary = Column(Text, default="")
    confidence_note = Column(Text, default="")
    source_note = Column(String(300), default="")
    data_source = Column(String(80), default="synthetic_demo")
    generated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    is_demo = Column(Boolean, default=True)

    crop = relationship("Crop")


class BuyerRecommendation(TimestampMixin, Base):
    __tablename__ = "buyer_recommendations"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    listing_id = Column(Integer, ForeignKey("produce_listings.id"), nullable=False, index=True)
    buyer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    score = Column(Float, nullable=False)
    rank = Column(Integer, nullable=False)
    reasons = Column(JSON, default=list)
    factors = Column(JSON, default=dict)
    status = Column(String(30), default="suggested")
    generated_at = Column(DateTime, nullable=True)

    listing = relationship("ProduceListing")
    buyer = relationship("User", foreign_keys=[buyer_id])
    farmer = relationship("User", foreign_keys=[farmer_id])


class SurplusAlert(TimestampMixin, Base):
    __tablename__ = "surplus_alerts"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    listing_id = Column(Integer, ForeignKey("produce_listings.id"), nullable=True, index=True)
    crop_id = Column(Integer, ForeignKey("crops.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    quantity = Column(Float, nullable=False)
    unit = Column(String(20), default="kg")
    original_price = Column(Float, nullable=False)
    discounted_price = Column(Float, nullable=False)
    urgency_date = Column(Date, nullable=False, index=True)
    pickup_location = Column(String(300), default="")
    district = Column(String(80), default="", index=True)
    state = Column(String(80), default="", index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    condition_note = Column(Text, default="")
    status = Column(String(30), default="active", index=True)
    notified_count = Column(Integer, default=0)
    is_demo = Column(Boolean, default=False)

    farmer = relationship("User")
    crop = relationship("Crop", lazy="joined")
    listing = relationship("ProduceListing")

    @property
    def urgency_score(self) -> float:
        from datetime import date

        days = (self.urgency_date - date.today()).days
        if days <= 0:
            return 100.0
        if days >= 14:
            return max(0.0, 40.0 - days)
        return round(100.0 - (days / 14.0) * 60.0, 1)
