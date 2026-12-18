"""Authentication and registration endpoints."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import client_ip, get_current_user
from app.core.roles import ROLE_LABELS, RoleName, as_values
from app.core.security import (
    create_access_token,
    hash_password,
    hash_reset_token,
    new_reset_token,
    verify_password,
)
from app.core.services import audit, notify, serialize_user
from app.db.base import utcnow
from app.db.session import get_db
from app.models import (
    BuyerProfile,
    FarmerProfile,
    Organization,
    PasswordResetToken,
    Role,
    StorageProviderProfile,
    TransportProvider,
    User,
)
from app.schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserUpdateRequest,
    VerificationRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])

SELF_REGISTER_ROLES = {
    "farmer", "buyer", "wholesaler", "retailer", "processor",
    "fpo_admin", "storage_provider", "transport_provider",
}


def _token_response(user: User) -> dict:
    token = create_access_token(user.id, user.role_name)
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(user)}


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    role_name = payload.role.strip().lower()
    if role_name not in SELF_REGISTER_ROLES:
        raise HTTPException(status_code=400, detail="This role cannot be self-registered")
    if db.query(User).filter(User.email == payload.email.strip().lower()).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    role = db.query(Role).filter(Role.name == role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail="Invalid role")

    user = User(
        email=payload.email.strip().lower(),
        phone=payload.phone.strip(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
        is_verified=False,
        preferred_language=payload.preferred_language,
    )
    db.add(user)
    db.flush()

    if role_name in {RoleName.FARMER.value, RoleName.FPO_ADMIN.value}:
        fp_in = payload.farmer_profile
        org = None
        if payload.organization and role_name == RoleName.FPO_ADMIN.value:
            org = Organization(
                name=payload.organization.name,
                org_type=payload.organization.org_type,
                registration_number=payload.organization.registration_number,
                state=payload.organization.state,
                district=payload.organization.district,
                contact_email=payload.organization.contact_email or user.email,
                contact_phone=payload.organization.contact_phone or user.phone,
                description=payload.organization.description,
                owner_id=user.id,
            )
            db.add(org)
            db.flush()
        profile = FarmerProfile(
            user_id=user.id,
            farm_name=(fp_in.farm_name if fp_in and fp_in.farm_name else (org.name if org else "")),
            village=fp_in.village if fp_in else "",
            district=(fp_in.district if fp_in else "") or (org.district if org else ""),
            state=(fp_in.state if fp_in else "") or (org.state if org else ""),
            latitude=fp_in.latitude if fp_in else None,
            longitude=fp_in.longitude if fp_in else None,
            land_size_acres=fp_in.land_size_acres if fp_in else None,
            primary_crops=fp_in.primary_crops if fp_in else "",
            farming_type=fp_in.farming_type if fp_in else "conventional",
            bio=fp_in.bio if fp_in else "",
            fpo_id=org.id if org else (fp_in.fpo_id if fp_in else None),
            verification_status="unverified",
        )
        db.add(profile)
    elif role_name in {RoleName.BUYER.value, RoleName.WHOLESALER.value, RoleName.RETAILER.value, RoleName.PROCESSOR.value}:
        bp_in = payload.buyer_profile
        db.add(
            BuyerProfile(
                user_id=user.id,
                business_name=(bp_in.business_name if bp_in and bp_in.business_name else user.full_name),
                buyer_type=bp_in.buyer_type if bp_in else role_name,
                gst_number=bp_in.gst_number if bp_in else "",
                address=bp_in.address if bp_in else "",
                city=bp_in.city if bp_in else "",
                district=bp_in.district if bp_in else "",
                state=bp_in.state if bp_in else "",
                latitude=bp_in.latitude if bp_in else None,
                longitude=bp_in.longitude if bp_in else None,
                preferred_crops=bp_in.preferred_crops if bp_in else "",
                monthly_volume_kg=bp_in.monthly_volume_kg if bp_in else 0,
                max_price_per_kg=bp_in.max_price_per_kg if bp_in else None,
                delivery_preference=bp_in.delivery_preference if bp_in else "pickup",
                organization_id=(payload.organization and None) or None,
            )
        )
    elif role_name == RoleName.STORAGE_PROVIDER.value:
        profile = payload.storage_profile
        db.add(
            StorageProviderProfile(
                user_id=user.id,
                company_name=(profile.company_name if profile else user.full_name),
                contact_person=(profile.contact_person if profile else user.full_name),
                contact_phone=(profile.contact_phone if profile else user.phone),
                address=profile.address if profile else "",
                district=profile.district if profile else "",
                state=profile.state if profile else "",
                service_areas=profile.service_areas if profile else [],
                is_active=True,
                is_verified=False,
            )
        )
    elif role_name == RoleName.TRANSPORT_PROVIDER.value:
        profile = payload.transport_profile
        db.add(
            TransportProvider(
                user_id=user.id,
                company_name=(
                    profile.company_name
                    if profile
                    else (payload.organization.name if payload.organization else user.full_name)
                ),
                service_areas=profile.service_areas if profile else [],
                base_rate_per_km=profile.base_rate_per_km if profile else 18.0,
                min_charge=profile.min_charge if profile else 500.0,
                is_active=True,
                is_verified=False,
            )
        )

    db.commit()
    db.refresh(user)
    audit(db, user, "user_registered", "user", user.id, f"Role: {role_name}", client_ip(request))
    # Notify admins of a new registration requiring verification review.
    admins = [u for u in db.query(User).all() if u.role_name == RoleName.ADMIN.value]
    for admin in admins:
        notify(db, admin.id, "New user registration", f"{user.full_name} registered as {ROLE_LABELS[RoleName(role_name)]}.", "system", "/admin")
    db.commit()
    return _token_response(user)


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account has been deactivated. Contact support.")
    user.last_login_at = utcnow()
    db.commit()
    audit(db, user, "user_login", "user", user.id, "Login successful", client_ip(request))
    db.commit()
    db.refresh(user)
    return _token_response(user)


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return serialize_user(user)


@router.patch("/me")
def update_me(payload: UserUpdateRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        if v is not None:
            setattr(user, k, v.strip() if isinstance(v, str) else v)
    db.commit()
    db.refresh(user)
    audit(db, user, "profile_updated", "user", user.id, ", ".join(data.keys()), client_ip(request))
    db.commit()
    return serialize_user(user)


@router.post("/change-password")
def change_password(payload: ChangePasswordRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    audit(db, user, "password_changed", "user", user.id, "", client_ip(request))
    db.commit()
    return {"message": "Password updated successfully"}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    response = {"message": "If an account exists for that email, password reset instructions have been generated."}
    if user and user.is_active:
        raw, token_hash, expiry = new_reset_token()
        db.add(PasswordResetToken(user_id=user.id, token_hash=token_hash, expires_at=expiry, used=False, created_at=utcnow()))
        db.commit()
        audit(db, user, "password_reset_requested", "user", user.id, "", client_ip(request))
        db.commit()
        # Email delivery is not configured in this environment. In development the
        # token is returned so the reset flow can be completed and tested.
        if settings.DEBUG and not settings.is_production:
            response["dev_reset_token"] = raw
            response["dev_note"] = "Development only: no email provider is configured. In production this token is sent by email."
    return response


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    token_hash = hash_reset_token(payload.token.strip())
    record = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == token_hash).first()
    if not record or record.used or record.expires_at < utcnow():
        raise HTTPException(status_code=400, detail="This reset link is invalid or has expired")
    user = db.get(User, record.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="Account is not available")
    user.password_hash = hash_password(payload.new_password)
    record.used = True
    # Invalidate any other outstanding tokens for this user.
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id, PasswordResetToken.used.is_(False)
    ).update({"used": True})
    db.commit()
    audit(db, user, "password_reset_completed", "user", user.id, "", client_ip(request))
    db.commit()
    return {"message": "Password has been reset. You can now sign in."}


@router.post("/verify-profile")
def verify_profile(payload: VerificationRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role_name in {RoleName.FARMER.value, RoleName.FPO_ADMIN.value}:
        fp = user.farmer_profile
        if fp:
            fp.verification_status = "pending"
            fp.verification_note = payload.note.strip()[:1000]
    elif user.buyer_profile:
        user.buyer_profile.verification_status = "pending"
        user.buyer_profile.verification_note = payload.note.strip()[:1000]
    audit(db, user, "verification_submitted", "user", user.id, f"Note: {payload.note[:200]} | Doc: {payload.document_url[:200]}", client_ip(request))
    admins = [u for u in db.query(User).all() if u.role_name == RoleName.ADMIN.value]
    for admin in admins:
        notify(db, admin.id, "Verification requested", f"{user.full_name} submitted profile verification details.", "system", "/admin")
    db.commit()
    db.refresh(user)
    return {
        "message": "Verification details submitted. An administrator will review your profile.",
        "user": serialize_user(user),
    }


@router.get("/demo-accounts")
def demo_accounts():
    """Demo credentials for the preview environment. Never available in production."""
    if not settings.DEMO_DATA or settings.ENVIRONMENT == "production":
        return {"accounts": [], "note": "Demo accounts are disabled."}
    from app.db.seed import DEMO_PASSWORD

    accounts = []
    for role, email in [
        ("farmer", "farmer1@harvestai.demo"),
        ("fpo_admin", "fpo@harvestai.demo"),
        ("buyer", "wholesaler@harvestai.demo"),
        ("retailer", "retailer@harvestai.demo"),
        ("storage_provider", "storage@harvestai.demo"),
        ("transport_provider", "transport@harvestai.demo"),
        ("admin", "admin@harvestai.demo"),
    ]:
        accounts.append({"role": role, "role_label": ROLE_LABELS[RoleName(role)], "email": email, "password": DEMO_PASSWORD})
    return {"accounts": accounts, "note": "Demo data for evaluation only. Do not use these credentials in production."}
