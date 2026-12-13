from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import main
from app.core.database import Base, get_db
from app.core.schema_updates import ensure_workflow_schema
from app.core.security import create_access_token
from app.models.order import Order
from app.models.user import User
from app.models.notification import NotificationLog
from app.models.wallet import WalletTransaction
from app.services.marketplace_seed import seed_marketplace_if_empty
from sqlalchemy import inspect
from PIL import Image
import io


def test_registration_nin_rules_and_profile_picture_with_optional_village(
    monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    profile_picture_dir = tmp_path / "static" / "profile_pictures"
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    test_sessions = sessionmaker(autoflush=False, autocommit=False, bind=engine)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", test_sessions)

    def override_get_db():
        db = test_sessions()
        try:
            yield db
        finally:
            db.close()

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    main.app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(main.settings, "SEED_DEMO_DATA", False)

    try:
        with TestClient(main.app) as client:
            buyer = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "newbuyer@gmail.com",
                    "full_name": "New Buyer",
                    "phone": "+256700111222",
                    "password": "buyer123",
                    "role": "buyer",
                    "date_of_birth": "2000-01-01",
                    "district": "Kampala",
                    "subcounty": "   ",
                    "village": "   ",
                    "nin": "   ",
                    "privacy_consent": True,
                },
            )
            assert buyer.status_code == 201
            assert buyer.json()["nin"] is None
            assert buyer.json()["village"] is None
            assert buyer.json()["subcounty"] is None
            assert "next_of_kin_name" not in buyer.json()

            farmer = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "newfarmer@gmail.com",
                    "full_name": "New Farmer",
                    "phone": "   ",
                    "password": "farmer123",
                    "role": "farmer",
                    "date_of_birth": "2000-01-01",
                    "district": "Mukono",
                    "village": "",
                    "privacy_consent": True,
                    "primary_farm_enterprise": "Crops",
                },
            )
            assert farmer.status_code == 201
            assert farmer.json()["nin"] is None
            assert farmer.json()["phone"] is None
            assert farmer.json()["village"] is None

            driver_payload = {
                "email": "newdriver@gmail.com",
                "full_name": "New Driver",
                "password": "driver123",
                "role": "driver",
                "date_of_birth": "2000-01-01",
                "district": "Kampala",
                "driving_permit_number": "UG-DL-0001",
                "driving_permit_class": "B",
                "vehicle_type": "Pickup",
                "vehicle_plate": "UAA 123A",
                "goods_insurance_status": "active",
                "privacy_consent": True,
            }
            missing_driver_nin = client.post(
                "/api/v1/auth/register", json=driver_payload
            )
            assert missing_driver_nin.status_code == 400
            assert missing_driver_nin.json()["detail"] == "NIN is required for drivers"

            driver_payload["nin"] = "CM123456789012"
            driver = client.post("/api/v1/auth/register", json=driver_payload)
            assert driver.status_code == 201
            assert driver.json()["nin"] == "CM123456789012"

            token = buyer.json()["access_token"]
            image_bytes = io.BytesIO()
            Image.new("RGB", (2, 2), "green").save(image_bytes, format="PNG")
            profile = client.post(
                "/api/v1/auth/me/profile-picture",
                headers={"Authorization": f"Bearer {token}"},
                files={
                    "file": (
                        "avatar.png",
                        image_bytes.getvalue(),
                        "image/png",
                    )
                },
            )
            assert profile.status_code == 200
            oversized_profile = client.post(
                "/api/v1/auth/me/profile-picture",
                headers={"Authorization": f"Bearer {token}"},
                files={
                    "file": (
                        "oversized.png",
                        b"x" * (2 * 1024 * 1024 + 1),
                        "image/png",
                    )
                },
            )
            assert oversized_profile.status_code == 400
            assert oversized_profile.json()["detail"] == (
                "Profile picture must be 2 MB or smaller"
            )
    finally:
        main.app.dependency_overrides.clear()
        if profile_picture_dir.exists():
            for uploaded_file in profile_picture_dir.iterdir():
                if uploaded_file.is_file():
                    uploaded_file.unlink()
            profile_picture_dir.rmdir()
    assert not profile_picture_dir.exists()


