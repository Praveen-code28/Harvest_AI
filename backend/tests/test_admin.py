"""Authorization and database-backed metrics for the admin overview."""
from app.core.roles import RoleName


def test_admin_overview_requires_admin_role(client, farmer_headers, wholesaler_headers):
    assert client.get("/api/admin/overview").status_code == 401
    assert client.get("/api/admin/overview", headers=farmer_headers).status_code == 403
    assert client.get("/api/admin/overview", headers=wholesaler_headers).status_code == 403


def test_admin_overview_reports_database_counts(client, admin_headers):
    response = client.get("/api/admin/overview", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["demo_data_enabled"] is True

    counts = body["counts"]
    # Seeded database has 11 demo accounts, 12 reference crops etc.; assert
    # database-derived lower bounds rather than brittle exact counts because
    # other tests create records during the session.
    assert counts["users"] >= 11
    assert counts["listings"] >= 12
    assert counts["demo_listings"] >= 12
    assert counts["price_records"] >= 5000
    assert counts["synthetic_price_records"] == counts["price_records"]
    assert counts["storage_facilities"] >= 1
    assert counts["transport_providers"] >= 1
    assert counts["orders"] >= counts["demo_orders"]
    assert isinstance(counts["completed_order_value"], (int, float))

    # Recent activity is read from the database and includes demo labels.
    assert body["recent_listings"]
    assert any(item["is_demo"] for item in body["recent_listings"])
    assert body["recent_audit"]
    assert any(entry["action"] == "seed_demo_data" for entry in body["recent_audit"])

    # Password hashes must never be serialized.
    assert "password_hash" not in response.text


def test_admin_overview_reflects_new_listing_and_audit(client, admin_headers, farmer_headers):
    before = client.get("/api/admin/overview", headers=admin_headers).json()["counts"]["listings"]
    crop = client.get("/api/catalog/crops").json()
    crop_items = crop["items"] if isinstance(crop, dict) and "items" in crop else crop
    tomato = next(c for c in crop_items if c["name"] == "Tomato")
    created = client.post(
        "/api/listings",
        headers=farmer_headers,
        json={
            "crop_id": tomato["id"],
            "title": "Admin metric verification lot",
            "quantity_available": 25,
            "unit": "kg",
            "quality_grade": "A",
            "expected_price": 20,
            "min_order_quantity": 5,
        },
    )
    assert created.status_code == 201, created.text
    after_body = client.get("/api/admin/overview", headers=admin_headers).json()
    assert after_body["counts"]["listings"] == before + 1
    assert any(entry["action"] == "listing_created" for entry in after_body["recent_audit"])
    assert RoleName.ADMIN.value == "admin"
