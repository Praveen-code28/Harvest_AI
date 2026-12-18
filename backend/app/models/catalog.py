"""Crop catalogue models."""
from sqlalchemy import Boolean, Column, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship

from app.db.base import Base, TimestampMixin


class CropCategory(TimestampMixin, Base):
    __tablename__ = "crop_categories"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    slug = Column(String(100), unique=True, nullable=False, index=True)
    description = Column(String(300), default="")
    icon = Column(String(60), default="sprout")

    crops = relationship("Crop", back_populates="category")


class Crop(TimestampMixin, Base):
    __tablename__ = "crops"

    id = Column(Integer, primary_key=True)
    name = Column(String(120), unique=True, nullable=False, index=True)
    local_names = Column(JSON, default=dict)  # {"ta": "...", "hi": "..."}
    category_id = Column(Integer, ForeignKey("crop_categories.id"), nullable=False, index=True)
    unit = Column(String(20), default="kg", nullable=False)
    is_perishable = Column(Boolean, default=True)
    shelf_life_days = Column(Integer, default=7)
    default_storage_type = Column(String(40), default="cold")
    description = Column(Text, default="")

    category = relationship("CropCategory", back_populates="crops", lazy="joined")
    listings = relationship("ProduceListing", back_populates="crop")
    price_records = relationship("PriceRecord", back_populates="crop")
