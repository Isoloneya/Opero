import os
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.audit_log import AuditLog
from app.models.inventory import InventoryBalance, StockMovement
from app.models.product import Product
from app.models.request import Request, RequestItem, RequestStatus, RequestType
from app.models.user import User, UserRole
from app.models.warehouse import Warehouse
from app.services.request_service import RequestService


def test_concurrent_completion_issues_stock_once():
    url = os.environ.get("TEST_POSTGRES_URL")
    if not url:
        pytest.skip("TEST_POSTGRES_URL is required for PostgreSQL concurrency test")
    admin_engine = create_engine(url)
    assert admin_engine.dialect.name == "postgresql"
    schema = "test_requests_" + uuid4().hex
    with admin_engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(
        url,
        connect_args={"options": f"-csearch_path={schema}"},
        isolation_level="READ COMMITTED",
    )
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            user = User(full_name="Tester", email="test@example.com",
                        password_hash="unused", role=UserRole.ADMIN)
            warehouse = Warehouse(name="Test warehouse")
            product = Product(sku="TEST", name="Product", unit="pcs")
            session.add_all([user, warehouse, product])
            session.flush()
            request = Request(
                request_number="RQ-CONCURRENCY", type=RequestType.ISSUE,
                status=RequestStatus.APPROVED, warehouse_id=warehouse.id,
                requested_by=user.id, reason="Concurrency test",
            )
            session.add(request)
            session.flush()
            session.add_all([
                RequestItem(request_id=request.id, product_id=product.id, quantity=3),
                InventoryBalance(warehouse_id=warehouse.id, product_id=product.id,
                                 quantity=20),
            ])
            request_id, user_id = request.id, user.id
            session.commit()

        tag = "request_race_" + uuid4().hex

        def complete():
            with Session(engine) as session:
                session.execute(text("SET LOCAL statement_timeout = '15000'"))
                session.execute(text("SELECT set_config('application_name', :tag, true)"),
                                {"tag": tag})
                try:
                    result = RequestService().complete_issue_request(
                        session, request_id, user_id,
                    )
                    return result.status
                except ValueError as error:
                    session.rollback()
                    return str(error)

        with ThreadPoolExecutor(max_workers=2) as pool:
            with Session(engine) as blocker:
                blocker.scalar(select(Request).where(Request.id == request_id).with_for_update())
                futures = [pool.submit(complete) for _ in range(2)]
                try:
                    deadline = time.monotonic() + 10
                    blocked = 0
                    while time.monotonic() < deadline:
                        with engine.connect() as observer:
                            blocked = observer.scalar(text(
                                "SELECT count(*) FROM pg_stat_activity "
                                "WHERE application_name = :tag "
                                "AND cardinality(pg_blocking_pids(pid)) > 0"
                            ), {"tag": tag})
                        if blocked == 2:
                            break
                        time.sleep(0.05)
                    assert blocked == 2, "Both transactions must overlap while blocked"
                finally:
                    blocker.rollback()
            results = [future.result(timeout=20) for future in futures]

        assert results.count(RequestStatus.COMPLETED) == 1
        assert results.count("Виконати можна лише погоджену заявку") == 1
        with Session(engine) as session:
            assert session.get(Request, request_id).status == RequestStatus.COMPLETED
            assert session.scalar(select(InventoryBalance.quantity)) == 17
            assert session.scalar(select(func.count()).select_from(StockMovement)) == 1
            assert session.scalar(select(func.count()).select_from(AuditLog).where(
                AuditLog.action == "request_completed",
            )) == 1
    finally:
        engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin_engine.dispose()