def test_farmer_listing_buyer_order_and_incoming_order(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    test_sessions = sessionmaker(autoflush=False, autocommit=False, bind=engine)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", test_sessions)

    def override_get_db():
        db = test_sessions()
        try:
            yield db
        finally:
            db.close()

    Base.metadata.drop_all(bind=engine)
    main.app.dependency_overrides[get_db] = override_get_db

    try:
        monkeypatch.setattr(main.settings, "SEED_DEMO_DATA", False)
        with TestClient(main.app) as client:
            marketplace = client.get("/api/v1/products/")
            assert marketplace.status_code == 200
            assert marketplace.json() == []

        monkeypatch.setattr(main.settings, "SEED_DEMO_DATA", True)
        with TestClient(main.app) as client:
            marketplace = client.get("/api/v1/products/")
            assert marketplace.status_code == 200
            seeded_listings = marketplace.json()
            assert len(seeded_listings) == 5
            assert {item["farmer_location"] for item in seeded_listings} >= {
                "Kampala, Uganda",
                "Masaka, Uganda",
                "Mbale, Uganda",
                "Mbarara, Uganda",
            }

            with test_sessions() as db:
                assert seed_marketplace_if_empty(db) == 0

            farmer_registration = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "workflow.farmer@gmail.com",
                    "full_name": "Workflow Farmer",
                    "role": "farmer",
                    "password": "farmer-pass",
                    "privacy_consent": True,
                    "nin": "CM123456789012",
                    "date_of_birth": "1988-04-12",
                    "district": "Wakiso",
                    "village": "Nansana",
                    "primary_farm_enterprise": "Crops",
                },
            )
            assert farmer_registration.status_code == 201, farmer_registration.text
            farmer_token = farmer_registration.json()["access_token"]
            farmer_headers = {"Authorization": f"Bearer {farmer_token}"}

            product = client.post(
                "/api/v1/products/",
                headers=farmer_headers,
                json={
                    "name": "Maize",
                    "category": "crop",
                    "quantity": 100,
                    "unit": "kg",
                    "price_per_unit": 2500,
                    "status": "available",
                },
            )
            assert product.status_code == 201, product.text
            listed_product = product.json()
            assert listed_product["farmer_location"] == "Wakiso"
            assert listed_product["price_per_unit"] == 2500

            farmer_products = client.get(
                "/api/v1/products/farmer/me",
                headers=farmer_headers,
            )
            assert farmer_products.status_code == 200
            assert any(item["id"] == listed_product["id"] for item in farmer_products.json())

            buyer_registration = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "workflow.buyer@gmail.com",
                    "full_name": "Workflow Buyer",
                    "role": "buyer",
                    "password": "buyer-pass",
                    "privacy_consent": True,
                    "nin": "CF123456789012",
                    "date_of_birth": "1992-08-03",
                    "district": "Kampala",
                    "village": "Nakawa",
                },
            )
            assert buyer_registration.status_code == 201, buyer_registration.text
            buyer_headers = {
                "Authorization": f"Bearer {buyer_registration.json()['access_token']}"
            }

            order = client.post(
                "/api/v1/orders/",
                headers=buyer_headers,
                json={
                    "items": [{"product_id": listed_product["id"], "quantity": 3}],
                    "delivery_address": "Nakawa, Kampala, Uganda",
                    "payment_method": "mobile_money",
                    "payment_reference": "MTN-UG-ORDER-12",
                },
            )
            assert order.status_code == 201, order.text
            order_data = order.json()
            assert order_data["total_amount"] == 7500
            assert order_data["items"][0]["product_name"] == "Maize"
            assert order_data["items"][0]["unit"] == "kg"
            assert order_data["payment_method"] == "mobile_money"
            assert order_data["payment_status"] == "pending"
            assert order_data["payment_reference"] == "MTN-UG-ORDER-12"
            assert order_data["delivery"]["status"] == "open"
            assert order_data["delivery"]["estimated_fee_ugx"] == 5000

            driver_registration = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "workflow.driver@gmail.com",
                    "full_name": "Workflow Driver",
                    "role": "driver",
                    "password": "driver-pass",
                    "privacy_consent": True,
                    "nin": "CM987654321098",
                    "date_of_birth": "1985-06-08",
                    "district": "Kampala",
                    "village": "Nakasero",
                    "driving_permit_number": "UG-DL-0001",
                    "driving_permit_class": "B",
                    "vehicle_type": "Pickup",
                    "vehicle_plate": "UAA 123A",
                    "goods_insurance_status": "active",
                },
            )
            assert driver_registration.status_code == 201, driver_registration.text
            driver_headers = {
                "Authorization": f"Bearer {driver_registration.json()['access_token']}"
            }

            open_deliveries = client.get(
                "/api/v1/deliveries/open",
                headers=driver_headers,
            )
            assert open_deliveries.status_code == 200
            delivery = next(
                item
                for item in open_deliveries.json()
                if item["order_id"] == order_data["id"]
            )
            assert delivery["pickup_district"] == "Wakiso"
            assert delivery["delivery_district"] == "Kampala"
            assert delivery["items"] == [
                {
                    "product_name": "Maize",
                    "quantity": 3,
                    "unit": "kg",
                    "pickup_district": "Wakiso",
                }
            ]
            assert delivery["estimated_fee_ugx"] == 5000

            accepted = client.post(
                f"/api/v1/deliveries/{delivery['id']}/accept",
                headers=driver_headers,
            )
            assert accepted.status_code == 200, accepted.text
            assert accepted.json()["status"] == "accepted"
            assert accepted.json()["driver_name"] == "Workflow Driver"
            assert accepted.json()["driver_id"] == driver_registration.json()["id"]
            cannot_accept_twice = client.post(
                f"/api/v1/deliveries/{delivery['id']}/accept",
                headers=driver_headers,
            )
            assert cannot_accept_twice.status_code == 409
            driver_order_update = client.patch(
                f"/api/v1/orders/{order_data['id']}",
                headers=driver_headers,
                json={"status": "delivered", "notes": "Driver delivery note"},
            )
            assert driver_order_update.status_code == 403

            cannot_skip_status = client.patch(
                f"/api/v1/deliveries/{delivery['id']}",
                headers=driver_headers,
                json={"status": "in_transit"},
            )
            assert cannot_skip_status.status_code == 409

            for next_status in ("picked_up", "in_transit", "delivered"):
                updated_delivery = client.patch(
                    f"/api/v1/deliveries/{delivery['id']}",
                    headers=driver_headers,
                    json={"status": next_status},
                )
                assert updated_delivery.status_code == 200, updated_delivery.text
                assert updated_delivery.json()["status"] == next_status

            buyer_orders = client.get("/api/v1/orders/", headers=buyer_headers)
            assert buyer_orders.status_code == 200
            assert [item["id"] for item in buyer_orders.json()] == [order_data["id"]]
            assert buyer_orders.json()[0]["status"] == "delivered"
            assert buyer_orders.json()[0]["notes"] is None
            assert buyer_orders.json()[0]["delivery"]["status"] == "delivered"
            assert buyer_orders.json()[0]["delivery"]["driver_name"] == "Workflow Driver"

            farmer_orders = client.get("/api/v1/orders/", headers=farmer_headers)
            assert farmer_orders.status_code == 200
            assert farmer_orders.json()[0]["delivery"]["status"] == "delivered"
            assert farmer_orders.json()[0]["delivery"]["driver_name"] == "Workflow Driver"

            incoming_orders = client.get(
                "/api/v1/orders/incoming",
                headers=farmer_headers,
            )
            assert incoming_orders.status_code == 200
            assert incoming_orders.json()[0]["items"] == [
                {
                    "product_id": listed_product["id"],
                    "product_name": "Maize",
                    "quantity": 3,
                    "unit": "kg",
                    "unit_price": 2500,
                    "subtotal": 7500,
                }
            ]
            assert incoming_orders.json()[0]["payment_status"] == "pending"
            assert incoming_orders.json()[0]["delivery"]["status"] == "delivered"

            for headers_for_role in (buyer_headers, farmer_headers, driver_headers):
                visible_deliveries = client.get(
                    "/api/v1/deliveries/",
                    headers=headers_for_role,
                )
                assert visible_deliveries.status_code == 200
                assert any(
                    item["id"] == delivery["id"]
                    and item["status"] == "delivered"
                    and item["driver_name"] == "Workflow Driver"
                    for item in visible_deliveries.json()
                )

            shop_manager_registration = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "workflow.manager@gmail.com",
                    "full_name": "Workflow Manager",
                    "role": "shop_manager",
                    "password": "manager-pass",
                    "privacy_consent": True,
                    "nin": "CF987654321098",
                    "date_of_birth": "1980-02-20",
                    "district": "Kampala",
                    "village": "Central",
                },
            )
            assert shop_manager_registration.status_code == 400
            with test_sessions() as db:
                manager = User(
                    email="workflow.manager@gmail.com",
                    full_name="Workflow Manager",
                    role="shop_manager",
                    hashed_password="manager-pass",
                )
                db.add(manager)
                db.commit()
                db.refresh(manager)
                manager_headers = {
                    "Authorization": f"Bearer "
                    f"{create_access_token(data={'sub': str(manager.id), 'role': 'shop_manager'})}"
                }
                admin = User(
                    email="workflow.admin@gmail.com",
                    full_name="Workflow Admin",
                    role="admin",
                    hashed_password="admin-pass",
                )
                db.add(admin)
                db.commit()
                db.refresh(admin)
                admin_headers = {
                    "Authorization": f"Bearer "
                    f"{create_access_token(data={'sub': str(admin.id), 'role': 'admin'})}"
                }

            manager_order_update = client.patch(
                f"/api/v1/orders/{order_data['id']}",
                headers=manager_headers,
                json={"status": "confirmed"},
            )
            assert manager_order_update.status_code == 200, manager_order_update.text
            assert manager_order_update.json()["status"] == "confirmed"
            admin_order_update = client.patch(
                f"/api/v1/orders/{order_data['id']}",
                headers=admin_headers,
                json={"notes": "Updated by admin"},
            )
            assert admin_order_update.status_code == 200, admin_order_update.text
            assert admin_order_update.json()["notes"] == "Updated by admin"

            buyer_cannot_confirm_payment = client.patch(
                f"/api/v1/orders/{order_data['id']}/payment",
                headers=buyer_headers,
                json={},
            )
            assert buyer_cannot_confirm_payment.status_code == 403
            confirmed_payment = client.patch(
                f"/api/v1/orders/{order_data['id']}/payment",
                headers=manager_headers,
                json={},
            )
            assert confirmed_payment.status_code == 200, confirmed_payment.text
            assert confirmed_payment.json()["payment_status"] == "paid"
            assert confirmed_payment.json()["payment_reference"] == "MTN-UG-ORDER-12"

            remaining_product = client.get(
                f"/api/v1/products/{listed_product['id']}"
            )
            assert remaining_product.json()["quantity"] == 97

            farmer_cannot_order = client.post(
                "/api/v1/orders/",
                headers=farmer_headers,
                json={
                    "items": [{"product_id": listed_product["id"], "quantity": 1}],
                    "delivery_address": "Kampala, Uganda",
                },
            )
            assert farmer_cannot_order.status_code == 403
    finally:
        main.app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_ensure_workflow_schema_adds_missing_columns_idempotently():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY)")
            connection.exec_driver_sql("CREATE TABLE orders (id INTEGER PRIMARY KEY)")
            connection.exec_driver_sql(
                "CREATE TABLE deliveries (id INTEGER PRIMARY KEY, order_id INTEGER)"
            )

        ensure_workflow_schema(engine)
        ensure_workflow_schema(engine)

        inspector = inspect(engine)
        assert {
            "payment_method",
            "payment_status",
            "payment_reference",
        } <= {column["name"] for column in inspector.get_columns("orders")}
        assert {
            "driver_id",
            "estimated_fee_ugx",
        } <= {column["name"] for column in inspector.get_columns("deliveries")}
        assert "notification_preference" in {
            column["name"] for column in inspector.get_columns("users")
        }
    finally:
        engine.dispose()


