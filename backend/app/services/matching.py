"""Explainable, deterministic buyer-matching engine.

Every recommendation is built from database facts (buyer requirements, past
orders, geography, verification). It never uses an LLM to invent rankings.

Pipeline
--------
1. ``eligibility_reason`` checks hard constraints for each buyer:
   - active buyer-role account
   - crop is listed in the buyer's recorded preferences (or was bought before)
   - buyer's monthly purchase volume can cover the lot's minimum order
   Ineligible buyers are excluded and reported separately instead of receiving
   a misleadingly low score.
2. ``score_buyer`` scores each eligible buyer on a fixed 100-point scale:

   ==============  ======  ====================================================
   factor          weight  meaning
   ==============  ======  ====================================================
   crop_match      20      recorded crop preference match / prior purchases
   quantity_fit    15      monthly purchase capacity vs. remaining lot quantity
   proximity       15      haversine distance (or district/state fallback)
   price_fit       15      asking price vs. buyer's recorded price ceiling
   quality_fit     10      listing grade vs. buyer's observed grade history
   delivery_fit    5       pickup/delivery preference feasibility
   urgency_fit     10      buyer's completion track record and speed
   buyer_trust     10      verification, GST, business identity, ratings
   ==============  ======  ====================================================

   Each factor is normalised to ``0..weight`` and the total is the sum of the
   factor scores (so the maximum total is 100). Missing data is scored
   neutrally and always explained in ``reasons``.
3. ``rank_buyers`` sorts by score (desc), distance (asc), buyer id (asc) for a
   deterministic tie-break and optionally persists recommendations.

Scale rationale: 100 points is easy to read in the UI; the weights sum to 100
so a score reads directly as a percentage of the maximum fit.
"""
from __future__ import annotations

from statistics import mean
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.geo import haversine_km
from app.core.roles import BUYER_ROLES
from app.core.services import utcnow
from app.models import (
    BuyerProfile,
    BuyerRecommendation,
    Order,
    OrderItem,
    ProduceListing,
    PurchaseRequest,
    Review,
    SurplusAlert,
    User,
)

WEIGHTS = {
    "crop_match": 20,
    "quantity_fit": 15,
    "proximity": 15,
    "price_fit": 15,
    "quality_fit": 10,
    "delivery_fit": 5,
    "urgency_fit": 10,
    "buyer_trust": 10,
}
TOTAL_WEIGHT = sum(WEIGHTS.values())
assert TOTAL_WEIGHT == 100

GRADE_VALUES = {"A": 3, "B": 2, "C": 1}
GRADE_LETTERS = {3: "A", 2: "B", 1: "C"}


def _split_prefs(value: Optional[str]) -> list[str]:
    if not value:
        return []
    return [p.strip().lower() for p in value.replace(";", ",").split(",") if p.strip()]


def _crop_aliases(listing: ProduceListing) -> set[str]:
    crop = listing.crop
    if not crop:
        return set()
    aliases = {crop.name.lower()}
    for v in (crop.local_names or {}).values():
        if v:
            aliases.add(str(v).lower())
    return aliases


def _prior_crop_orders(db: Session, buyer_id: int, crop_name: str) -> int:
    return (
        db.query(func.count(Order.id))
        .filter(Order.buyer_id == buyer_id, Order.status == "completed")
        .join(Order.items)
        .filter_by(crop_name=crop_name)
        .scalar()
        or 0
    )


def _order_stats(db: Session, buyer_id: int) -> dict:
    orders = db.query(Order).filter(Order.buyer_id == buyer_id).all()
    total = len(orders)
    completed = [o for o in orders if o.status == "completed"]
    cancelled = [o for o in orders if o.status == "cancelled"]
    durations = []
    for o in completed:
        if o.placed_at and o.completed_at:
            durations.append(max(0.0, (o.completed_at - o.placed_at).total_seconds() / 86400.0))
    return {
        "total": total,
        "completed": len(completed),
        "cancelled": len(cancelled),
        "avg_days": mean(durations) if durations else None,
    }


