"""Fresh and legacy SQLite migration-path tests (no production DB required)."""
import sqlite3

from sqlalchemy import create_engine, inspect, text

from app.db.migrations import BASELINE_REVISION, migrate_database, upgrade_database


def test_fresh_database_initializes_with_alembic(tmp_path):
    path = tmp_path / "fresh.db"
    url = f"sqlite:///{path.as_posix()}"
    migrate_database(url)
    engine = create_engine(url)
    try:
        tables = set(inspect(engine).get_table_names())
        assert {"users", "produce_listings", "storage_provider_profiles", "transport_booking_events", "vehicles"} <= tables
        assert "supported_produce_types" in {column["name"] for column in inspect(engine).get_columns("vehicles")}
        with engine.connect() as connection:
            version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert version != BASELINE_REVISION
    finally:
        engine.dispose()


def test_existing_legacy_sqlite_is_stamped_and_upgraded_without_data_loss(tmp_path):
    path = tmp_path / "legacy.db"
    url = f"sqlite:///{path.as_posix()}"
    # Build the exact pre-sprint baseline, then remove its version table to
    # reproduce a database created by the old create_all startup path.
    upgrade_database(url, BASELINE_REVISION)
    raw = sqlite3.connect(path)
    try:
        raw.execute("DROP TABLE alembic_version")
        raw.execute("INSERT INTO roles (name, label, description) VALUES ('farmer', 'Farmer', 'Test role')")
        raw.execute(
            "INSERT INTO users (email, phone, full_name, password_hash, role_id, is_active, is_verified, preferred_language, avatar_url, created_at, updated_at) "
            "VALUES ('legacy@example.com', '', 'Legacy Farmer', 'not-a-real-hash', 1, 1, 0, 'en', '', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
        raw.execute(
            "INSERT INTO transport_providers (user_id, company_name, service_areas, base_rate_per_km, min_charge, is_active, is_verified, is_demo, created_at, updated_at) "
            "VALUES (1, 'Legacy Logistics', '[]', 18, 500, 1, 0, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
        raw.execute(
            "INSERT INTO vehicles (provider_id, registration_number, vehicle_type, capacity_kg, refrigerated, is_available, driver_name, driver_phone, created_at, updated_at) "
            "VALUES (1, 'LEGACY 01', 'truck', 1000, 0, 1, '', '', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
        raw.commit()
    finally:
        raw.close()

    migrate_database(url)
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            assert connection.execute(text("SELECT full_name FROM users WHERE email='legacy@example.com'")).scalar_one() == "Legacy Farmer"
            assert connection.execute(text("SELECT registration_number FROM vehicles WHERE provider_id=1")).scalar_one() == "LEGACY 01"
            version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert version != BASELINE_REVISION
        assert "supported_produce_types" in {column["name"] for column in inspect(engine).get_columns("vehicles")}
        assert {"storage_provider_profiles", "transport_booking_events"} <= set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
