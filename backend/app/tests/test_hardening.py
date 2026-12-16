import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings, get_settings
from app.core.rate_limit import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories.inventory_repository import InventoryRepository
from app.repositories.user_repository import UserRepository

API = "/api/v1"


def _user(session, email, role=UserRole.EMPLOYEE, active=True):
    user = User(full_name="Test User", email=email, password_hash=hash_password("password123"), role=role, is_active=active)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _headers(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.fixture
def throttling(monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def warehouse_and_product(client: TestClient, admin_headers):
    warehouse = client.post(f"{API}/warehouses", json={"name": "Головний склад"}, headers=admin_headers).json()
    product = client.post(f"{API}/products", json={"sku": "sku-1", "name": "Цвяхи", "unit": "кг"}, headers=admin_headers).json()
    return warehouse["id"], product["id"]


def _audit_actions(client, admin_headers):
    items = client.get(f"{API}/audit-logs", headers=admin_headers).json()["items"]
    return [item["action"] for item in items]


# ---------- passwords ----------
def test_passwords_longer_than_72_bytes_still_work(client, database_session):
    long_password = "p" * 100
    response = client.post(f"{API}/auth/register", json={"full_name": "Long Pass", "email": "long@example.com", "password": long_password})
    assert response.status_code == 201
    assert client.post(f"{API}/auth/login", json={"email": "long@example.com", "password": long_password}).status_code == 200


def test_verify_password_does_not_raise_on_a_broken_hash():
    assert verify_password("whatever", "not-a-bcrypt-hash") is False


# ---------- login / register ----------
def test_unknown_email_gets_the_same_error_as_a_wrong_password(client, database_session):
    _user(database_session, "real@example.com")
    unknown = client.post(f"{API}/auth/login", json={"email": "ghost@example.com", "password": "whatever123"})
    wrong = client.post(f"{API}/auth/login", json={"email": "real@example.com", "password": "whatever123"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


def test_register_rate_limit_ignores_client_supplied_forwarded_for(client, throttling):
    # Клієнт підставляє довільний перший елемент X-Forwarded-For; справжню адресу дописує проксі останньою.
    def register(index):
        return client.post(
            f"{API}/auth/register",
            json={"full_name": "Spoofer", "email": f"spoof{index}@example.com", "password": "password123"},
            headers={"X-Forwarded-For": f"203.0.113.{index}, 198.51.100.7"},
        )

    for index in range(10):
        assert register(index).status_code == 201
    assert register(10).status_code == 429


def test_login_is_rate_limited_per_email(client, database_session, throttling):
    _user(database_session, "victim@example.com")
    for _ in range(10):
        assert client.post(f"{API}/auth/login", json={"email": "victim@example.com", "password": "wrong-password"}).status_code == 401
    response = client.post(f"{API}/auth/login", json={"email": "victim@example.com", "password": "password123"})
    assert response.status_code == 429


def test_register_is_rate_limited_per_ip(client, throttling):
    codes = [
        client.post(f"{API}/auth/register", json={"full_name": "User", "email": f"user{i}@example.com", "password": "password123"}).status_code
        for i in range(12)
    ]
    assert codes[:10] == [201] * 10
    assert codes[10:] == [429, 429]


def test_whitespace_only_names_and_texts_are_rejected(client, admin_headers, warehouse_and_product):
    warehouse_id, product_id = warehouse_and_product
    assert client.post(f"{API}/auth/register", json={"full_name": "   ", "email": "a@example.com", "password": "password123"}).status_code == 422
    assert client.post(f"{API}/warehouses", json={"name": "   "}, headers=admin_headers).status_code == 422
    assert client.post(f"{API}/products", json={"sku": " ", "name": "Товар", "unit": "шт"}, headers=admin_headers).status_code == 422
    request_body = {"type": "issue", "warehouse_id": warehouse_id, "reason": "   ", "items": [{"product_id": product_id, "quantity": 1}]}
    assert client.post(f"{API}/requests", json=request_body, headers=admin_headers).status_code == 422


def test_secret_key_from_the_example_file_is_rejected():
    with pytest.raises(ValidationError):
        Settings(secret_key="replace-with-a-long-random-secret")
    with pytest.raises(ValidationError):
        Settings(secret_key="   ")


# ---------- users ----------
def test_admin_cannot_change_own_role_but_can_change_others(client, database_session, admin_user, admin_headers):
    other = _user(database_session, "worker@example.com")
    assert client.patch(f"{API}/users/{admin_user.id}", json={"role": "employee"}, headers=admin_headers).status_code == 400
    response = client.patch(f"{API}/users/{other.id}", json={"role": "manager"}, headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["role"] == "manager"


def test_user_changes_are_written_to_the_audit_log(client, database_session, admin_headers):
    created = client.post(
        f"{API}/users",
        json={"full_name": "New Keeper", "email": "keeper@example.com", "password": "password123", "role": "warehouse_keeper"},
        headers=admin_headers,
    )
    assert created.status_code == 201
    user_id = created.json()["id"]
    client.patch(f"{API}/users/{user_id}", json={"is_active": False}, headers=admin_headers)
    assert client.delete(f"{API}/users/{user_id}", headers=admin_headers).status_code == 204

    actions = _audit_actions(client, admin_headers)
    assert {"user_created", "user_updated", "user_deleted"} <= set(actions)


def test_deleting_a_user_with_history_returns_409_instead_of_500(client, database_session, admin_headers, monkeypatch):
    user = _user(database_session, "busy@example.com", active=False)

    def fail(self, session, target):
        raise IntegrityError("DELETE", {}, Exception("foreign key"))

    monkeypatch.setattr(UserRepository, "delete", fail)
    response = client.delete(f"{API}/users/{user.id}", headers=admin_headers)
    assert response.status_code == 409
    assert database_session.get(User, user.id) is not None


# ---------- quantities ----------
@pytest.mark.parametrize("quantity", ["1.2345", "10000000000", "0", "-1"])
def test_stock_movement_quantity_must_fit_the_database_column(client, admin_headers, warehouse_and_product, quantity):
    warehouse_id, product_id = warehouse_and_product
    body = {"warehouse_id": warehouse_id, "product_id": product_id, "type": "receipt", "quantity": quantity}
    assert client.post(f"{API}/stock-movements", json=body, headers=admin_headers).status_code == 422


def test_request_item_quantity_is_validated_too(client, admin_headers, warehouse_and_product):
    warehouse_id, product_id = warehouse_and_product
    body = {"type": "issue", "warehouse_id": warehouse_id, "reason": "Потрібно", "items": [{"product_id": product_id, "quantity": "0.0001"}]}
    assert client.post(f"{API}/requests", json=body, headers=admin_headers).status_code == 422


def test_first_receipt_race_does_not_return_500(client, database_session, admin_headers, warehouse_and_product, monkeypatch):
    warehouse_id, product_id = warehouse_and_product
    body = {"warehouse_id": warehouse_id, "product_id": product_id, "type": "receipt", "quantity": "5"}
    assert client.post(f"{API}/stock-movements", json=body, headers=admin_headers).status_code == 201

    # Імітуємо гонку: другий запит ще не бачить залишок, який уже створив перший.
    real_get_balance = InventoryRepository.get_balance
    calls = {"count": 0}

    def stale_first_read(self, session, wh, prod):
        calls["count"] += 1
        return None if calls["count"] == 1 else real_get_balance(self, session, wh, prod)

    monkeypatch.setattr(InventoryRepository, "get_balance", stale_first_read)
    assert client.post(f"{API}/stock-movements", json=body, headers=admin_headers).status_code == 201

    balance = client.get(f"{API}/inventory-balances", params={"warehouse_id": warehouse_id}, headers=admin_headers).json()
    assert len(balance) == 1
    assert float(balance[0]["quantity"]) == 10.0


# ---------- requests / tasks ----------
def test_rejecting_requires_a_real_comment_and_blank_approval_comment_is_dropped(client, admin_headers, warehouse_and_product):
    warehouse_id, product_id = warehouse_and_product
    body = {"type": "issue", "warehouse_id": warehouse_id, "reason": "Для ремонту", "items": [{"product_id": product_id, "quantity": 1}]}
    first = client.post(f"{API}/requests", json=body, headers=admin_headers).json()
    second = client.post(f"{API}/requests", json=body, headers=admin_headers).json()

    assert client.patch(f"{API}/requests/{first['id']}/decision", json={"status": "rejected", "decision_comment": "   "}, headers=admin_headers).status_code == 400
    approved = client.patch(f"{API}/requests/{second['id']}/decision", json={"status": "approved", "decision_comment": "   "}, headers=admin_headers)
    assert approved.status_code == 200
    assert approved.json()["decision_comment"] is None


def test_task_cannot_reference_a_missing_request(client, admin_user, admin_headers):
    body = {"title": "Перевірити склад", "assigned_to": admin_user.id, "request_id": 9999}
    response = client.post(f"{API}/tasks", json=body, headers=admin_headers)
    assert response.status_code == 400


# ---------- search ----------
def test_product_search_treats_percent_literally(client, admin_headers):
    client.post(f"{API}/products", json={"sku": "A-1", "name": "Знижка 50%", "unit": "шт"}, headers=admin_headers)
    client.post(f"{API}/products", json={"sku": "B-2", "name": "Звичайний", "unit": "шт"}, headers=admin_headers)
    page = client.get(f"{API}/products", params={"search": "%"}, headers=admin_headers).json()
    assert page["total"] == 1
    assert page["items"][0]["name"] == "Знижка 50%"
