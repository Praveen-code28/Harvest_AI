"""Deterministic buyer-matching tests: eligibility filters, scoring, explanations, tie-breaks."""
from datetime import date, timedelta

from app.services.matching import TOTAL_WEIGHT, WEIGHTS
from tests.conftest import auth_headers, unique_email


def _crop_id(client, name="Tomato"):
    return next(c["id"] for c in client.get("/api/catalog/crops").json() if c["name"] == name)


def _register(client, role, **extra):
    email = unique_email(role)
    payload = {
        "role": role,
        "email": email,
        "password": "MatchTest@1",
        "full_name": extra.pop("full_name", f"Match {role.title()}"),
        **extra,
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201, response.text
    return email, {"Authorization": f"Bearer {response.json()['access_token']}"}, response.json()["user"]


def _create_listing(client, headers, **overrides):
    payload = {
        "crop_id": _crop_id(client, "Tomato"),
        "title": f"Match Lot {date.today().isoformat()}",
        "quantity_available": 1000,
        "unit": "kg",
        "quality_grade": "A",
        "harvest_date": (date.today() - timedelta(days=1)).isoformat(),
        "expected_price": 40,
        "min_order_quantity": 25,
        "village": "Thiruvaiyaru",
        "district": "Thanjavur",
        "state": "Tamil Nadu",
        "latitude": 10.884,
        "longitude": 79.103,
        "is_organic": "no",
    }
    payload.update(overrides)
    response = client.post("/api/listings", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_matching_weights_sum_to_100():
    assert TOTAL_WEIGHT == 100
    assert sum(WEIGHTS.values()) == 100
    assert set(WEIGHTS) == {
        "crop_match",
        "quantity_fit",
        "proximity",
        "price_fit",
        "quality_fit",
        "delivery_fit",
        "urgency_fit",
        "buyer_trust",
    }


def test_matching_endpoint_owner_only_and_structure(client, farmer_headers, farmer2_headers, wholesaler_headers):
    listing = _create_listing(client, farmer_headers, title="Match Structure Tomato Lot")
    lid = listing["id"]

    assert client.get(f"/api/listings/{lid}/buyer-matches").status_code == 401
    assert client.get(f"/api/listings/{lid}/buyer-matches", headers=wholesaler_headers).status_code == 403
    assert client.get(f"/api/listings/{lid}/buyer-matches", headers=farmer2_headers).status_code == 403

    response = client.get(f"/api/listings/{lid}/buyer-matches", headers=farmer_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["weights"] == WEIGHTS
    assert body["scale"]
    assert body["recommendations"], "seeded buyers who buy Tomato should be recommended"

    scores = [r["score"] for r in body["recommendations"]]
    assert scores == sorted(scores, reverse=True)
    for index, rec in enumerate(body["recommendations"], start=1):
        assert rec["rank"] == index
        assert set(rec["factors"]) == set(WEIGHTS)
        for factor, value in rec["factors"].items():
            assert 0 <= value <= WEIGHTS[factor], f"{factor} out of range: {value}"
        assert abs(sum(rec["factors"].values()) - rec["score"]) < 0.2
        assert rec["reasons"], "every recommendation must carry explanations"
        assert 0 <= rec["score"] <= 100

    # Excluded buyers must be reported with a reason, never silently dropped.
    for ex in body["excluded"]:
        assert ex["reason"]
        assert ex["buyer_id"] not in {r["buyer_id"] for r in body["recommendations"]}


def test_incompatible_buyers_are_excluded_before_scoring(client, farmer_headers):
    listing = _create_listing(
        client, farmer_headers, title="Eligibility Probe Tomato Lot", min_order_quantity=25, quantity_available=1000
    )
    lid = listing["id"]

    _, _, eligible_user = _register(
        client,
        "wholesaler",
        full_name="Eligible Wholesaler",
        buyer_profile={
            "business_name": "Eligible Traders",
            "preferred_crops": "Tomato, Onion",
            "monthly_volume_kg": 5000,
            "max_price_per_kg": 45,
            "district": "Thanjavur",
            "state": "Tamil Nadu",
            "latitude": 10.9,
            "longitude": 79.1,
            "delivery_preference": "pickup",
        },
    )
    _, _, crop_user = _register(
        client,
        "wholesaler",
        full_name="Crop Mismatch Buyer",
        buyer_profile={
            "business_name": "Wheat Only Traders",
            "preferred_crops": "Wheat",
            "monthly_volume_kg": 5000,
            "max_price_per_kg": 45,
            "district": "Thanjavur",
            "state": "Tamil Nadu",
        },
    )
    _, _, small_user = _register(
        client,
        "retailer",
        full_name="Small Volume Buyer",
        buyer_profile={
            "business_name": "Tiny Shop",
            "preferred_crops": "Tomato",
            "monthly_volume_kg": 5,
            "max_price_per_kg": 45,
            "district": "Thanjavur",
            "state": "Tamil Nadu",
        },
    )

    body = client.get(f"/api/listings/{lid}/buyer-matches", headers=farmer_headers).json()
    recommended_ids = {r["buyer_id"] for r in body["recommendations"]}
    excluded = {e["buyer_id"]: e["reason"] for e in body["excluded"]}

    assert eligible_user["id"] in recommended_ids
    assert crop_user["id"] not in recommended_ids
    assert small_user["id"] not in recommended_ids
    assert "Wheat" in excluded[crop_user["id"]] and "Tomato" in excluded[crop_user["id"]]
    assert "below this lot's minimum order" in excluded[small_user["id"]]

    eligible_rec = next(r for r in body["recommendations"] if r["buyer_id"] == eligible_user["id"])
    assert eligible_rec["factors"]["crop_match"] == 20.0
    assert eligible_rec["factors"]["quantity_fit"] == 15.0
    assert eligible_rec["factors"]["price_fit"] == 15.0
    assert any("recorded crop preferences" in reason for reason in eligible_rec["reasons"])


def test_price_ceiling_affects_price_fit(client, farmer_headers):
    listing = _create_listing(client, farmer_headers, title="Price Ceiling Probe Lot", expected_price=40)
    lid = listing["id"]

    common = {
        "preferred_crops": "Tomato",
        "monthly_volume_kg": 5000,
        "district": "Thanjavur",
        "state": "Tamil Nadu",
        "latitude": 10.9,
        "longitude": 79.1,
        "delivery_preference": "pickup",
    }
    _, _, high = _register(client, "wholesaler", buyer_profile={**common, "business_name": "High Ceiling Co", "max_price_per_kg": 50})
    _, _, low = _register(client, "wholesaler", buyer_profile={**common, "business_name": "Low Ceiling Co", "max_price_per_kg": 30})

    body = client.get(f"/api/listings/{lid}/buyer-matches", headers=farmer_headers).json()
    recs = {r["buyer_id"]: r for r in body["recommendations"]}
    high_rec, low_rec = recs[high["id"]], recs[low["id"]]
    assert high_rec["factors"]["price_fit"] == 15.0
    assert low_rec["factors"]["price_fit"] < 15.0
    assert any("exceeds the buyer's ceiling" in reason for reason in low_rec["reasons"])
    assert high_rec["score"] > low_rec["score"]


def test_missing_data_scores_neutrally_and_explains(client, farmer_headers):
    listing = _create_listing(client, farmer_headers, title="Missing Data Probe Lot")
    lid = listing["id"]
    _, _, sparse = _register(
        client,
        "buyer",
        full_name="Sparse Profile Buyer",
        buyer_profile={"business_name": "Sparse Buyer", "preferred_crops": "Tomato"},
    )
    body = client.get(f"/api/listings/{lid}/buyer-matches", headers=farmer_headers).json()
    rec = next(r for r in body["recommendations"] if r["buyer_id"] == sparse["id"])
    assert rec["factors"]["quantity_fit"] == 7.5
    assert rec["factors"]["price_fit"] == 7.5
    assert rec["factors"]["urgency_fit"] == 5.0
    joined = " ".join(rec["reasons"]).lower()
    assert "uncertain" in joined
    assert "unverified" in joined


def test_tie_break_is_deterministic(client, farmer_headers):
    listing = _create_listing(
        client,
        farmer_headers,
        title="Tie Break Probe Lot",
        latitude=None,
        longitude=None,
        min_order_quantity=1,
    )
    lid = listing["id"]
    profile = {
        "business_name": "Twin Traders",
        "buyer_type": "wholesaler",
        "preferred_crops": "Tomato",
        "monthly_volume_kg": 5000,
        "max_price_per_kg": 60,
        "district": "Thanjavur",
        "state": "Tamil Nadu",
        "delivery_preference": "pickup",
    }
    _, _, twin_a = _register(client, "wholesaler", full_name="Twin A", buyer_profile=dict(profile))
    _, _, twin_b = _register(client, "wholesaler", full_name="Twin B", buyer_profile=dict(profile))

    first = client.get(f"/api/listings/{lid}/buyer-matches", headers=farmer_headers).json()["recommendations"]
    second = client.get(f"/api/listings/{lid}/buyer-matches", headers=farmer_headers).json()["recommendations"]
    assert [(r["buyer_id"], r["score"]) for r in first] == [(r["buyer_id"], r["score"]) for r in second]

    recs = {r["buyer_id"]: r for r in first}
    assert recs[twin_a["id"]]["score"] == recs[twin_b["id"]]["score"]
    pair = [r["buyer_id"] for r in first if r["buyer_id"] in {twin_a["id"], twin_b["id"]}]
    assert pair == sorted(pair), "equal scores must tie-break by ascending buyer id"


def test_persist_recommendations_and_read_back(client, farmer_headers):
    listing = _create_listing(client, farmer_headers, title="Persisted Matches Lot")
    lid = listing["id"]
    generated = client.get(f"/api/listings/{lid}/buyer-matches", params={"persist": "true"}, headers=farmer_headers)
    assert generated.status_code == 200
    recs = generated.json()["recommendations"]
    assert recs

    stored = client.get("/api/ai/buyer-recommendations", headers=farmer_headers)
    assert stored.status_code == 200
    match = next((item for item in stored.json()["listings"] if item["listing_id"] == lid), None)
    assert match is not None
    assert [r["buyer_id"] for r in match["recommendations"]] == [r["buyer_id"] for r in recs]
    assert match["recommendations"][0]["reasons"]