def test_wallet_fees_reviews_and_recorded_notifications(monkeypatch):
    for key in (
        "SMTP_HOST",
        "SMTP_USER",
        "SMTP_PASS",
        "AT_USERNAME",
        "AT_API_KEY",
        "AFRICASTALKING_USERNAME",
        "AFRICASTALKING_API_KEY",
        "TWILIO_ACCOUNT_SID",
        "TWILIO_AUTH_TOKEN",
        "TWILIO_FROM_NUMBER",
    ):
        monkeypatch.setenv(key, "")

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    test_sessions = sessionmaker(autoflush=False, autocommit=False, bind=engine)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", test_sessions)

    def override_get_db():
        db = test_sessions()
        try:
            yield db
        finally:
            db.close()

    Base.metadata.drop_all(bind=engine)
    main.app.dependency_overrides[get_db] = override_get_db

    def register(client, *, email, role, nin, **extra):
        body = {
            "email": email,
            "full_name": role.title() + " User",
            "phone": {
                "farmer": "+256700000001",
                "buyer": "+256700000002",
                "driver": "+256700000003",
            }[role],
            "role": role,
            "password": "workflow-pass",
            "privacy_consent": True,
            "nin": nin,
            "date_of_birth": "1988-04-12",
            "district": "Kampala",
            "village": "Nakawa",
            **extra,
        }
        response = client.post("/api/v1/auth/register", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    try:
        with TestClient(main.app) as client:
            farmer = register(
                client,
                email="wallet.farmer@gmail.com",
                role="farmer",
                nin="CM123456789012",
                primary_farm_enterprise="Crops",
            )
            buyer = register(
                client,
                email="wallet.buyer@gmail.com",
                role="buyer",
                nin="CF123456789012",
                notification_preference="both",
            )
            driver = register(
                client,
                email="wallet.driver@gmail.com",
                role="driver",
                nin="CM987654321098",
                driving_permit_number="UG-DL-0001",
                driving_permit_class="B",
                vehicle_type="Pickup",
                vehicle_plate="UAA 123A",
                goods_insurance_status="active",
            )
            farmer_headers = {"Authorization": f"Bearer {farmer['access_token']}"}
            buyer_headers = {"Authorization": f"Bearer {buyer['access_token']}"}
            driver_headers = {"Authorization": f"Bearer {driver['access_token']}"}

            with test_sessions() as db:
                admin = User(
                    email="wallet.admin@gmail.com",
                    full_name="Wallet Admin",
                    role="admin",
                    hashed_password="unused",
                )
                db.add(admin)
                db.commit()
                db.refresh(admin)
                admin_headers = {
                    "Authorization": f"Bearer "
                    f"{create_access_token(data={'sub': str(admin.id), 'role': 'admin'})}"
                }

            initial_review_status = client.get(
                "/api/v1/reviews/prompt", headers=buyer_headers
            )
            assert initial_review_status.status_code == 200
            assert initial_review_status.json()["eligible"] is False
            updated_preference = client.patch(
                "/api/v1/auth/me",
                headers=buyer_headers,
                json={"notification_preference": "sms"},
            )
            assert updated_preference.status_code == 200
            assert updated_preference.json()["notification_preference"] == "sms"
            updated_preference = client.patch(
                "/api/v1/auth/me",
                headers=buyer_headers,
                json={"notification_preference": "both"},
            )
            assert updated_preference.status_code == 200

            deposit = client.post(
                "/api/v1/wallet/deposits",
                headers=buyer_headers,
                json={
                    "amount_ugx": 100000,
                    "payment_method": "mobile_money",
                    "reference": "MTN-TEST-1",
                },
            )
            assert deposit.status_code == 201, deposit.text
            assert deposit.json()["status"] == "pending"
            assert client.get("/api/v1/wallet/", headers=buyer_headers).json()[
                "balance_ugx"
            ] == 0

            resolved_deposit = client.patch(
                f"/api/v1/wallet/admin/transactions/{deposit.json()['id']}",
                headers=admin_headers,
                json={"status": "completed", "reference": "VERIFIED-1"},
            )
            assert resolved_deposit.status_code == 200, resolved_deposit.text
            assert client.get("/api/v1/wallet/", headers=buyer_headers).json()[
                "balance_ugx"
            ] == 100000

            withdrawal_quote = client.post(
                "/api/v1/wallet/quote",
                headers=buyer_headers,
                json={"operation": "withdrawal", "amount_ugx": 10000},
            )
            assert withdrawal_quote.status_code == 200
            assert withdrawal_quote.json()["withdrawal_levy_ugx"] == 50
            withdrawal = client.post(
                "/api/v1/wallet/withdrawals",
                headers=buyer_headers,
                json={
                    "amount_ugx": 10000,
                    "destination": "+256700000001",
                },
            )
            assert withdrawal.status_code == 201, withdrawal.text
            assert client.get("/api/v1/wallet/", headers=buyer_headers).json()[
                "balance_ugx"
            ] == 89950

            product = client.post(
                "/api/v1/products/",
                headers=farmer_headers,
                json={
                    "name": "Matooke",
                    "category": "crop",
                    "quantity": 10,
                    "unit": "bunch",
                    "price_per_unit": 1000,
                    "status": "available",
                },
            )
            assert product.status_code == 201, product.text
            quote = client.post(
                "/api/v1/orders/quote",
                headers=buyer_headers,
                json={"items": [{"product_id": product.json()["id"], "quantity": 1}]},
            )
            assert quote.status_code == 200, quote.text
            assert quote.json()["service_fee_ugx"] == 50
            assert quote.json()["vat_ugx"] == 9
            assert quote.json()["total_payable_ugx"] == 6000
            assert quote.json()["tax_estimate"] is True

            order = client.post(
                "/api/v1/orders/",
                headers=buyer_headers,
                json={
                    "items": [{"product_id": product.json()["id"], "quantity": 1}],
                    "delivery_address": "Nakawa, Kampala, Uganda",
                    "payment_method": "wallet",
                },
            )
            assert order.status_code == 201, order.text
            assert order.json()["payment_status"] == "paid"
            assert client.get("/api/v1/wallet/", headers=buyer_headers).json()[
                "balance_ugx"
            ] == 83950

            delivery_id = order.json()["delivery"]["id"]
            accepted = client.post(
                f"/api/v1/deliveries/{delivery_id}/accept",
                headers=driver_headers,
            )
            assert accepted.status_code == 200, accepted.text
            for next_status in ("picked_up", "in_transit", "delivered"):
                updated = client.patch(
                    f"/api/v1/deliveries/{delivery_id}",
                    headers=driver_headers,
                    json={"status": next_status},
                )
                assert updated.status_code == 200, updated.text

            farmer_wallet = client.get("/api/v1/wallet/", headers=farmer_headers)
            assert farmer_wallet.status_code == 200
            assert farmer_wallet.json()["balance_ugx"] == 941
            driver_wallet = client.get("/api/v1/wallet/", headers=driver_headers)
            assert driver_wallet.json()["balance_ugx"] == 5000

            with test_sessions() as db:
                farmer_types = {
                    item.transaction_type
                    for item in db.query(WalletTransaction)
                    .filter(WalletTransaction.user_id == farmer["id"])
                    .all()
                }
                assert {"sale_earning", "service_fee", "tax_charge"} <= farmer_types
                buyer_created_notifications = db.query(NotificationLog).filter(
                    NotificationLog.user_id == buyer["id"],
                    NotificationLog.event_type == "order_created",
                    NotificationLog.status == "recorded",
                ).all()
                assert {item.channel for item in buyer_created_notifications} == {
                    "email",
                    "sms",
                }
                buyer_user = db.query(User).filter(User.id == buyer["id"]).first()
                buyer_user.created_at = datetime.now(timezone.utc) - timedelta(days=8)
                db.commit()

            eligible = client.get("/api/v1/reviews/prompt", headers=buyer_headers)
            assert eligible.status_code == 200
            assert eligible.json()["eligible"] is True
            review = client.post(
                "/api/v1/reviews/",
                headers=buyer_headers,
                json={"rating": 5, "comments": "Good local produce."},
            )
            assert review.status_code == 201, review.text
            assert review.json()["rating"] == 5
            duplicate_review = client.post(
                "/api/v1/reviews/",
                headers=buyer_headers,
                json={"rating": 4},
            )
            assert duplicate_review.status_code == 409
    finally:
        main.app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
