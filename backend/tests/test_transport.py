"""Transport provider, vehicle, booking and delivery lifecycle tests."""
from datetime import date, timedelta

import pytest

from tests.conftest import auth_headers, unique_email


@pytest.fixture(scope="module")
def transport_headers(client):
    return auth_headers(client, "transport@harvestai.demo")


def register_transport_provider(client, prefix="transport", small=False):
    email = unique_email(prefix)
    response = client.post(
        "/api/auth/register",
        json={
            "role": "transport_provider",
            "email": email,
            "password": "StrongPass123!",
            "full_name": "Test Transport Owner",
            "phone": "9333333333",
            "transport_profile": {
                "company_name": "Pytest Logistics",
                "service_areas": ["Thanjavur", "Chennai"],
                "base_rate_per_km": 20,
                "min_charge": 600,
            },
        },
    )
    assert response.status_code == 201, response.text
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    profile = client.get("/api/transport/provider/profile", headers=headers)
    assert profile.status_code == 200, profile.text
    provider = profile.json()
    create_vehicle(client, headers, capacity_kg=100 if small else 5000)
    return headers, provider


def create_vehicle(client, headers, **overrides):
    payload = {
        "registration_number": f"TN 99 {unique_email('v')[:8].upper()}",
        "vehicle_type": "truck",
        "capacity_kg": 5000,
        "refrigerated": False,
        "driver_name": "Test Driver",
        "driver_phone": "9444444444",
        "supported_produce_types": ["Paddy", "Tomato"],
    }
    payload.update(overrides)
    response = client.post("/api/transport/provider/vehicles", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def create_transport_booking(client, headers, provider_id, **overrides):
    payload = {
        "provider_id": provider_id,
        "pickup_location": "Pytest Farm, Thanjavur",
        "drop_location": "Pytest Market, Chennai",
        "distance_km": 80,
        "scheduled_date": (date.today() + timedelta(days=1)).isoformat(),
        "cargo_description": "Paddy bags",
        "weight_kg": 500,
    }
    payload.update(overrides)
    response = client.post("/api/transport/bookings", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def action(client, headers, booking_id, name, **extra):
    return client.post(
        f"/api/transport/bookings/{booking_id}/status",
        headers=headers,
        json={"action": name, **extra},
    )


def test_transport_provider_registration_profile_and_vehicle_management(client, farmer_headers):
    headers, provider = register_transport_provider(client)
    assert provider["company_name"] == "Pytest Logistics"
    assert provider["base_rate_per_km"] == 20
    updated = client.patch(
        "/api/transport/provider/profile",
        headers=headers,
        json={"base_rate_per_km": 22, "min_charge": 650, "service_areas": ["Madurai"]},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["base_rate_per_km"] == 22
    assert updated.json()["service_areas"] == ["Madurai"]

    vehicles = client.get("/api/transport/provider/vehicles", headers=headers)
    assert vehicles.status_code == 200
    assert vehicles.json()["total"] == 1
    vehicle = vehicles.json()["items"][0]
    assert vehicle["supported_produce_types"] == ["Paddy", "Tomato"]

    duplicate = client.post(
        "/api/transport/provider/vehicles",
        headers=headers,
        json={"registration_number": vehicle["registration_number"], "capacity_kg": 1000},
    )
    assert duplicate.status_code == 409
    forbidden = client.post(
        "/api/transport/provider/vehicles",
        headers=farmer_headers,
        json={"registration_number": "TN 00 AA 0001", "capacity_kg": 1000},
    )
    assert forbidden.status_code == 403

    patched = client.patch(
        f"/api/transport/provider/vehicles/{vehicle['id']}",
        headers=headers,
        json={"is_available": False, "refrigerated": True, "vehicle_type": "refrigerated_van"},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["is_available"] is False
    assert patched.json()["refrigerated"] is True
    deleted = client.delete(f"/api/transport/provider/vehicles/{vehicle['id']}", headers=headers)
    assert deleted.status_code == 200, deleted.text


def test_transport_discovery_estimate_and_vehicle_capacity(client, transport_headers, farmer_headers):
    profile = client.get("/api/transport/provider/profile", headers=transport_headers).json()
    providers = client.get("/api/transport/providers", params={"min_capacity_kg": 2000, "service_area": "Thanjavur"})
    assert providers.status_code == 200, providers.text
    assert any(item["id"] == profile["id"] for item in providers.json()["items"])

    estimate = client.post(
        "/api/transport/estimate", json={"provider_id": profile["id"], "distance_km": 100, "weight_kg": 1000}
    )
    assert estimate.status_code == 200, estimate.text
    assert estimate.json()["cost"]["estimated_cost"] == 1800
    assert estimate.json()["eligible_vehicles"]
    minimum = client.post(
        "/api/transport/estimate", json={"provider_id": profile["id"], "distance_km": 10, "weight_kg": 100}
    )
    assert minimum.json()["cost"]["estimated_cost"] == 500
    invalid = client.post("/api/transport/estimate", json={"provider_id": profile["id"], "distance_km": 0})
    assert invalid.status_code == 400

    small_headers, small_provider = register_transport_provider(client, "small-transport", small=True)
    small_vehicle = client.get("/api/transport/provider/vehicles", headers=small_headers).json()["items"][0]
    too_heavy = client.post(
        "/api/transport/bookings",
        headers=farmer_headers,
        json={
            "provider_id": small_provider["id"],
            "vehicle_id": small_vehicle["id"],
            "pickup_location": "Farm",
            "drop_location": "Market",
            "distance_km": 20,
            "weight_kg": 500,
        },
    )
    assert too_heavy.status_code == 400
    no_capable = client.post(
        "/api/transport/bookings",
        headers=farmer_headers,
        json={
            "provider_id": small_provider["id"],
            "pickup_location": "Farm",
            "drop_location": "Market",
            "distance_km": 20,
            "weight_kg": 500,
        },
    )
    assert no_capable.status_code == 400

    client.patch(
        f"/api/transport/provider/vehicles/{small_vehicle['id']}", headers=small_headers, json={"is_available": False}
    )
    unavailable = client.post(
        "/api/transport/bookings",
        headers=farmer_headers,
        json={
            "provider_id": small_provider["id"],
            "vehicle_id": small_vehicle["id"],
            "pickup_location": "Farm",
            "drop_location": "Market",
            "distance_km": 20,
            "weight_kg": 50,
        },
    )
    assert unavailable.status_code == 400


def test_transport_booking_delivery_lifecycle_tracking_and_notifications(client, transport_headers, farmer_headers):
    provider = client.get("/api/transport/provider/profile", headers=transport_headers).json()
    vehicle = create_vehicle(client, transport_headers, registration_number="TN 99 LIFE 001")
    booking = create_transport_booking(client, farmer_headers, provider["id"], weight_kg=500)
    assert booking["status"] == "requested"
    assert booking["estimated_cost"] == 1440  # 80 km x seeded ₹18/km
    assert booking["events"][0]["status"] == "requested"

    accepted = action(client, transport_headers, booking["id"], "accept")
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "accepted"
    duplicate = action(client, transport_headers, booking["id"], "accept")
    assert duplicate.status_code == 400

    assigned = action(client, transport_headers, booking["id"], "assign_vehicle", vehicle_id=vehicle["id"])
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["status"] == "pickup_assigned"
    assert assigned.json()["vehicle"]["id"] == vehicle["id"]

    picked = action(client, transport_headers, booking["id"], "pick_up", note="Loaded at farm")
    assert picked.status_code == 200, picked.text
    assert picked.json()["status"] == "picked_up"
    transit = action(client, transport_headers, booking["id"], "start_transit")
    assert transit.status_code == 200, transit.text
    assert transit.json()["status"] == "in_transit"
    delivered = action(client, transport_headers, booking["id"], "deliver", note="Delivered at market")
    assert delivered.status_code == 200, delivered.text
    assert delivered.json()["status"] == "delivered"
    assert action(client, transport_headers, booking["id"], "deliver").status_code == 400

    tracking = client.get(f"/api/transport/bookings/{booking['id']}/tracking", headers=farmer_headers)
    assert tracking.status_code == 200, tracking.text
    statuses = [event["status"] for event in tracking.json()["events"]]
    assert statuses == ["requested", "accepted", "pickup_assigned", "picked_up", "in_transit", "delivered"]
    assert "No live GPS" in tracking.json()["disclaimer"]

    notifications = client.get("/api/notifications", headers=farmer_headers, params={"notif_type": "transport", "page_size": 100})
    titles = [item["title"] for item in notifications.json()["items"]]
    assert "Transport booking accepted" in titles
    assert "Delivery completed" in titles

    cannot_delete = client.delete(f"/api/transport/provider/vehicles/{vehicle['id']}", headers=transport_headers)
    assert cannot_delete.status_code == 400


def test_transport_accept_with_vehicle_reject_and_cancel_rules(client, transport_headers, farmer_headers):
    provider = client.get("/api/transport/provider/profile", headers=transport_headers).json()
    vehicle = create_vehicle(client, transport_headers, registration_number="TN 99 RULE 001")
    preselected = create_transport_booking(client, farmer_headers, provider["id"], vehicle_id=vehicle["id"])
    accepted = action(client, transport_headers, preselected["id"], "accept")
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "pickup_assigned"
    farmer_cancel = action(client, farmer_headers, preselected["id"], "cancel", note="Changed plan")
    assert farmer_cancel.status_code == 200, farmer_cancel.text

    rejected_booking = create_transport_booking(client, farmer_headers, provider["id"])
    rejected = action(client, transport_headers, rejected_booking["id"], "reject", note="No route availability")
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"

    after_pickup = create_transport_booking(client, farmer_headers, provider["id"], vehicle_id=vehicle["id"])
    action(client, transport_headers, after_pickup["id"], "accept")
    action(client, transport_headers, after_pickup["id"], "pick_up")
    requester_cancel = action(client, farmer_headers, after_pickup["id"], "cancel")
    assert requester_cancel.status_code == 403
    provider_cancel = action(client, transport_headers, after_pickup["id"], "cancel", note="Vehicle breakdown")
    assert provider_cancel.status_code == 200, provider_cancel.text


def test_transport_order_ownership_and_duplicate_active_booking(client, transport_headers, farmer_headers, farmer2_headers):
    provider = client.get("/api/transport/provider/profile", headers=transport_headers).json()
    # Seeded order HA-DEMO-1001 belongs to farmer1/wholesaler and its transport is delivered.
    orders = client.get("/api/orders", headers=farmer_headers, params={"q": "HA-DEMO-1001"})
    order_id = orders.json()["items"][0]["id"]
    forbidden = client.post(
        "/api/transport/bookings",
        headers=farmer2_headers,
        json={
            "provider_id": provider["id"],
            "order_id": order_id,
            "pickup_location": "Farm",
            "drop_location": "Market",
            "distance_km": 40,
            "weight_kg": 100,
        },
    )
    assert forbidden.status_code == 403
    first = create_transport_booking(client, farmer_headers, provider["id"], order_id=order_id, weight_kg=100)
    duplicate = client.post(
        "/api/transport/bookings",
        headers=farmer_headers,
        json={
            "provider_id": provider["id"],
            "order_id": order_id,
            "pickup_location": "Farm",
            "drop_location": "Market",
            "distance_km": 40,
            "weight_kg": 100,
        },
    )
    assert duplicate.status_code == 409
    action(client, farmer_headers, first["id"], "cancel")


def test_transport_access_isolation_and_admin_access(client, transport_headers, farmer_headers, farmer2_headers, admin_headers):
    storage_headers = auth_headers(client, "storage@harvestai.demo")
    provider = client.get("/api/transport/provider/profile", headers=transport_headers).json()
    booking = create_transport_booking(client, farmer_headers, provider["id"])
    assert client.get(f"/api/transport/bookings/{booking['id']}", headers=farmer2_headers).status_code == 403
    assert client.get(f"/api/transport/bookings/{booking['id']}").status_code == 401
    assert client.get("/api/transport/bookings", headers=storage_headers).status_code == 403
    assert action(client, farmer_headers, booking["id"], "accept").status_code == 403
    admin_view = client.get(f"/api/transport/bookings/{booking['id']}", headers=admin_headers)
    assert admin_view.status_code == 200
    admin_action = action(client, admin_headers, booking["id"], "reject", note="Admin safety review")
    assert admin_action.status_code == 200, admin_action.text


def test_transport_automatic_vehicle_check_requires_available_capacity(client, farmer_headers):
    small_headers, small_provider = register_transport_provider(client, "auto-availability", small=True)
    small_vehicle = client.get("/api/transport/provider/vehicles", headers=small_headers).json()["items"][0]
    large_vehicle = create_vehicle(client, small_headers, capacity_kg=5000)
    payload = {
        "provider_id": small_provider["id"],
        "pickup_location": "Pytest Farm, Thanjavur",
        "drop_location": "Pytest Market, Chennai",
        "distance_km": 80,
        "weight_kg": 500,
    }

    # The 5000 kg truck is capable but unavailable; the 100 kg van is
    # available but too small. Neither satisfies both conditions.
    client.patch(
        f"/api/transport/provider/vehicles/{large_vehicle['id']}",
        headers=small_headers,
        json={"is_available": False},
    )
    rejected = client.post("/api/transport/bookings", headers=farmer_headers, json=payload)
    assert rejected.status_code == 400, rejected.text
    assert "no available vehicle with capacity" in rejected.json()["detail"]

    # Once the capable truck is available again the automatic check succeeds.
    client.patch(
        f"/api/transport/provider/vehicles/{large_vehicle['id']}",
        headers=small_headers,
        json={"is_available": True},
    )
    accepted = client.post("/api/transport/bookings", headers=farmer_headers, json=payload)
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["status"] == "requested"
    assert accepted.json()["vehicle_id"] is None
    assert small_vehicle["capacity_kg"] == 100


def test_transport_vehicle_ownership_and_tracking_isolation(
    client, transport_headers, farmer_headers, farmer2_headers
):
    provider = client.get("/api/transport/provider/profile", headers=transport_headers).json()
    owner_vehicle = create_vehicle(client, transport_headers)
    other_headers, other_provider = register_transport_provider(client, "other-transport")
    other_vehicle = client.get("/api/transport/provider/vehicles", headers=other_headers).json()["items"][0]

    other_patch = client.patch(
        f"/api/transport/provider/vehicles/{owner_vehicle['id']}",
        headers=other_headers,
        json={"driver_name": "Intruder"},
    )
    assert other_patch.status_code == 403, other_patch.text
    other_delete = client.delete(f"/api/transport/provider/vehicles/{owner_vehicle['id']}", headers=other_headers)
    assert other_delete.status_code == 403, other_delete.text

    cross_provider_booking = client.post(
        "/api/transport/bookings",
        headers=farmer_headers,
        json={
            "provider_id": provider["id"],
            "vehicle_id": other_vehicle["id"],
            "pickup_location": "Pytest Farm, Thanjavur",
            "drop_location": "Pytest Market, Chennai",
            "distance_km": 40,
            "weight_kg": 500,
        },
    )
    assert cross_provider_booking.status_code == 400, cross_provider_booking.text
    assert "another transport provider" in cross_provider_booking.json()["detail"]

    booking = create_transport_booking(client, farmer_headers, provider["id"], weight_kg=500)
    accepted = action(client, transport_headers, booking["id"], "accept")
    assert accepted.status_code == 200, accepted.text
    cross_assign = action(client, transport_headers, booking["id"], "assign_vehicle", vehicle_id=other_vehicle["id"])
    assert cross_assign.status_code == 400, cross_assign.text
    assert "another transport provider" in cross_assign.json()["detail"]

    tracking_url = f"/api/transport/bookings/{booking['id']}/tracking"
    assert client.get(tracking_url, headers=farmer2_headers).status_code == 403
    assert client.get(tracking_url, headers=other_headers).status_code == 403
    assert client.get(tracking_url).status_code == 401
    assert client.get(tracking_url, headers=farmer_headers).status_code == 200
    assert other_provider["company_name"] == "Pytest Logistics"
