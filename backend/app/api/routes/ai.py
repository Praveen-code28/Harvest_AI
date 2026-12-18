"""AI intelligence: price data, forecasts, recommendations, matching and assistant."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_optional_user, require_roles
from app.core.services import audit, get_or_404
from app.db.session import get_db
from app.models import (
    BuyerRecommendation,
    Crop,
    ForecastResult,
    PriceRecord,
    ProduceListing,
    User,
)
from app.schemas import AssistantRequest
from app.services import assistant as assistant_service
from app.services import price_ml
from app.services.matching import rank_buyers

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/markets")
def markets(db: Session = Depends(get_db)):
    return price_ml.market_list(db)


@router.get("/price-sources")
def price_sources(db: Session = Depends(get_db)):
    rows = (
        db.query(PriceRecord.source, PriceRecord.data_kind, func.count(PriceRecord.id), func.min(PriceRecord.price_date), func.max(PriceRecord.price_date))
        .group_by(PriceRecord.source, PriceRecord.data_kind)
        .all()
    )
    return {
        "sources": [
            {
                "source": r[0],
                "data_kind": r[1],
                "records": r[2],
                "from_date": r[3].isoformat() if r[3] else None,
                "to_date": r[4].isoformat() if r[4] else None,
                "is_demo": r[0] == "synthetic_demo",
            }
            for r in rows
        ],
        "notice": "Seeded records are synthetic historical demonstration data. No live Agmarknet/eNAM ingestion is implemented in this MVP. Predictions are statistical estimates, not guaranteed prices.",
    }


@router.get("/price-history")
def price_history(
    crop_id: int,
    market: str = "",
    days: int = Query(default=365, ge=7, le=1825),
    db: Session = Depends(get_db),
):
    crop = get_or_404(db, Crop, crop_id, "Crop")
    data = price_ml.price_history(db, crop_id, market, days)
    return {"crop_id": crop.id, "crop": crop.name, "unit": crop.unit, "market": market or "all", **data}


@router.get("/price-forecast")
def price_forecast(
    crop_id: int,
    market: str = "",
    horizon_days: int = Query(default=14, ge=1, le=90),
    persist: bool = False,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    result = price_ml.price_forecast(
        db, crop_id, market, horizon_days, persist=persist, user_id=user.id if user else None
    )
    if persist and user and result.get("available"):
        audit(db, user, "price_forecast_generated", "crop", crop_id, result.get("model", ""))
        db.commit()
    return result


@router.get("/price-comparison")
def price_comparison(
    crop_id: int,
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    return price_ml.price_comparison(db, crop_id, days)


@router.get("/demand-forecast")
def demand_forecast(
    crop_id: int,
    market: str = "",
    horizon_days: int = Query(default=30, ge=7, le=90),
    persist: bool = False,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    result = price_ml.demand_forecast(
        db, crop_id, market, horizon_days, persist=persist, user_id=user.id if user else None
    )
    if persist and user and result.get("available"):
        audit(db, user, "demand_forecast_generated", "crop", crop_id, result.get("model", ""))
        db.commit()
    return result


@router.get("/selling-recommendations")
def selling_recommendations(
    crop_id: int,
    quantity: float = Query(default=0, ge=0),
    district: str = "",
    db: Session = Depends(get_db),
):
    return price_ml.selling_recommendation(db, crop_id, quantity, district)


@router.get("/buyer-matches")
def buyer_matches(
    listing_id: int,
    persist: bool = False,
    limit: int = Query(default=10, ge=1, le=25),
    user: User = Depends(require_roles("farmer", "fpo_admin", "admin")),
    db: Session = Depends(get_db),
):
    listing = get_or_404(db, ProduceListing, listing_id, "Listing")
    if user.role_name != "admin" and listing.farmer_id != user.id:
        raise HTTPException(status_code=403, detail="Only the listing owner can view buyer matches")
    result = rank_buyers(db, listing, limit=limit, persist=persist)
    if persist:
        audit(db, user, "buyer_matches_generated", "listing", listing.id, f"{len(result['recommendations'])} matches")
        db.commit()
    return result


@router.get("/buyer-recommendations")
def stored_recommendations(
    user: User = Depends(require_roles("farmer", "fpo_admin", "admin")),
    db: Session = Depends(get_db),
):
    latest = (
        db.query(BuyerRecommendation.listing_id, func.max(BuyerRecommendation.generated_at).label("ts"))
        .filter(BuyerRecommendation.farmer_id == user.id)
        .group_by(BuyerRecommendation.listing_id)
        .subquery()
    )
    rows = (
        db.query(BuyerRecommendation)
        .join(latest, (BuyerRecommendation.listing_id == latest.c.listing_id) & (BuyerRecommendation.generated_at == latest.c.ts))
        .filter(BuyerRecommendation.farmer_id == user.id)
        .order_by(BuyerRecommendation.rank.asc())
        .all()
    )
    grouped: dict[int, dict] = {}
    for r in rows:
        g = grouped.setdefault(
            r.listing_id,
            {
                "listing_id": r.listing_id,
                "listing_title": r.listing.title if r.listing else "",
                "crop": r.listing.crop.name if r.listing and r.listing.crop else "",
                "generated_at": r.generated_at.isoformat() if r.generated_at else None,
                "recommendations": [],
            },
        )
        g["recommendations"].append(
            {
                "buyer_id": r.buyer_id,
                "business_name": r.buyer.buyer_profile.business_name if r.buyer and r.buyer.buyer_profile else (r.buyer.full_name if r.buyer else ""),
                "city": r.buyer.buyer_profile.city if r.buyer and r.buyer.buyer_profile else "",
                "score": r.score,
                "rank": r.rank,
                "factors": r.factors,
                "reasons": r.reasons,
            }
        )
    return {"listings": list(grouped.values()), "total_listings": len(grouped)}


@router.get("/forecast-history")
def forecast_history(
    crop_id: Optional[int] = None,
    forecast_type: Optional[str] = None,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(ForecastResult)
    if crop_id:
        q = q.filter(ForecastResult.crop_id == crop_id)
    if forecast_type:
        q = q.filter(ForecastResult.forecast_type == forecast_type)
    rows = q.order_by(ForecastResult.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "crop_id": r.crop_id,
            "crop": r.crop.name if r.crop else "",
            "market": r.market_name,
            "forecast_type": r.forecast_type,
            "horizon_days": r.horizon_days,
            "model": r.model_name,
            "metrics": r.metrics,
            "summary": r.summary,
            "data_source": r.data_source,
            "generated_at": r.created_at.isoformat() if r.created_at else None,
            "is_demo": r.is_demo,
        }
        for r in rows
    ]


@router.post("/assistant")
def assistant(
    payload: AssistantRequest,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    return assistant_service.assistant_reply(db, payload.message, payload.language, user)
