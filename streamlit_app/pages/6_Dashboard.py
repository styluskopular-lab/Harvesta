from pathlib import Path
import sys
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
import httpx
import streamlit as st

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from streamlit_app.api_config import sidebar_api_url
    from streamlit_app.ui_helpers import (
        apply_shared_styles,
        render_digger_loader,
        render_notification_center,
    )
except ImportError:
    from api_config import sidebar_api_url
    from ui_helpers import (
        apply_shared_styles,
        render_digger_loader,
        render_notification_center,
    )

st.set_page_config(
    page_title="Dashboard | Harvesta",
    page_icon=str(Path(__file__).parents[2] / "harvesta_icon.png"),
    layout="wide",
)

apply_shared_styles()

user = st.session_state.get("user")
if not st.session_state.get("authenticated") or not user:
    st.warning("Please sign in or create an account first.")
    if st.button("Go to sign in"):
        st.switch_page("Home.py")
    st.stop()
if not st.session_state.get("rules_accepted", False):
    st.error("General Rules, Uganda PDPO Privacy Policy & UNFFE/NARO/MAAIF/MTIC Guidelines acceptance is required.")
    if st.button("Review and accept rules"):
        st.switch_page("pages/8_Privacy.py")
    st.stop()

st.title("Dashboard")
st.success(f"Welcome, {user['full_name']}")

API_URL = sidebar_api_url()
headers = {"Authorization": f"Bearer {st.session_state.token}"}
render_notification_center(API_URL, headers)

def fetch_json(path):
    response = httpx.get(f"{API_URL}{path}", headers=headers, timeout=6)
    response.raise_for_status()
    return response.json()


request_paths = {
    "farms": "/farms/me",
    "plots": "/farm-records/crop-plots",
    "livestock": "/farm-records/livestock",
    "orders": "/orders/",
    "wallet": "/wallet/",
    "review": "/reviews/prompt",
}
overview_started = perf_counter()
loading = st.empty()
with loading.container():
    render_digger_loader()

overview_data = {}
overview_errors = {}
with ThreadPoolExecutor(max_workers=len(request_paths)) as executor:
    requests = {
        name: executor.submit(fetch_json, path)
        for name, path in request_paths.items()
    }
    for name, request in requests.items():
        try:
            overview_data[name] = request.result()
        except (httpx.HTTPError, ValueError) as exc:
            overview_errors[name] = exc
loading.empty()
overview_seconds = perf_counter() - overview_started

for name, error in overview_errors.items():
    st.warning(f"Could not load {name.replace('_', ' ')}: {type(error).__name__}.")

farm_count = len(overview_data.get("farms", [])) if "farms" in overview_data else "Unavailable"
plot_count = len(overview_data.get("plots", [])) if "plots" in overview_data else "Unavailable"
livestock_count = (
    len(overview_data.get("livestock", []))
    if "livestock" in overview_data
    else "Unavailable"
)
order_count = len(overview_data.get("orders", [])) if "orders" in overview_data else "Unavailable"
wallet_data = overview_data.get("wallet", {})
wallet_balance = wallet_data.get("balance_ugx") if "wallet" in overview_data else None
review_status = overview_data.get("review", {})
st.caption(
    f"Farm overview loaded in {overview_seconds:.2f} seconds "
    f"({len(request_paths)} requests in parallel)."
)

c1, c2, c3 = st.columns(3)
with c1:
    st.metric("Account", user["role"].replace("_", " ").title())
with c2:
    st.metric("Location", user.get("location_name") or "Not set")
with c3:
    st.metric("Phone", user.get("phone") or "Not set")

d1, d2, d3, d4, d5 = st.columns(5)
d1.metric("Farms", farm_count)
d2.metric("Crop plots", plot_count)
d3.metric("Livestock", livestock_count)
d4.metric("Orders", order_count)
d5.metric(
    "Wallet balance",
    f"UGX {wallet_balance:,.0f}" if wallet_balance is not None else "Unavailable",
)

if review_status.get("eligible"):
    st.info("You have been using Harvesta for one week. Please rate your experience.")
    rating = st.select_slider("Rate Harvesta (1–5)", options=[1, 2, 3, 4, 5], value=5)
    comments = st.text_area("Optional feedback", key="dashboard_review_comments")
    if st.button("Submit app rating", type="primary"):
        try:
            review_submit = httpx.post(
                f"{API_URL}/reviews/",
                json={"rating": rating, "comments": comments or None},
                headers=headers,
                timeout=10,
            )
            if review_submit.status_code == 201:
                st.success("Thank you for rating Harvesta.")
                st.rerun()
            st.error(review_submit.json().get("detail", "Could not submit rating."))
        except httpx.HTTPError as exc:
            st.error(f"Could not submit rating: {exc}")

st.markdown("### Quick actions")
a1, a2, a3, a4 = st.columns(4)
with a1:
    if st.button("Browse Marketplace", use_container_width=True):
        st.switch_page("pages/1_Marketplace.py")
with a2:
    if st.button("View orders", use_container_width=True):
        st.switch_page("pages/3_Orders_and_Deliveries.py")
with a3:
    if st.button("Check weather", use_container_width=True):
        st.switch_page("pages/4_Farm_Weather.py")
with a4:
    if st.button("Wallet & settings", use_container_width=True):
        st.switch_page("pages/7_Account_Settings.py")

st.page_link(
    "pages/7_Account_Settings.py",
    label="Rate Harvesta or share feedback",
)

st.markdown("---")
st.caption("\u00a9 2026 Harvesta. All rights reserved.")
