import streamlit as st
import httpx
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from streamlit_app.api_config import sidebar_api_url
except ImportError:
    from api_config import sidebar_api_url

st.set_page_config(page_title="Marketplace | Harvesta", page_icon=str(Path(__file__).parents[2] / "harvesta_icon.png"), layout="wide")

css_path = Path(__file__).parents[1] / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)
if st.session_state.get("dark_mode", False):
    st.markdown('<style>.stApp{background:#102319!important;color:#edf5ee!important}.stApp h1,.stApp h2,.stApp h3,.stApp p{color:#edf5ee!important}[data-testid="stSidebar"]{background:#13291b!important}.market-card{background:#193424!important;border-color:#294936!important}</style>', unsafe_allow_html=True)

API_URL = sidebar_api_url()

if "token" not in st.session_state:
    st.session_state.token = None
if "cart" not in st.session_state:
    st.session_state.cart = []


def headers():
    if st.session_state.token:
        return {"Authorization": f"Bearer {st.session_state.token}"}
    return {}


st.markdown("## Marketplace")
st.caption("Ugandan produce and brands only")

# Filters
col_f1, col_f2, col_f3 = st.columns(3)
with col_f1:
    category = st.selectbox("Category", ["All", "crop", "livestock", "processed", "other"])
with col_f2:
    search = st.text_input("Search products")
with col_f3:
    st.write("")  # spacer
    if st.button("Refresh"):
        st.rerun()

# Fetch products
params = {"status": "available", "limit": 50}
if category != "All":
    params["category"] = category
if search:
    params["search"] = search

try:
    r = httpx.get(f"{API_URL}/products/", params=params, timeout=10)
    products = r.json() if r.status_code == 200 else []
except Exception as e:
    st.error(f"Could not load products: {e}")
    products = []

if not products:
    st.info("No products available right now. Farmers can add produce from the Farm page.")
else:
    # Display in grid
    cols = st.columns(2)
    for idx, p in enumerate(products):
        with cols[idx % 2]:
            with st.container():
                st.markdown('<div class="market-card">', unsafe_allow_html=True)
                if p.get("image_url"):
                    st.image(p["image_url"], use_column_width=True)
                st.markdown(
                    f'<div class="market-card-body">'
                    f'<span class="status-pill">{p["category"].title()}</span>'
                    f'<h3>{p["name"]}</h3>'
                    f'<div class="price">UGX {p["price_per_unit"]:,.0f} / {p["unit"]}</div>'
                    f'<p>{p["quantity"]:,.0f} {p["unit"]} available</p>',
                    unsafe_allow_html=True,
                )
                st.caption(
                    f"{p.get('farmer_name') or 'Local farmer'} · "
                    f"{p.get('farmer_location') or 'Uganda'}"
                )
                if p.get("description"):
                    st.caption(p["description"][:80])

                qty = st.number_input(
                    "Qty", min_value=0.5, max_value=float(p["quantity"]),
                    value=1.0, step=0.5, key=f"qty_{p['id']}"
                )
                if st.button("Add to Cart", key=f"add_{p['id']}", use_container_width=True):
                    st.session_state.cart.append({
                        "product_id": p["id"],
                        "name": p["name"],
                        "quantity": qty,
                        "unit_price": p["price_per_unit"],
                        "unit": p["unit"],
                    })
                    st.success(f"Added {qty} {p['unit']} of {p['name']}")
                st.markdown('</div></div>', unsafe_allow_html=True)

st.divider()
st.subheader("Your Cart")

if not st.session_state.cart:
    st.write("Cart is empty.")
