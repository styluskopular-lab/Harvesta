import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import httpx
import streamlit as st

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from streamlit_app.api_config import sidebar_api_url
    from streamlit_app.ui_helpers import apply_shared_styles, render_notification_center
except ImportError:
    from api_config import sidebar_api_url
    from ui_helpers import apply_shared_styles, render_notification_center

st.set_page_config(
    page_title="Orders & Deliveries | Harvesta",
    page_icon=str(Path(__file__).parents[2] / "harvesta_icon.png"),
    layout="wide",
)

apply_shared_styles()

API_URL = sidebar_api_url()

if not st.session_state.get("token"):
    st.warning("Please log in first from the Home page.")
    st.stop()


def headers():
    return {"Authorization": f"Bearer {st.session_state.token}"}


def fetch_response(path, request_headers=None):
    try:
        return httpx.get(
            f"{API_URL}{path}",
            headers=request_headers,
            timeout=10,
        ), None
    except httpx.HTTPError as exc:
        return None, exc


render_notification_center(API_URL, headers())

user = st.session_state.get("user") or {}
role = user.get("role")

request_specs = {
    "orders": ("/orders/", headers()),
    "deliveries": ("/deliveries/", headers()),
    "vans": ("/deliveries/vans", None),
}
if role == "farmer":
    request_specs["incoming_orders"] = ("/orders/incoming", headers())
elif role == "driver":
    request_specs["open_deliveries"] = ("/deliveries/open", headers())

with ThreadPoolExecutor(max_workers=len(request_specs)) as executor:
    request_futures = {
        name: executor.submit(fetch_response, path, request_headers)
        for name, (path, request_headers) in request_specs.items()
    }
    request_results = {
        name: future.result() for name, future in request_futures.items()
    }


def response_error(response, fallback):
    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = None
    return detail or fallback


def render_delivery_summary(delivery):
    if not delivery:
        st.info("Delivery matching is pending.")
        return
    status_text = delivery.get("status", "open").replace("_", " ").title()
    fee = delivery.get("estimated_fee_ugx", 5000)
    st.write(f"**Delivery:** {status_text} · Estimated fee: UGX {fee:,.0f}")
    driver_name = delivery.get("driver_name")
    if driver_name:
        driver_phone = delivery.get("driver_phone")
        contact = f" ({driver_phone})" if driver_phone else ""
        st.write(f"**Driver:** {driver_name}{contact}")
    else:
        st.write("**Driver:** Awaiting a driver")


def render_payment(order, widget_key=None, allow_confirmation=True):
    methods = {
        "wallet": "Harvesta Wallet",
        "cash_on_delivery": "Cash on Delivery",
        "mobile_money": "MTN / Airtel Mobile Money",
        "card": "Visa / Mastercard",
        "paypal": "PayPal",
    }
    method = methods.get(
        order.get("payment_method"), order.get("payment_method", "Unknown")
    )
    payment_status = order.get("payment_status", "pending")
    display_status = "Paid" if payment_status == "paid" else "Pending"
    st.write(f"**Payment:** {method} · {display_status} in UGX")
    if payment_status != "paid":
        if order.get("payment_method") == "cash_on_delivery":
            st.caption("Cash is due on delivery and remains pending until verified.")
        else:
            st.caption(
                "Provider payment is not automatically charged; an administrator "
                "must verify it before marking the order paid."
            )
    if order.get("payment_reference"):
        st.write(f"**Transaction reference:** {order['payment_reference']}")

    if (
        allow_confirmation
        and payment_status != "paid"
        and role in {"admin", "shop_manager"}
    ):
        if st.button(
            "Confirm payment received",
            key=widget_key or f"confirm_payment_order_{order['id']}",
        ):
            try:
                response = httpx.patch(
                    f"{API_URL}/orders/{order['id']}/payment",
                    json={},
                    headers=headers(),
                    timeout=10,
                )
                if response.status_code == 200:
                    st.success("Payment marked as paid.")
                    st.rerun()
                st.error(response_error(response, "Could not confirm payment."))
            except httpx.HTTPError as exc:
                st.error(f"Could not confirm payment: {exc}")


def render_driver_details(delivery):
    st.write(f"**Pickup district:** {delivery['pickup_district']}")
    st.write(f"**Delivery district:** {delivery['delivery_district']}")
    delivery_address = delivery.get("delivery_address")
    if delivery_address:
        st.write(f"**Delivery address:** {delivery_address}")
    latitude = delivery.get("delivery_latitude")
    longitude = delivery.get("delivery_longitude")
    if latitude is not None and longitude is not None:
        st.map(
            [{"lat": float(latitude), "lon": float(longitude)}],
            zoom=13,
            use_container_width=True,
        )
        st.link_button(
            "Open in Google Maps",
            f"https://www.google.com/maps?q={float(latitude)},{float(longitude)}",
            use_container_width=True,
        )
    st.write("**Produce:**")
    for item in delivery.get("items", []):
        st.write(
            f"- {item['product_name']}: {item['quantity']:g} {item['unit']} "
            f"(pickup: {item['pickup_district']})"
        )
    st.write(f"**Estimated delivery fee:** UGX {delivery['estimated_fee_ugx']:,.0f}")


st.title("Orders & Deliveries")

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["My Orders", "Incoming Orders", "Driver Board", "Deliveries", "Vans"]
)