def eligibility_reason(db: Session, listing: ProduceListing, bp: BuyerProfile, buyer: User) -> Optional[str]:
    """Return a human-readable reason when the buyer is hard-incompatible, else None."""
    buyer_roles = {r.value for r in BUYER_ROLES}
    if not buyer.is_active or buyer.role_name not in buyer_roles:
        return "Account is not an active buyer."

    crop_name = listing.crop.name if listing.crop else ""
    prefs = _split_prefs(bp.preferred_crops)
    if prefs and not (_crop_aliases(listing) & set(prefs)):
        if _prior_crop_orders(db, buyer.id, crop_name) == 0:
            return (
                f"Buyer's recorded crops ({bp.preferred_crops}) do not include {crop_name} "
                "and there is no completed purchase history for it."
            )

    monthly = float(bp.monthly_volume_kg or 0)
    min_qty = float(listing.min_order_quantity or 0)
    if monthly > 0 and min_qty > 0 and monthly < min_qty:
        return (
            f"Monthly purchase volume ({monthly:g} kg) is below this lot's minimum order "
            f"({min_qty:g} {listing.unit})."
        )
    return None


def _is_time_critical(db: Session, listing: ProduceListing) -> bool:
    if listing.is_surplus:
        return True
    return (
        db.query(SurplusAlert.id)
        .filter(SurplusAlert.listing_id == listing.id, SurplusAlert.status == "active")
        .first()
        is not None
    )