else:
    total = 0
    for item in st.session_state.cart:
        sub = item["quantity"] * item["unit_price"]
        total += sub
        st.write(f"- {item['name']}: {item['quantity']} {item['unit']} × UGX {item['unit_price']:,.0f} = **UGX {sub:,.0f}**")

    st.markdown(f"### Total: **UGX {total:,.0f}**")

    address = st.text_input("Delivery Address", placeholder="e.g. Nakawa, Kampala, Uganda")
    coords_col1, coords_col2 = st.columns(2)
    with coords_col1:
        latitude_text = st.text_input("Delivery latitude (optional)", placeholder="0.3476")
    with coords_col2:
        longitude_text = st.text_input("Delivery longitude (optional)", placeholder="32.5825")
    delivery_latitude = None
    delivery_longitude = None
    if latitude_text.strip() or longitude_text.strip():
        try:
            delivery_latitude = float(latitude_text)
            delivery_longitude = float(longitude_text)
            if not (-90 <= delivery_latitude <= 90 and -180 <= delivery_longitude <= 180):
                raise ValueError
        except ValueError:
            st.error("Enter a valid latitude and longitude, or leave both blank.")
            delivery_latitude = None
            delivery_longitude = None
    notes = st.text_area("Notes (optional)")
    payment_method_labels = {
        "Cash on Delivery": "cash_on_delivery",
        "Harvesta Wallet": "wallet",
        "MTN / Airtel Mobile Money": "mobile_money",
        "Visa / Mastercard": "card",
        "PayPal": "paypal",
    }
    payment_method = st.selectbox(
        "Payment method",
        list(payment_method_labels),
        key="checkout_payment_method",
    )
    payment_reference = None
    if payment_method in {
        "MTN / Airtel Mobile Money",
        "Visa / Mastercard",
        "PayPal",
    }:
        payment_reference = st.text_input(
            "Provider transaction reference (optional)",
            key="checkout_payment_reference",
        )
        st.caption(
            "External payments are not charged by Harvesta yet. They remain pending "
            "until an administrator manually verifies the payment."
        )

    order_quote = None
    if st.session_state.token and st.session_state.get("user", {}).get("role") == "buyer":
        try:
            quote_response = httpx.post(
                f"{API_URL}/orders/quote",
                json={
                    "items": [
                        {"product_id": item["product_id"], "quantity": item["quantity"]}
                        for item in st.session_state.cart
                    ]
                },
                headers=headers(),
                timeout=10,
            )
            if quote_response.status_code == 200:
                order_quote = quote_response.json()
                st.subheader("Fee & tax breakdown (UGX)")
                st.dataframe(
                    [
                        {"Item": "Produce and delivery base amount", "UGX": order_quote["base_amount_ugx"]},
                        {"Item": "Estimated Harvesta service fee (deducted from farmer proceeds)", "UGX": order_quote["service_fee_ugx"]},
                        {"Item": "Estimated VAT on service fee", "UGX": order_quote["vat_ugx"]},
                        {"Item": "Estimated transaction levy", "UGX": order_quote["withdrawal_levy_ugx"]},
                        {"Item": "Total payable by buyer", "UGX": order_quote["total_payable_ugx"]},
                        {"Item": "Estimated net farmer proceeds (before delivery)", "UGX": order_quote["net_amount_ugx"]},
                    ],
                    hide_index=True,
                    use_container_width=True,
                )
                st.caption(order_quote["tax_note"])
            else:
                st.error(quote_response.json().get("detail", "Could not calculate checkout fees."))
        except httpx.HTTPError as exc:
            st.error(f"Could not calculate checkout fees: {exc}")

        if payment_method == "Harvesta Wallet":
            try:
                wallet_response = httpx.get(
                    f"{API_URL}/wallet/",
                    headers=headers(),
                    timeout=10,
                )
                if wallet_response.status_code == 200:
                    balance = wallet_response.json()["balance_ugx"]
                    st.caption(f"Available wallet balance: UGX {balance:,.0f}")
            except httpx.HTTPError as exc:
                st.error(f"Could not load wallet balance: {exc}")
    else:
        st.info("Sign in with a Buyer account to view the final checkout breakdown.")

    col_c1, col_c2 = st.columns(2)
    with col_c1:
        if st.button("Clear Cart"):
            st.session_state.cart = []
            st.rerun()
    with col_c2:
        if st.button("Place Order", type="primary"):
            if not st.session_state.token:
                st.error("Please log in first (use the Home page sidebar).")
            elif st.session_state.get("user", {}).get("role") != "buyer":
                st.error("Only buyer accounts can place orders.")
            elif not address:
                st.error("Please enter a delivery address.")
            elif (latitude_text.strip() or longitude_text.strip()) and (
                delivery_latitude is None or delivery_longitude is None
            ):
                st.error("Enter both delivery coordinates, or leave both blank.")
            elif order_quote is None:
                st.error("Checkout fees must be confirmed before placing this order.")
            else:
                payload = {
                    "items": [{"product_id": i["product_id"], "quantity": i["quantity"]} for i in st.session_state.cart],
                    "delivery_address": address,
                    "delivery_latitude": delivery_latitude,
                    "delivery_longitude": delivery_longitude,
                    "notes": notes or None,
                    "payment_method": payment_method_labels[payment_method],
                    "payment_reference": payment_reference or None,
                }
                try:
                    r = httpx.post(
                        f"{API_URL}/orders/",
                        json=payload,
                        headers=headers(),
                        timeout=15,
                    )
                    if r.status_code in (200, 201):
                        st.success(f"Order placed successfully! Order ID: {r.json()['id']}")
                        st.session_state.cart = []
                        st.balloons()
                    else:
                        st.error(r.json().get("detail", "Order failed"))
                except Exception as e:
                    st.error(f"Error: {e}")
