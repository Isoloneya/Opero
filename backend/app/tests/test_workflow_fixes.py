from sqlalchemy import select

from app.core.security import create_access_token, hash_password
from app.models.inventory import InventoryBalance
from app.models.product import Product
from app.models.user import User, UserRole
from app.models.warehouse import Warehouse


def make_user(session, role):
    user = User(
        full_name=f"Test {role.value}",
        email=f"{role.value}@example.com",
        password_hash=hash_password("password123"),
        role=role,
        is_active=True,
    )
    session.add(user)
    session.commit()
    return user, {"Authorization": f"Bearer {create_access_token(user.id)}"}


def test_directory_is_available_without_emails(client, database_session):
    for role in (UserRole.MANAGER, UserRole.WAREHOUSE_KEEPER, UserRole.EMPLOYEE):
        _, headers = make_user(database_session, role)
        response = client.get("/api/v1/users/directory", headers=headers)
        assert response.status_code == 200
        assert "email" not in response.json()[0]


def test_purchase_is_completed_and_own_request_is_not_approved(client, database_session, admin_headers):
    _, manager = make_user(database_session, UserRole.MANAGER)
    warehouse = Warehouse(name="Main", location="Kyiv", is_active=True)
    product = Product(name="Paper", sku="P-1", unit="pcs", is_active=True)
    database_session.add_all([warehouse, product])
    database_session.commit()
    body = {
        "type": "purchase",
        "warehouse_id": warehouse.id,
        "reason": "Need paper",
        "items": [{"product_id": product.id, "quantity": 5}],
    }
    request_id = client.post("/api/v1/requests", json=body, headers=manager).json()["id"]
    decision = f"/api/v1/requests/{request_id}/decision"
    assert client.patch(decision, json={"status": "approved"}, headers=manager).status_code == 400
    assert client.patch(decision, json={"status": "approved"}, headers=admin_headers).status_code == 200
    completed = client.post(f"/api/v1/requests/{request_id}/complete", headers=admin_headers)
    assert completed.json()["status"] == "completed"
    balance = database_session.scalar(select(InventoryBalance))
    database_session.refresh(balance)
    assert balance.quantity == 5
