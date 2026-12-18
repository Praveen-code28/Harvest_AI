"""Notifications, support, audit, settings and password reset tokens."""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.db.base import Base, TimestampMixin


class Notification(TimestampMixin, Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    message = Column(Text, default="")
    notif_type = Column(String(40), default="info", index=True)
    link = Column(String(300), default="")
    is_read = Column(Boolean, default=False, index=True)

    user = relationship("User", back_populates="notifications")


class SupportTicket(TimestampMixin, Base):
    __tablename__ = "support_tickets"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    name = Column(String(160), nullable=False)
    email = Column(String(255), nullable=False)
    subject = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(60), default="general")
    priority = Column(String(20), default="normal")
    status = Column(String(30), default="open", index=True)
    response = Column(Text, default="")

    user = relationship("User")


class AuditLog(TimestampMixin, Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(60), default="", index=True)
    entity_id = Column(String(60), default="")
    detail = Column(Text, default="")
    ip_address = Column(String(60), default="")

    user = relationship("User")


class SystemSetting(TimestampMixin, Base):
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True)
    key = Column(String(80), unique=True, nullable=False, index=True)
    value = Column(Text, default="")
    description = Column(String(300), default="")
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False)
    used = Column(Boolean, default=False)
    created_at = Column(DateTime, nullable=False)

    user = relationship("User")
