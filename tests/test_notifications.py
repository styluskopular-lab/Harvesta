from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from app import main
from app.core.database import Base, get_db
from app.core.security import create_access_token
from app.models.notification import NotificationLog
from app.models.user import User


def test_notification_feed_is_private_and_returns_recent_order_events(
    tmp_path, monkeypatch
):
    engine = create_engine(
        URL.create("sqlite", database=str(tmp_path / "notification-feed.sqlite"))
    )
    test_sessions = sessionmaker(autoflush=False, autocommit=False, bind=engine)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", test_sessions)
    monkeypatch.setattr(main.settings, "SEED_DEMO_DATA", False)

    def override_get_db():
        db = test_sessions()
        try:
            yield db
        finally:
            db.close()

    Base.metadata.create_all(bind=engine)
    main.app.dependency_overrides[get_db] = override_get_db

    try:
        with test_sessions() as db:
            buyer = User(
                email="feed-buyer@example.test",
                full_name="Feed Buyer",
                role="buyer",
                hashed_password="not-a-real-password",
            )
            other_buyer = User(
                email="other-buyer@example.test",
                full_name="Other Buyer",
                role="buyer",
                hashed_password="not-a-real-password",
            )
            db.add_all([buyer, other_buyer])
            db.commit()
            db.refresh(buyer)
            db.refresh(other_buyer)
            created_at = datetime.now(timezone.utc)
            db.add_all(
                [
                    NotificationLog(
                        user_id=buyer.id,
                        channel="email",
                        event_type="order_created",
                        recipient=buyer.email,
                        subject="Order received",
                        message="Order #1 was placed.",
                        provider="email_unconfigured",
                        status="recorded",
                        created_at=created_at - timedelta(minutes=2),
                    ),
                    NotificationLog(
                        user_id=buyer.id,
                        channel="sms",
                        event_type="delivery_status",
                        recipient="",
                        subject="Delivery update",
                        message="Order #1 is now in transit.",
                        provider="no_recipient",
                        status="failed",
                        created_at=created_at,
                    ),
                    NotificationLog(
                        user_id=buyer.id,
                        channel="email",
                        event_type="delivery_status",
                        recipient=buyer.email,
                        subject="Delivery update",
                        message="Order #1 is now in transit.",
                        provider="email_unconfigured",
                        status="recorded",
                        created_at=created_at - timedelta(seconds=1),
                    ),
                    NotificationLog(
                        user_id=buyer.id,
                        channel="email",
                        event_type="wallet_deposit",
                        recipient=buyer.email,
                        subject="Wallet update",
                        message="A wallet event is not an order update.",
                        provider="email_unconfigured",
                        status="recorded",
                        created_at=created_at,
                    ),
                    NotificationLog(
                        user_id=other_buyer.id,
                        channel="email",
                        event_type="order_created",
                        recipient=other_buyer.email,
                        subject="Private order",
                        message="This update belongs to another account.",
                        provider="email_unconfigured",
                        status="recorded",
                        created_at=created_at,
                    ),
                ]
            )
            db.commit()
            token = create_access_token(
                data={"sub": str(buyer.id), "role": buyer.role}
            )

        with TestClient(main.app) as client:
            assert client.get("/api/v1/notifications/").status_code == 401
            response = client.get(
                "/api/v1/notifications/?limit=1",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.status_code == 200
            assert [item["event_type"] for item in response.json()] == [
                "delivery_status"
            ]

            all_notifications = client.get(
                "/api/v1/notifications/?limit=50",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert all_notifications.status_code == 200
            assert {item["event_type"] for item in all_notifications.json()} == {
                "order_created",
                "delivery_status",
            }
            assert len(all_notifications.json()) == 2
    finally:
        main.app.dependency_overrides.clear()
        engine.dispose()
