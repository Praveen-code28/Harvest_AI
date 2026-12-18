"""Storage provider, facility, booking and capacity-integrity tests."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest

from tests.conftest import auth_headers, unique_email


@pytest.fixture(scope="module")
def storage_headers(client):
    return auth_headers(client, "storage@harvestai.demo")


def register_storage_provider(client, prefix="storage"):
    email = unique_email(prefix)
    response = client.post(
        "/api/auth/register",
        json={
            "role": "storage_provider",
            "email": email,
            "password": "StrongPass123!",
            "full_name": "Test Storage Owner",
            "phone": "9111111111",
            "storage_profile": {
                "company_name": "Test Cold Chain Co",
                "district": "Thanjavur",
                "state": "Tamil Nadu",
                "service_areas": ["Thanjavur"],
            },
        },
    )
    assert response.status_code == 201, response.text
    token = response.json()["access_token"]
    return email, {"Authorization": f"Bearer {token}"}


def create_facility(client, headers, **overrides):
    payload = {
        "name": "Pytest Dry Warehouse",
        "facility_type": "dry",
        "address": "1 Test Road",
        "district": "Thanjavur",
        "state": "Tamil Nadu",
        "total_capacity_tonnes": 10,
        "price_per_tonne_month": 500,
        "suitable_crops": ["Paddy"],
        "temperature_range": "Below 30 C",
        "humidity_range": "60-65%",
        "contact_phone": "9222222222",
    }
    payload.update(overrides)
    response = client.post("/api/storage/facilities", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def paddy_id(client):
    crops = client.get("/api/catalog/crops", params={"q": "Paddy"}).json()
    return next(c["id"] for c in crops if c["name"] == "Paddy")


def tomato_id(client):
    crops = client.get("/api/catalog/crops", params={"q": "Tomato"}).json()
    return next(c["id"] for c in crops if c["name"] == "Tomato")


def create_storage_booking(client, farmer, facility_id, crop_id, quantity=4, start_offset=1, days=30):
    response = client.post(
        "/api/storage/bookings",
        headers=farmer,
        json={
            "facility_id": facility_id,
            "crop_id": crop_id,
            "quantity_tonnes": quantity,
            "start_date": (date.today() + timedelta(days=start_offset)).isoformat(),
            "end_date": (date.today() + timedelta(days=start_offset + days)).isoformat(),
            "notes": "Pytest booking",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def facility_state(client, facility_id):
    response = client.get(f"/api/storage/facilities/{facility_id}")
    assert response.status_code == 200, response.text
    return response.json()


def test_storage_provider_registration_profile_and_role_guard(client):
    _, headers = register_storage_provider(client)
    profile = client.get("/api/storage/provider/profile", headers=headers)
    assert profile.status_code == 200, profile.text
    assert profile.json()["company_name"] == "Test Cold Chain Co"
    assert profile.json()["district"] == "Thanjavur"

    updated = client.patch(
        "/api/storage/provider/profile",
        headers=headers,
        json={"company_name": "Updated Storage Co", "service_areas": ["Thanjavur", "Chennai"]},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["company_name"] == "Updated Storage Co"
    assert updated.json()["service_areas"] == ["Thanjavur", "Chennai"]

    forbidden = client.get("/api/storage/provider/profile", headers=auth_headers(client, "farmer1@harvestai.demo"))
    assert forbidden.status_code == 403


def test_facility_crud_search_filters_and_authorization(client, storage_headers, farmer_headers, admin_headers):
    facility = create_facility(
        client,
        storage_headers,
        name="Pytest Searchable Paddy Store",
        district="Pytestville",
        total_capacity_tonnes=20,
        price_per_tonne_month=310,
    )
    crop = paddy_id(client)
    listed = client.get(
        "/api/storage/facilities",
        params={"q": "Searchable", "district": "Pytestville", "facility_type": "dry", "crop_id": crop},
    )
    assert listed.status_code == 200, listed.text
    assert any(item["id"] == facility["id"] for item in listed.json()["items"])
    assert facility["available_capacity_tonnes"] == 20
    assert facility["occupied_capacity_tonnes"] == 0
    assert facility["billing_unit"] == "tonne_month"

    wrong_role = client.post(
        "/api/storage/facilities",
        headers=farmer_headers,
        json={"name": "Farmer Facility", "total_capacity_tonnes": 2, "price_per_tonne_month": 100},
    )
    assert wrong_role.status_code == 403
    wrong_owner = client.patch(
        f"/api/storage/facilities/{facility['id']}", headers=farmer_headers, json={"price_per_tonne_month": 400}
    )
    assert wrong_owner.status_code == 403

    updated = client.patch(
        f"/api/storage/facilities/{facility['id']}",
        headers=storage_headers,
        json={"total_capacity_tonnes": 25, "price_per_tonne_month": 325},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["total_capacity_tonnes"] == 25
    assert updated.json()["available_capacity_tonnes"] == 25
    assert updated.json()["price_per_tonne_month"] == 325

    admin_update = client.patch(
        f"/api/storage/facilities/{facility['id']}", headers=admin_headers, json={"is_active": False}
    )
    assert admin_update.status_code == 200, admin_update.text
    public_get = client.get(f"/api/storage/facilities/{facility['id']}")
    assert public_get.status_code == 404
    owner_get = client.get(f"/api/storage/facilities/{facility['id']}", headers=storage_headers)
    assert owner_get.status_code == 200


def test_storage_quote_compatibility_cost_and_validation(client, storage_headers, farmer_headers):
    cold = create_facility(
        client,
        storage_headers,
        name="Pytest Tomato Cold Store",
        facility_type="cold",
        suitable_crops=["Tomato"],
        total_capacity_tonnes=5,
        price_per_tonne_month=600,
    )
    tomato = tomato_id(client)
    paddy = paddy_id(client)
    start = date.today() + timedelta(days=1)
    end = start + timedelta(days=30)
    quote = client.post(
        "/api/storage/quote",
        json={"facility_id": cold["id"], "crop_id": tomato, "quantity_tonnes": 2, "start_date": start.isoformat(), "end_date": end.isoformat()},
    )
    assert quote.status_code == 200, quote.text
    body = quote.json()
    assert body["compatibility"]["compatible"] is True
    assert body["can_book"] is True
    assert body["cost"]["total_cost"] == 1200
    assert body["cost"]["duration_days"] == 30

    incompatible = client.post(
        "/api/storage/quote",
        json={"facility_id": cold["id"], "crop_id": paddy, "quantity_tonnes": 1, "start_date": start.isoformat(), "end_date": end.isoformat()},
    )
    assert incompatible.status_code == 200
    assert incompatible.json()["compatibility"]["compatible"] is False
    assert incompatible.json()["can_book"] is False
    rejected = client.post(
        "/api/storage/bookings",
        headers=farmer_headers,
        json={"facility_id": cold["id"], "crop_id": paddy, "quantity_tonnes": 1, "start_date": start.isoformat(), "end_date": end.isoformat()},
    )
    assert rejected.status_code == 400

    too_much = client.post(
        "/api/storage/bookings",
        headers=farmer_headers,
        json={"facility_id": cold["id"], "crop_id": tomato, "quantity_tonnes": 6, "start_date": start.isoformat(), "end_date": end.isoformat()},
    )
    assert too_much.status_code == 400
    past = client.post(
        "/api/storage/bookings",
        headers=farmer_headers,
        json={"facility_id": cold["id"], "crop_id": tomato, "quantity_tonnes": 1, "start_date": (date.today() - timedelta(days=2)).isoformat(), "end_date": end.isoformat()},
    )
    assert past.status_code == 400
    invalid = client.post(
        "/api/storage/bookings",
        headers=farmer_headers,
        json={"facility_id": cold["id"], "crop_id": tomato, "quantity_tonnes": 0, "start_date": start.isoformat(), "end_date": end.isoformat()},
    )
    assert invalid.status_code == 422


def test_storage_booking_lifecycle_capacity_and_notifications(client, storage_headers, farmer_headers):
    facility = create_facility(client, storage_headers, name="Pytest Lifecycle Store", total_capacity_tonnes=10)
    booking = create_storage_booking(client, farmer_headers, facility["id"], paddy_id(client), quantity=4)
    assert booking["status"] == "requested"
    assert facility_state(client, facility["id"])["available_capacity_tonnes"] == 10

    confirmed = client.post(
        f"/api/storage/bookings/{booking['id']}/status", headers=storage_headers, json={"action": "confirm"}
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"
    state = facility_state(client, facility["id"])
    assert state["available_capacity_tonnes"] == 6
    assert state["occupied_capacity_tonnes"] == 4

    duplicate = client.post(
        f"/api/storage/bookings/{booking['id']}/status", headers=storage_headers, json={"action": "confirm"}
    )
    assert duplicate.status_code == 400
    assert facility_state(client, facility["id"])["available_capacity_tonnes"] == 6

    farmer_forbidden = client.post(
        f"/api/storage/bookings/{booking['id']}/status", headers=farmer_headers, json={"action": "check_in"}
    )
    assert farmer_forbidden.status_code == 403
    checked_in = client.post(
        f"/api/storage/bookings/{booking['id']}/status", headers=storage_headers, json={"action": "check_in", "note": "Crates received"}
    )
    assert checked_in.status_code == 200, checked_in.text
    assert checked_in.json()["status"] == "checked_in"
    assert facility_state(client, facility["id"])["available_capacity_tonnes"] == 6

    completed = client.post(
        f"/api/storage/bookings/{booking['id']}/status", headers=storage_headers, json={"action": "complete"}
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "completed"
    assert facility_state(client, facility["id"])["available_capacity_tonnes"] == 10

    notifications = client.get("/api/notifications", headers=farmer_headers, params={"notif_type": "storage", "page_size": 100})
    assert notifications.status_code == 200
    titles = [item["title"] for item in notifications.json()["items"]]
    assert "Storage booking confirmed" in titles
    assert "Storage booking completed" in titles


def test_storage_reject_cancel_release_and_ownership(client, storage_headers, farmer_headers):
    facility = create_facility(client, storage_headers, name="Pytest Release Store", total_capacity_tonnes=12)
    crop = paddy_id(client)
    first = create_storage_booking(client, farmer_headers, facility["id"], crop, quantity=5)
    client.post(f"/api/storage/bookings/{first['id']}/status", headers=storage_headers, json={"action": "confirm"})
    assert facility_state(client, facility["id"])["available_capacity_tonnes"] == 7
    cancelled = client.post(
        f"/api/storage/bookings/{first['id']}/status", headers=farmer_headers, json={"action": "cancel", "note": "Sold locally"}
    )
    assert cancelled.status_code == 200, cancelled.text
    assert facility_state(client, facility["id"])["available_capacity_tonnes"] == 12

    second = create_storage_booking(client, farmer_headers, facility["id"], crop, quantity=4)
    client.post(f"/api/storage/bookings/{second['id']}/status", headers=storage_headers, json={"action": "confirm"})
    provider_cancel = client.post(
        f"/api/storage/bookings/{second['id']}/status", headers=storage_headers, json={"action": "cancel", "note": "Facility maintenance"}
    )
    assert provider_cancel.status_code == 200, provider_cancel.text
    assert facility_state(client, facility["id"])["available_capacity_tonnes"] == 12

    third = create_storage_booking(client, farmer_headers, facility["id"], crop, quantity=3)
    farmer_reject = client.post(
        f"/api/storage/bookings/{third['id']}/status", headers=farmer_headers, json={"action": "reject"}
    )
    assert farmer_reject.status_code == 403
    rejected = client.post(
        f"/api/storage/bookings/{third['id']}/status", headers=storage_headers, json={"action": "reject", "note": "No space for requested dates"}
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"
    assert facility_state(client, facility["id"])["available_capacity_tonnes"] == 12

    _, other_provider = register_storage_provider(client, "other-storage")
    fourth = create_storage_booking(client, farmer_headers, facility["id"], crop, quantity=1)
    other = client.post(
        f"/api/storage/bookings/{fourth['id']}/status", headers=other_provider, json={"action": "confirm"}
    )
    assert other.status_code == 403


def test_storage_overbooking_and_concurrent_confirmation(client, storage_headers, farmer_headers):
    facility = create_facility(client, storage_headers, name="Pytest Overbooking Store", total_capacity_tonnes=10)
    crop = paddy_id(client)
    first = create_storage_booking(client, farmer_headers, facility["id"], crop, quantity=6)
    second = create_storage_booking(client, farmer_headers, facility["id"], crop, quantity=6)

    confirmed = client.post(
        f"/api/storage/bookings/{first['id']}/status", headers=storage_headers, json={"action": "confirm"}
    )
    assert confirmed.status_code == 200, confirmed.text
    insufficient = client.post(
        f"/api/storage/bookings/{second['id']}/status", headers=storage_headers, json={"action": "confirm"}
    )
    assert insufficient.status_code == 409, insufficient.text
    state = facility_state(client, facility["id"])
    assert state["available_capacity_tonnes"] == 4
    assert state["occupied_capacity_tonnes"] == 6

    concurrent_facility = create_facility(client, storage_headers, name="Pytest Concurrent Store", total_capacity_tonnes=10)
    one = create_storage_booking(client, farmer_headers, concurrent_facility["id"], crop, quantity=6)
    two = create_storage_booking(client, farmer_headers, concurrent_facility["id"], crop, quantity=6)

    def confirm(booking_id):
        return client.post(
            f"/api/storage/bookings/{booking_id}/status",
            headers=storage_headers,
            json={"action": "confirm"},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(confirm, [one["id"], two["id"]]))
    assert sorted(statuses) == [200, 409], statuses
    state = facility_state(client, concurrent_facility["id"])
    assert state["available_capacity_tonnes"] == 4
    assert state["available_capacity_tonnes"] >= 0
    assert state["occupied_capacity_tonnes"] == 6


def test_storage_booking_access_isolation(client, storage_headers, farmer_headers, farmer2_headers, wholesaler_headers):
    facility = create_facility(client, storage_headers, name="Pytest Isolation Store")
    booking = create_storage_booking(client, farmer_headers, facility["id"], paddy_id(client), quantity=1)
    assert client.get(f"/api/storage/bookings/{booking['id']}", headers=farmer2_headers).status_code == 403
    assert client.get(f"/api/storage/bookings/{booking['id']}").status_code == 401
    assert client.get("/api/storage/bookings", headers=wholesaler_headers).status_code == 403
    mine = client.get("/api/storage/bookings", headers=farmer2_headers, params={"page_size": 100})
    assert mine.status_code == 200
    assert all(item["farmer_id"] != booking["farmer_id"] or item["id"] != booking["id"] for item in mine.json()["items"])
    owner = client.get(f"/api/storage/bookings/{booking['id']}", headers=farmer_headers)
    assert owner.status_code == 200
    provider = client.get(f"/api/storage/bookings/{booking['id']}", headers=storage_headers)
    assert provider.status_code == 200