with tab1:
    st.subheader("Orders")
    response, request_error = request_results["orders"]
    if request_error:
        st.error(f"Could not load orders: {request_error}")
        orders = []
    else:
        orders = response.json() if response.status_code == 200 else []
        if response.status_code != 200:
            st.error(response_error(response, "Could not load orders."))

    if not orders:
        st.info("No orders yet.")
    for order in orders:
        with st.expander(
            f"Order #{order['id']} – {order['status'].upper()} – "
            f"UGX {order['total_amount']:,.0f}"
        ):
            st.write(f"**Address:** {order['delivery_address']}")
            st.write(f"**Created:** {order['created_at'][:19]}")
            if order.get("notes"):
                st.write(f"**Notes:** {order['notes']}")
            render_payment(order)
            render_delivery_summary(order.get("delivery"))
            st.write("**Items:**")
            for item in order.get("items", []):
                product_name = item.get("product_name") or f"Product #{item['product_id']}"
                unit = item.get("unit") or "unit"
                st.write(
                    f"- {product_name}: {item['quantity']} {unit} × "
                    f"UGX {item['unit_price']:,.0f} = UGX {item['subtotal']:,.0f}"
                )

with tab2:
    if role != "farmer":
        st.info("Incoming produce orders are available to farmer accounts.")
    else:
        st.subheader("Orders for your produce")
        response, request_error = request_results["incoming_orders"]
        if request_error:
            st.error(f"Could not load incoming orders: {request_error}")
            incoming_orders = []
        else:
            incoming_orders = response.json() if response.status_code == 200 else []
            if response.status_code != 200:
                st.error(response_error(response, "Could not load incoming orders."))

        if not incoming_orders:
            st.info("No buyers have ordered your produce yet.")
        for order in incoming_orders:
            with st.expander(
                f"Order #{order['id']} · {order['status'].title()} · "
                f"UGX {order['total_amount']:,.0f}"
            ):
                st.write(f"**Delivery address:** {order['delivery_address']}")
                st.write(f"**Placed:** {order['created_at'][:19]}")
                render_payment(order)
                render_delivery_summary(order.get("delivery"))
                for item in order["items"]:
                    st.write(
                        f"- {item['product_name']}: {item['quantity']} {item['unit']} "
                        f"× UGX {item['unit_price']:,.0f} = UGX {item['subtotal']:,.0f}"
                    )

with tab3:
    if role != "driver":
        st.info("The open delivery board is available to driver accounts.")
    else:
        st.subheader("Open delivery jobs")
        response, request_error = request_results["open_deliveries"]
        if request_error:
            st.error(f"Could not load open deliveries: {request_error}")
            open_deliveries = []
        else:
            open_deliveries = response.json() if response.status_code == 200 else []
            if response.status_code != 200:
                st.error(response_error(response, "Could not load open deliveries."))

        if not open_deliveries:
            st.info("No open orders are awaiting transport.")
        for delivery in open_deliveries:
            with st.expander(
                f"Delivery #{delivery['id']} · Order #{delivery['order_id']} · "
                f"UGX {delivery['estimated_fee_ugx']:,.0f}"
            ):
                render_driver_details(delivery)
                if st.button(
                    "Accept Delivery",
                    key=f"accept_delivery_{delivery['id']}",
                    type="primary",
                ):
                    try:
                        response = httpx.post(
                            f"{API_URL}/deliveries/{delivery['id']}/accept",
                            headers=headers(),
                            timeout=10,
                        )
                        if response.status_code == 200:
                            st.success("Delivery accepted.")
                            st.rerun()
                        st.error(response_error(response, "Could not accept delivery."))
                    except httpx.HTTPError as exc:
                        st.error(f"Could not accept delivery: {exc}")

with tab4:
    st.subheader("Deliveries")
    response, request_error = request_results["deliveries"]
    if request_error:
        st.error(f"Could not load deliveries: {request_error}")
        deliveries = []
    else:
        deliveries = response.json() if response.status_code == 200 else []
        if response.status_code != 200:
            st.error(response_error(response, "Could not load deliveries."))

    next_status = {
        "accepted": ("picked_up", "Mark Picked Up"),
        "picked_up": ("in_transit", "Mark In Transit"),
        "in_transit": ("delivered", "Mark Delivered"),
    }
    if not deliveries:
        st.info("No deliveries found.")
    for delivery in deliveries:
        with st.expander(
            f"Delivery #{delivery['id']} · Order #{delivery['order_id']} · "
            f"{delivery['status'].replace('_', ' ').title()}"
        ):
            render_driver_details(delivery)
            render_payment(
                delivery,
                widget_key=f"confirm_payment_delivery_{delivery['id']}",
                allow_confirmation=False,
            )
            render_delivery_summary(delivery)
            if role == "driver" and delivery.get("driver_id") == user.get("id"):
                transition = next_status.get(delivery["status"])
                if transition and st.button(
                    transition[1],
                    key=f"advance_delivery_{delivery['id']}_{transition[0]}",
                ):
                    try:
                        response = httpx.patch(
                            f"{API_URL}/deliveries/{delivery['id']}",
                            json={"status": transition[0]},
                            headers=headers(),
                            timeout=10,
                        )
                        if response.status_code == 200:
                            st.success("Delivery status updated.")
                            st.rerun()
                        st.error(
                            response_error(
                                response,
                                "Could not update delivery status.",
                            )
                        )
                    except httpx.HTTPError as exc:
                        st.error(f"Could not update delivery status: {exc}")

with tab5:
    st.subheader("Harvesta Delivery Vans")
    response, request_error = request_results["vans"]
    if request_error:
        st.error(f"Could not load delivery vans: {request_error}")
        vans = []
    else:
        vans = response.json() if response.status_code == 200 else []
        if response.status_code != 200:
            st.error(response_error(response, "Could not load delivery vans."))

    if vans:
        for van in vans:
            st.write(
                f"**{van['plate_number']}** ({van['brand_name']}) – "
                f"Capacity: {van['capacity_kg']} kg – Status: `{van['status']}` – "
                f"Location: {van.get('current_location', '—')}"
            )
    else:
        st.info("No vans registered.")
