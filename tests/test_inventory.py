"""
Automated tests. Run with:  pytest

Each test gets a fresh in-memory database, so tests never touch your real data.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def setup_store_and_product(client, reorder_level=5):
    store = client.post("/api/v1/stores", json={"name": "Test Store", "city": "Delhi"}).json()
    product = client.post("/api/v1/products", json={
        "sku": "TEST-1", "name": "Test Item", "category": "Test", "price": 10,
        "reorder_level": reorder_level,
    }).json()
    return store["id"], product["id"]


def test_receive_then_sell(client):
    s, p = setup_store_and_product(client)
    r = client.post("/api/v1/inventory/receive", json={"store_id": s, "product_id": p, "quantity": 20})
    assert r.status_code == 201 and r.json()["quantity_after"] == 20

    r = client.post("/api/v1/inventory/sell", json={"store_id": s, "product_id": p, "quantity": 8})
    assert r.json()["quantity_after"] == 12


def test_cannot_sell_more_than_stock(client):
    s, p = setup_store_and_product(client)
    client.post("/api/v1/inventory/receive", json={"store_id": s, "product_id": p, "quantity": 3})
    r = client.post("/api/v1/inventory/sell", json={"store_id": s, "product_id": p, "quantity": 5})
    assert r.status_code == 400
    assert "Not enough stock" in r.json()["detail"]


def test_duplicate_sku_rejected(client):
    setup_store_and_product(client)
    r = client.post("/api/v1/products", json={
        "sku": "TEST-1", "name": "Dup", "category": "Test", "price": 1,
    })
    assert r.status_code == 409


def test_transfer_is_all_or_nothing(client):
    s1, p = setup_store_and_product(client)
    s2 = client.post("/api/v1/stores", json={"name": "Second", "city": "Delhi"}).json()["id"]
    client.post("/api/v1/inventory/receive", json={"store_id": s1, "product_id": p, "quantity": 10})

    # Too many: nothing should change in either store.
    r = client.post("/api/v1/inventory/transfer",
                    json={"from_store_id": s1, "to_store_id": s2, "product_id": p, "quantity": 50})
    assert r.status_code == 400
    stock = {row["store_id"]: row["quantity"] for row in client.get("/api/v1/inventory").json()}
    assert stock.get(s1) == 10 and stock.get(s2, 0) == 0

    r = client.post("/api/v1/inventory/transfer",
                    json={"from_store_id": s1, "to_store_id": s2, "product_id": p, "quantity": 4})
    assert r.status_code == 201
    stock = {row["store_id"]: row["quantity"] for row in client.get("/api/v1/inventory").json()}
    assert stock == {s1: 6, s2: 4}


def test_low_stock_alert_and_audit_trail(client):
    s, p = setup_store_and_product(client, reorder_level=5)
    client.post("/api/v1/inventory/receive", json={"store_id": s, "product_id": p, "quantity": 10})
    client.post("/api/v1/inventory/adjust",
                json={"store_id": s, "product_id": p, "quantity_change": -6, "note": "Damaged"})

    low = client.get("/api/v1/inventory", params={"low_only": True}).json()
    assert len(low) == 1 and low[0]["quantity"] == 4

    moves = client.get("/api/v1/inventory/movements").json()
    assert [m["type"] for m in moves] == ["ADJUSTMENT", "RECEIVE"]

    summary = client.get("/api/v1/inventory/summary").json()
    assert summary["low_stock_count"] == 1 and summary["inventory_value"] == 40.0