def score_buyer(db: Session, listing: ProduceListing, bp: BuyerProfile, buyer: User) -> dict:
    reasons: list[str] = []
    factors: dict[str, float] = {}
    crop_name = listing.crop.name if listing.crop else "produce"
    grade = (listing.quality_grade or "A").upper()

    # 1. Crop match (20)
    prefs = _split_prefs(bp.preferred_crops)
    aliases = _crop_aliases(listing)
    if prefs and (aliases & set(prefs)):
        factors["crop_match"] = 20.0
        reasons.append(f"Buys {crop_name}: it is listed in the buyer's recorded crop preferences.")
    elif not prefs:
        factors["crop_match"] = 12.0
        reasons.append("No crop preference recorded; treated as open to this crop (assumption).")
    else:
        prior = _prior_crop_orders(db, buyer.id, crop_name)
        factors["crop_match"] = 16.0
        reasons.append(
            f"{crop_name} is not in recorded preferences, but the buyer previously completed {prior} order(s) for it."
        )

    # 2. Quantity fit (15)
    qty = float(listing.quantity_remaining)
    monthly = float(bp.monthly_volume_kg or 0)
    if monthly <= 0:
        factors["quantity_fit"] = 7.5
        reasons.append("Monthly purchase volume not recorded; quantity fit is uncertain (neutral score).")
    elif monthly >= qty:
        factors["quantity_fit"] = 15.0
        reasons.append(f"Monthly capacity {monthly:g} kg covers the {qty:g} {listing.unit} available.")
    else:
        ratio = monthly / qty if qty else 0.0
        factors["quantity_fit"] = round(15.0 * max(0.2, ratio), 1)
        reasons.append(f"Monthly capacity {monthly:g} kg covers about {ratio * 100:.0f}% of this lot.")

    # 3. Proximity (15)
    dist = haversine_km(listing.latitude, listing.longitude, bp.latitude, bp.longitude)
    if dist is not None:
        if dist <= 25:
            prox = 15.0
        elif dist <= 100:
            prox = 12.0
        elif dist <= 300:
            prox = 8.25
        elif dist <= 600:
            prox = 4.5
        else:
            prox = 1.5
        reasons.append(f"About {dist:.0f} km from the farm pickup point.")
    else:
        bp_district = (bp.district or "").strip().lower()
        bp_state = (bp.state or "").strip().lower()
        if bp_district and bp_district == (listing.district or "").strip().lower():
            prox = 11.25
            reasons.append(f"Same district ({listing.district}); distance not computed because coordinates are missing.")
        elif bp_state and bp_state == (listing.state or "").strip().lower():
            prox = 6.75
            reasons.append(f"Same state ({listing.state}); distance not computed because coordinates are missing.")
        else:
            prox = 2.25
            reasons.append("Location details are incomplete; proximity cannot be measured precisely.")
    factors["proximity"] = round(prox, 1)

    # 4. Price fit (15)
    max_price = bp.max_price_per_kg
    if not max_price:
        factors["price_fit"] = 7.5
        reasons.append("No maximum price recorded for this buyer; price fit is uncertain (neutral score).")
    elif listing.expected_price <= max_price:
        factors["price_fit"] = 15.0
        reasons.append(f"Asking ₹{listing.expected_price:g}/{listing.unit} is within the buyer's ceiling of ₹{max_price:g}.")
    else:
        excess = (listing.expected_price - max_price) / max_price
        factors["price_fit"] = round(max(0.0, 15.0 * (1 - excess * 1.5)), 1)
        reasons.append(
            f"Asking ₹{listing.expected_price:g} exceeds the buyer's ceiling of ₹{max_price:g} by {excess * 100:.0f}%."
        )

    # 5. Quality fit (10)
    grade_value = GRADE_VALUES.get(grade, 3)
    grade_rows = (
        db.query(ProduceListing.quality_grade)
        .join(OrderItem, OrderItem.listing_id == ProduceListing.id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.buyer_id == buyer.id, Order.status.in_(["delivered", "completed"]))
        .all()
    )
    observed = [GRADE_VALUES.get((row[0] or "A").upper()) for row in grade_rows]
    observed = [v for v in observed if v is not None]
    if observed:
        avg_grade = mean(observed)
        gap = abs(grade_value - avg_grade)
        q_score = 10.0 if gap <= 0.5 else (6.0 if gap <= 1.0 else 2.0)
        factors["quality_fit"] = q_score
        avg_letter = GRADE_LETTERS.get(round(avg_grade), "A")
        reasons.append(f"Past purchases averaged grade {avg_letter}; this lot is grade {grade}.")
    else:
        factors["quality_fit"] = {"A": 8.0, "B": 6.0, "C": 4.0}.get(grade, 6.0)
        reasons.append(f"No purchase-grade history; listing grade {grade} scored on the standard A>B>C preference (assumption).")

    # 6. Delivery fit (5)
    pref = (bp.delivery_preference or "pickup").lower()
    if "pickup" in pref:
        delivery = 4.0
        reasons.append("Buyer prefers pickup, matching farm-gate handover.")
    elif "deliver" in pref:
        near = dist is not None and dist <= 150
        delivery = 3.0 if near else 1.5
        reasons.append(
            "Buyer prefers delivery; "
            + ("the farm is within 150 km." if near else "distance makes delivery feasibility weaker or unknown.")
        )
    else:
        delivery = 3.0
        reasons.append("Delivery preference not recorded; treated neutrally.")
    factors["delivery_fit"] = round(delivery, 1)

    # 7. Urgency and buyer readiness (10)
    stats = _order_stats(db, buyer.id)
    if stats["total"] == 0:
        urgency_score = 5.0
        reasons.append("No order history on the platform yet; buyer readiness is unverified (neutral score).")
    else:
        completion_rate = stats["completed"] / stats["total"]
        cancel_rate = stats["cancelled"] / stats["total"]
        track = completion_rate * (1 - cancel_rate)
        if stats["avg_days"] is None:
            speed = 0.5
        elif stats["avg_days"] <= 3:
            speed = 1.0
        elif stats["avg_days"] <= 7:
            speed = 0.8
        elif stats["avg_days"] <= 14:
            speed = 0.5
        else:
            speed = 0.25
        urgency_score = round(10.0 * (0.6 * track + 0.4 * speed), 1)
        reasons.append(
            f"Order track record: {stats['completed']} completed of {stats['total']} placed "
            f"({completion_rate * 100:.0f}% completion)."
        )
        if stats["avg_days"] is not None:
            reasons.append(f"Average time from order placement to completion: {stats['avg_days']:.1f} days.")
    if _is_time_critical(db, listing):
        reasons.append("This lot is flagged time-critical (surplus/at-risk); a responsive buyer matters more.")
    factors["urgency_fit"] = round(urgency_score, 1)

    # 8. Buyer trust (10)
    trust = 0.0
    if buyer.is_verified:
        trust += 4.0
        reasons.append("Buyer account is verified.")
    if bp.gst_number:
        trust += 2.0
        reasons.append("GST registration on file.")
    if bp.business_name:
        trust += 2.0
    rating_avg = db.query(func.avg(Review.rating)).filter(Review.reviewee_id == buyer.id).scalar()
    if rating_avg:
        trust += min(2.0, float(rating_avg) / 5 * 2)
        reasons.append(f"Average counterparty rating {float(rating_avg):.1f}/5.")
    elif bp.business_name:
        trust += 1.0
    factors["buyer_trust"] = round(min(trust, 10.0), 1)

    total = sum(factors.values())
    score = round(min(100.0, total / TOTAL_WEIGHT * 100.0), 1)
    return {
        "buyer_id": buyer.id,
        "business_name": bp.business_name or buyer.full_name,
        "contact_name": buyer.full_name,
        "buyer_type": bp.buyer_type,
        "city": bp.city,
        "district": bp.district,
        "state": bp.state,
        "is_verified": buyer.is_verified,
        "score": score,
        "distance_km": round(dist, 1) if dist is not None else None,
        "factors": factors,
        "reasons": reasons,
    }


