"""Price and demand intelligence.

The seeded dataset is synthetic and clearly labelled. No external data
importer (for example an Agmarknet/eNAM CSV loader) is implemented yet; models
and responses carry the data source through to the UI so predictions are never
mistaken for live mandi quotes.
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Crop, ForecastResult, PriceRecord, ProduceListing

MODEL_NAME = "ridge_seasonal_v1"


def _load_frame(db: Session, crop_id: int, market_name: str = "") -> tuple[pd.DataFrame, str]:
    q = db.query(PriceRecord).filter(PriceRecord.crop_id == crop_id)
    if market_name:
        q = q.filter(PriceRecord.market_name == market_name)
    rows = q.order_by(PriceRecord.price_date.asc()).all()
    if not rows:
        return pd.DataFrame(), market_name
    if not market_name:
        # Choose the market with the most observations for a stable model.
        counts: dict[str, int] = {}
        for r in rows:
            counts[r.market_name] = counts.get(r.market_name, 0) + 1
        market_name = max(counts, key=counts.get)
        rows = [r for r in rows if r.market_name == market_name]
    df = pd.DataFrame(
        {
            "date": [r.price_date for r in rows],
            "price": [float(r.modal_price) for r in rows],
            "min_price": [float(r.min_price) for r in rows],
            "max_price": [float(r.max_price) for r in rows],
            "arrivals": [float(r.arrivals_tonnes or 0) for r in rows],
            "source": [r.source for r in rows],
        }
    )
    df["date"] = pd.to_datetime(df["date"])
    df = df.drop_duplicates(subset=["date"]).sort_values("date").reset_index(drop=True)
    return df, market_name


def _features(dates: pd.Series, origin: pd.Timestamp) -> np.ndarray:
    t = (dates - origin).dt.days.to_numpy(dtype=float)
    doy = dates.dt.dayofyear.to_numpy(dtype=float)
    return np.column_stack(
        [
            t,
            np.sin(2 * math.pi * doy / 365.25),
            np.cos(2 * math.pi * doy / 365.25),
            np.sin(4 * math.pi * doy / 365.25),
            np.cos(4 * math.pi * doy / 365.25),
        ]
    )


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(math.sqrt(mean_squared_error(y_true, y_pred)))
    mask = y_true != 0
    mape = float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100) if mask.any() else None
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "mape": round(mape, 2) if mape is not None else None,
        "sample_size": int(len(y_true)),
    }


def _fit_and_evaluate(df: pd.DataFrame):
    origin = df["date"].min()
    X = _features(df["date"], origin)
    y = df["price"].to_numpy(dtype=float)
    test_size = max(3, int(round(len(df) * 0.2))) if len(df) >= 20 else 0
    metrics = {"mae": None, "rmse": None, "mape": None, "sample_size": 0}
    if test_size and len(df) - test_size >= 8:
        X_train, X_test = X[:-test_size], X[-test_size:]
        y_train, y_test = y[:-test_size], y[-test_size:]
        eval_model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        eval_model.fit(X_train, y_train)
        metrics = _metrics(y_test, eval_model.predict(X_test))
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    model.fit(X, y)
    residuals = y - model.predict(X)
    residual_std = float(np.std(residuals)) if len(residuals) > 1 else float(np.std(y))
    return model, origin, residual_std, metrics


def _step_days(df: pd.DataFrame) -> int:
    if len(df) < 3:
        return 7
    diffs = df["date"].diff().dropna().dt.days
    step = int(diffs.median()) if len(diffs) else 7
    return max(1, min(step, 30))


def price_forecast(
    db: Session,
    crop_id: int,
    market_name: str = "",
    horizon_days: int = 14,
    persist: bool = False,
    user_id: Optional[int] = None,
) -> dict:
    crop = db.get(Crop, crop_id)
    if not crop:
        return {"available": False, "reason": "Crop not found", "crop_id": crop_id}
    df, market = _load_frame(db, crop_id, market_name)
    if df.empty or len(df) < 8:
        return {
            "available": False,
            "reason": "Not enough historical price records to fit a model for this crop/market.",
            "crop_id": crop_id,
            "crop": crop.name,
            "market": market,
            "required_records": 8,
            "available_records": int(len(df)),
        }

    model, origin, residual_std, metrics = _fit_and_evaluate(df)
    step = _step_days(df)
    last_date = df["date"].max()
    steps = max(1, math.ceil(horizon_days / step))
    future_dates = pd.Series([last_date + pd.Timedelta(days=step * (i + 1)) for i in range(steps)])
    Xf = _features(future_dates, origin)
    preds = np.maximum(model.predict(Xf), 0.01)

    hist_tail = df.tail(min(len(df), 90))
    history_points = [
        {
            "date": r.date.date().isoformat(),
            "value": round(float(r.price), 2),
            "lower": round(float(r.min_price), 2),
            "upper": round(float(r.max_price), 2),
            "kind": "historical",
        }
        for r in hist_tail.itertuples()
    ]
    forecast_points = []
    for i, (d, p) in enumerate(zip(future_dates, preds)):
        # Uncertainty widens with the forecast horizon.
        band = 1.28 * residual_std * math.sqrt(1 + i / max(1, steps))
        forecast_points.append(
            {
                "date": d.date().isoformat(),
                "value": round(float(p), 2),
                "lower": round(max(0.01, float(p) - band), 2),
                "upper": round(float(p) + band, 2),
                "kind": "predicted",
            }
        )

    recent = df.tail(4)["price"].mean()
    change_pct = round((float(preds[0]) - float(recent)) / float(recent) * 100, 2) if recent else 0.0
    direction = "rising" if change_pct > 2 else "falling" if change_pct < -2 else "stable"
    source = df["source"].iloc[-1]
    source_note = (
        "Synthetic demonstration dataset. Not a live mandi price."
        if source == "synthetic_demo"
        else f"Imported historical records ({source}). Confirm against the official source before trading."
    )
    summary = (
        f"Model estimate for {crop.name} at {market}: around ₹{float(preds[0]):.2f}/{crop.unit} "
        f"in the next {step} days ({direction}, {change_pct:+.1f}% vs the recent average). "
        "This is a statistical estimate, not a guaranteed price."
    )

    result = {
        "available": True,
        "crop_id": crop.id,
        "crop": crop.name,
        "unit": crop.unit,
        "market": market,
        "horizon_days": horizon_days,
        "step_days": step,
        "model": MODEL_NAME,
        "metrics": metrics,
        "history": history_points,
        "forecast": forecast_points,
        "summary": summary,
        "direction": direction,
        "change_pct": change_pct,
        "suggested_range": {
            "low": round(float(min(p["lower"] for p in forecast_points)), 2),
            "high": round(float(max(p["upper"] for p in forecast_points)), 2),
        },
        "data_source": source,
        "source_note": source_note,
        "confidence_note": (
            "80% interval based on in-sample residuals. Accuracy degrades with longer horizons "
            "and with market shocks that are not present in historical data."
        ),
        "generated_at": pd.Timestamp.utcnow().isoformat(),
        "is_demo": bool(df["source"].iloc[-1] == "synthetic_demo"),
    }

    if persist:
        record = ForecastResult(
            crop_id=crop.id,
            market_name=market,
            forecast_type="price",
            horizon_days=horizon_days,
            model_name=MODEL_NAME,
            metrics=metrics,
            points=forecast_points,
            summary=summary,
            confidence_note=result["confidence_note"],
            source_note=source_note,
            data_source=source,
            generated_by=user_id,
            is_demo=result["is_demo"],
        )
        db.add(record)
        db.commit()
        result["forecast_id"] = record.id

    return result


def demand_forecast(
    db: Session, crop_id: int, market_name: str = "", horizon_days: int = 30, persist: bool = False, user_id: Optional[int] = None
) -> dict:
    crop = db.get(Crop, crop_id)
    if not crop:
        return {"available": False, "reason": "Crop not found"}
    df, market = _load_frame(db, crop_id, market_name)
    if df.empty or len(df) < 12:
        return {
            "available": False,
            "reason": "Not enough arrival data to estimate demand.",
            "crop": crop.name,
            "market": market,
        }

    # Arrivals are used as the observable supply/demand indicator. Higher
    # arrivals with stable prices imply strong absorption; we model arrivals
    # directly and report the demand index transparently.
    df = df.copy()
    df["arrivals"] = df["arrivals"].replace(0, np.nan).ffill().fillna(df["arrivals"].mean())
    origin = df["date"].min()
    X = _features(df["date"], origin)
    y = df["arrivals"].to_numpy(dtype=float)
    test_size = max(3, int(round(len(df) * 0.2))) if len(df) >= 20 else 0
    metrics = {"mae": None, "rmse": None, "mape": None, "sample_size": 0}
    if test_size and len(df) - test_size >= 8:
        model_eval = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        model_eval.fit(X[:-test_size], y[:-test_size])
        metrics = _metrics(y[-test_size:], model_eval.predict(X[-test_size:]))
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    model.fit(X, y)
    residuals = y - model.predict(X)
    residual_std = float(np.std(residuals)) if len(residuals) > 1 else float(np.std(y))

    step = max(_step_days(df), 7)
    steps = max(1, math.ceil(horizon_days / step))
    last_date = df["date"].max()
    future_dates = pd.Series([last_date + pd.Timedelta(days=step * (i + 1)) for i in range(steps)])
    preds = np.maximum(model.predict(_features(future_dates, origin)), 0)
    avg_arrivals = float(df["arrivals"].tail(8).mean()) or 1.0
    points = []
    for i, (d, p) in enumerate(zip(future_dates, preds)):
        band = 1.28 * residual_std * math.sqrt(1 + i / max(1, steps))
        points.append(
            {
                "date": d.date().isoformat(),
                "value": round(float(p), 2),
                "lower": round(max(0.0, float(p) - band), 2),
                "upper": round(float(p) + band, 2),
                "kind": "predicted",
            }
        )
    change_pct = round((float(preds.mean()) - avg_arrivals) / avg_arrivals * 100, 1)
    trend = "increasing" if change_pct > 3 else "decreasing" if change_pct < -3 else "stable"

    result = {
        "available": True,
        "crop_id": crop.id,
        "crop": crop.name,
        "unit": "tonnes",
        "market": market,
        "horizon_days": horizon_days,
        "step_days": step,
        "model": MODEL_NAME,
        "metrics": metrics,
        "forecast": points,
        "trend": trend,
        "change_pct": change_pct,
        "average_recent_arrivals": round(avg_arrivals, 1),
        "summary": (
            f"Estimated market arrivals for {crop.name} at {market} are {trend} "
            f"({change_pct:+.1f}%) over the next {horizon_days} days. "
            "Arrivals are a proxy for demand; this is a forecast, not a confirmed order."
        ),
        "data_source": df["source"].iloc[-1],
        "confidence_note": "80% interval from model residuals. Demand indicators are limited to market arrivals.",
        "generated_at": pd.Timestamp.utcnow().isoformat(),
        "is_demo": bool(df["source"].iloc[-1] == "synthetic_demo"),
    }
    if persist:
        record = ForecastResult(
            crop_id=crop.id,
            market_name=market,
            forecast_type="demand",
            horizon_days=horizon_days,
            model_name=MODEL_NAME,
            metrics=metrics,
            points=points,
            summary=result["summary"],
            confidence_note=result["confidence_note"],
            source_note=result["data_source"],
            data_source=df["source"].iloc[-1],
            generated_by=user_id,
            is_demo=result["is_demo"],
        )
        db.add(record)
        db.commit()
        result["forecast_id"] = record.id
    return result


def price_comparison(db: Session, crop_id: int, days: int = 30) -> dict:
    crop = db.get(Crop, crop_id)
    if not crop:
        return {"available": False, "reason": "Crop not found"}
    cutoff = date.today() - timedelta(days=days)
    rows = (
        db.query(PriceRecord)
        .filter(PriceRecord.crop_id == crop_id, PriceRecord.price_date >= cutoff)
        .all()
    )
    if not rows:
        rows = db.query(PriceRecord).filter(PriceRecord.crop_id == crop_id).order_by(PriceRecord.price_date.desc()).limit(200).all()
    by_market: dict[str, list] = {}
    for r in rows:
        by_market.setdefault(r.market_name, []).append(r)
    markets = []
    for name, records in by_market.items():
        latest = max(records, key=lambda x: x.price_date)
        avg = sum(r.modal_price for r in records) / len(records)
        markets.append(
            {
                "market": name,
                "state": latest.state,
                "district": latest.district,
                "latest_price": round(latest.modal_price, 2),
                "min_price": round(latest.min_price, 2),
                "max_price": round(latest.max_price, 2),
                "average_price": round(avg, 2),
                "latest_date": latest.price_date.isoformat(),
                "records": len(records),
                "source": latest.source,
                "unit": latest.unit,
            }
        )
    markets.sort(key=lambda m: m["latest_price"], reverse=True)
    best = markets[0] if markets else None
    worst = markets[-1] if markets else None
    return {
        "available": bool(markets),
        "crop_id": crop.id,
        "crop": crop.name,
        "unit": crop.unit,
        "markets": markets,
        "best_market": best,
        "lowest_market": worst,
        "spread": round(best["latest_price"] - worst["latest_price"], 2) if best and worst else 0,
        "spread_pct": round((best["latest_price"] - worst["latest_price"]) / worst["latest_price"] * 100, 1)
        if best and worst and worst["latest_price"]
        else 0,
        "data_source": markets[0]["source"] if markets else "",
        "note": "Comparison uses the latest available record per market. Verify with the official mandi source before trading.",
    }


def price_history(db: Session, crop_id: int, market_name: str = "", days: int = 365) -> dict:
    cutoff = date.today() - timedelta(days=days)
    q = db.query(PriceRecord).filter(PriceRecord.crop_id == crop_id, PriceRecord.price_date >= cutoff)
    if market_name:
        q = q.filter(PriceRecord.market_name == market_name)
    rows = q.order_by(PriceRecord.price_date.asc()).all()
    return {
        "available": bool(rows),
        "points": [
            {
                "date": r.price_date.isoformat(),
                "modal_price": r.modal_price,
                "min_price": r.min_price,
                "max_price": r.max_price,
                "arrivals_tonnes": r.arrivals_tonnes,
                "market": r.market_name,
                "source": r.source,
            }
            for r in rows
        ],
    }


def selling_recommendation(db: Session, crop_id: int, quantity: float, district: str = "") -> dict:
    crop = db.get(Crop, crop_id)
    if not crop:
        return {"available": False, "reason": "Crop not found"}
    forecast = price_forecast(db, crop_id, horizon_days=14)
    comparison = price_comparison(db, crop_id, days=30)
    listing_q = db.query(ProduceListing).filter(
        ProduceListing.crop_id == crop_id, ProduceListing.availability_status == "available"
    )
    if district:
        listing_q = listing_q.filter(ProduceListing.district == district)
    peer_listings = listing_q.limit(50).all()
    peer_prices = [l.expected_price for l in peer_listings]
    peer_avg = round(sum(peer_prices) / len(peer_prices), 2) if peer_prices else None

    if forecast.get("available"):
        anchor = float(forecast["forecast"][0]["value"])
    elif peer_avg:
        anchor = peer_avg
    else:
        return {
            "available": False,
            "reason": "No price history or peer listings are available for this crop yet.",
            "crop": crop.name,
        }

    low = round(anchor * 0.95, 2)
    high = round(anchor * 1.06, 2)
    reasons = []
    if forecast.get("available"):
        reasons.append(
            f"Model estimate for {forecast['market']} is ₹{anchor:.2f}/{crop.unit} "
            f"({forecast['direction']}, {forecast['change_pct']:+.1f}%)."
        )
        if forecast["metrics"].get("mape") is not None:
            reasons.append(f"Backtest MAPE {forecast['metrics']['mape']}% (lower is better).")
    if peer_avg:
        reasons.append(
            f"{len(peer_listings)} active peer listing(s) in the selected area average ₹{peer_avg:.2f}/{crop.unit}."
        )
    if comparison.get("best_market"):
        bm = comparison["best_market"]
        reasons.append(
            f"{bm['market']} shows the highest latest price (₹{bm['latest_price']:.2f}) "
            f"across {len(comparison['markets'])} markets."
        )
    if crop.is_perishable and crop.shelf_life_days <= 5:
        reasons.append(
            f"{crop.name} is perishable (about {crop.shelf_life_days} days shelf life); "
            "prioritise a faster sale or cold storage over holding for a higher price."
        )
    if quantity > 0:
        reasons.append(f"Recommendation is based on a lot of {quantity:g} {crop.unit}.")
    reasons.append("This is decision support, not a guaranteed price. Confirm local demand before committing.")

    return {
        "available": True,
        "crop_id": crop.id,
        "crop": crop.name,
        "unit": crop.unit,
        "anchor_price": round(anchor, 2),
        "suggested_low": low,
        "suggested_high": high,
        "peer_average": peer_avg,
        "peer_listings": len(peer_listings),
        "best_market": comparison.get("best_market"),
        "forecast_direction": forecast.get("direction"),
        "metrics": forecast.get("metrics"),
        "reasons": reasons,
        "data_source": forecast.get("data_source", "synthetic_demo"),
        "disclaimer": "Statistical decision support only. Not agronomic or financial advice.",
    }


def market_list(db: Session) -> list[dict]:
    rows = (
        db.query(
            PriceRecord.market_name,
            PriceRecord.state,
            PriceRecord.district,
            func.count(PriceRecord.id).label("records"),
            func.max(PriceRecord.price_date).label("latest"),
        )
        .group_by(PriceRecord.market_name, PriceRecord.state, PriceRecord.district)
        .order_by(PriceRecord.market_name)
        .all()
    )
    return [
        {
            "market": r.market_name,
            "state": r.state,
            "district": r.district,
            "records": r.records,
            "latest_date": r.latest.isoformat() if r.latest else None,
        }
        for r in rows
    ]
