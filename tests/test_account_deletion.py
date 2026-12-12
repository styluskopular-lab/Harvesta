from datetime import date

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from app.api.v1.auth import delete_my_account
from app.core.database import Base
from app.models.delivery import Delivery
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.user import User


def test_delete_account_anonymises_user_and_preserves_order_history(tmp_path):
    database_url = URL.create(
        "sqlite",
        database=str(tmp_path / "account-deletion.sqlite"),
    )
    engine = create_engine(database_url)
    Base.metadata.create_all(bind=engine)
    test_sessions = sessionmaker(autoflush=False, autocommit=False, bind=engine)

    try:
        with test_sessions() as db:
            buyer = User(
                email="buyer@example.com",
                full_name="Buyer Name",
                phone="+256700000001",
                hashed_password="original-password-hash",
                nin="CM123456789012",
                date_of_birth=date(1990, 1, 1),
                latitude=0.31,
                longitude=32.58,
                location_name="Buyer Location",
                district="Kampala",
                subcounty="Central",
                village="Nakawa",
                next_of_kin_name="Next of Kin",
                next_of_kin_contact="+256700000002",
                notification_preference="sms",
                privacy_consent=True,
                primary_farm_enterprise="Crops",
                farm_size_acres=2.5,
                dfa_cooperative_id="COOP-123",
                driving_permit_number="PERMIT-123",
                driving_permit_class="B",
                vehicle_type="van",
                vehicle_plate="UAB 123X",
                goods_insurance_status="insured",
                role="buyer",
            )
            farmer = User(
                email="farmer@example.com",
                full_name="Farmer Name",
                hashed_password="farmer-password-hash",
                role="farmer",
            )
            db.add_all([buyer, farmer])
            db.flush()

            product = Product(
                farmer_id=farmer.id,
                name="Maize",
                quantity=10,
                price_per_unit=100,
            )
            db.add(product)
            db.flush()

            order = Order(
                buyer_id=buyer.id,
                total_amount=100,
                delivery_address="Buyer Address",
                notes="Leave at the gate",
            )
            db.add(order)
            db.flush()
            order_item = OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=1,
                unit_price=100,
                subtotal=100,
            )
            delivery = Delivery(order_id=order.id)
            db.add_all([order_item, delivery])
            db.commit()

            buyer_id = buyer.id
            order_id = order.id
            order_item_id = order_item.id
            delivery_id = delivery.id

            result = delete_my_account(db=db, current_user=buyer)

            anonymised = db.get(User, buyer_id)
            assert result["detail"] == "Account anonymised and deactivated"
            assert anonymised is not None
            assert anonymised.email == f"deleted-{buyer_id}@deleted.invalid"
            assert anonymised.full_name == "Deleted User"
            assert anonymised.phone is None
            assert anonymised.hashed_password != "original-password-hash"
            assert anonymised.latitude is None
            assert anonymised.longitude is None
            assert anonymised.location_name is None
            assert anonymised.nin is None
            assert anonymised.date_of_birth is None
            assert anonymised.district is None
            assert anonymised.subcounty is None
            assert anonymised.village is None
            assert anonymised.next_of_kin_name is None
            assert anonymised.next_of_kin_contact is None
            assert anonymised.notification_preference == "email"
            assert anonymised.privacy_consent is False
            assert anonymised.primary_farm_enterprise is None
            assert anonymised.farm_size_acres is None
            assert anonymised.dfa_cooperative_id is None
            assert anonymised.driving_permit_number is None
            assert anonymised.driving_permit_class is None
            assert anonymised.vehicle_type is None
            assert anonymised.vehicle_plate is None
            assert anonymised.goods_insurance_status is None
            assert anonymised.is_active is False
            assert db.get(Order, order_id) is not None
            assert db.get(OrderItem, order_item_id) is not None
            assert db.get(Delivery, delivery_id) is not None
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