def rank_buyers(
    db: Session,
    listing: ProduceListing,
    limit: int = 10,
    persist: bool = False,
    min_score: float = 0.0,
) -> dict:
    rows = (
        db.query(BuyerProfile, User)
        .join(User, BuyerProfile.user_id == User.id)
        .filter(User.is_active.is_(True))
        .all()
    )
    role_names = {r.value for r in BUYER_ROLES}
    candidates = []
    excluded: list[dict] = []
    considered = 0
    for bp, buyer in rows:
        if buyer.role_name not in role_names:
            continue
        considered += 1
        reason = eligibility_reason(db, listing, bp, buyer)
        if reason:
            excluded.append(
                {
                    "buyer_id": buyer.id,
                    "business_name": bp.business_name or buyer.full_name,
                    "reason": reason,
                }
            )
            continue
        result = score_buyer(db, listing, bp, buyer)
        if result["score"] >= min_score:
            candidates.append(result)

    candidates.sort(
        key=lambda c: (
            -c["score"],
            c["distance_km"] if c["distance_km"] is not None else 1e9,
            c["buyer_id"],
        )
    )
    ranked = candidates[:limit]
    for i, c in enumerate(ranked, start=1):
        c["rank"] = i

    if persist:
        now = utcnow()
        db.query(BuyerRecommendation).filter(
            BuyerRecommendation.listing_id == listing.id
        ).delete(synchronize_session=False)
        for c in ranked:
            db.add(
                BuyerRecommendation(
                    farmer_id=listing.farmer_id,
                    listing_id=listing.id,
                    buyer_id=c["buyer_id"],
                    score=c["score"],
                    rank=c["rank"],
                    reasons=c["reasons"],
                    factors={"weights": WEIGHTS, **c["factors"]},
                    status="suggested",
                    generated_at=now,
                )
            )
        db.commit()

    return {
        "listing_id": listing.id,
        "crop": listing.crop.name if listing.crop else "",
        "quantity_available": listing.quantity_remaining,
        "unit": listing.unit,
        "weights": WEIGHTS,
        "scale": "Each factor is scored 0..weight; total score is the sum of factor scores out of 100.",
        "method": "Transparent weighted scoring over stored buyer requirements, geography, trust, grade history and order track record. Incompatible buyers are excluded before scoring.",
        "candidates_considered": considered,
        "eligible_count": len(candidates),
        "ineligible_count": len(excluded),
        "excluded": excluded,
        "recommendations": ranked,
        "generated_at": utcnow().isoformat(),
    }
