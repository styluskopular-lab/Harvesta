from pathlib import Path
import streamlit as st

try:
    from streamlit_app.ui_helpers import apply_shared_styles
except ImportError:
    from ui_helpers import apply_shared_styles

st.set_page_config(
    page_title="About & Terms | Harvesta",
    page_icon=str(Path(__file__).parents[2] / "harvesta_icon.png"),
    layout="wide",
)

apply_shared_styles()

st.title("About Harvesta")
st.warning("Draft, pending legal review")
st.write(
    "Harvesta connects buyers, farmers, drivers and shop managers for marketplace listings, "
    "orders, deliveries, farm records, weather forecasts, wallet records, notifications and veterinary bookings."
)

st.header("Terms")
st.caption("Draft, pending legal review")
st.write(
    "You must provide accurate account and transaction information and use the app only for lawful "
    "marketplace, farming, delivery, payment-record and support activities."
)

st.header("Privacy")
st.caption("Draft, pending legal review")
st.write(
    "Harvesta collects the account information you provide, including name, Gmail address, phone number, "
    "location, role, profile picture, NIN or date of birth where required for an applicable role, and consent. "
    "It also stores farm, crop, livestock, order, delivery, wallet and review records needed to operate the service."
)

st.header("Cookies")
st.caption("Draft, pending legal review")
st.write(
    "The app uses Streamlit session state and browser/session behaviour for signed-in screens and preferences. "
    "It does not set a separate advertising-cookie system in the application code."
)

st.header("Third-party services")
st.caption("Draft, pending legal review")
st.write(
    "The app uses Open-Meteo for weather forecasts. Email and SMS delivery may use configured SMTP, "
    "Africa's Talking or Twilio providers; if credentials are not configured, notifications remain recorded "
    "without being sent. Map, payment and social links operate only through features or links you choose."
)

st.header("Data retention")
st.caption("Draft, pending legal review")
st.write(
    "Data is retained while the account and related records are active. Account Settings provides a JSON "
    "and CSV export and account deletion/anonymisation controls. Some accounting or order history may be "
    "preserved where required to maintain transaction records."
)

st.header("Security")
st.caption("Draft, pending legal review")
st.write(
    "Passwords are hashed and access uses signed tokens. Users should keep credentials private and report "
    "suspected misuse. Hosting, database encryption, backups and TLS depend on the deployment configuration."
)

st.header("Prohibited behaviour")
st.caption("Draft, pending legal review")
st.write(
    "Do not access accounts without permission, submit fraudulent listings or transactions, evade safety controls, "
    "upload malware or infringing content, scrape the service, interfere with deliveries or misrepresent identity."
)

st.header("Age restriction")
st.caption("Draft, pending legal review")
st.write("Harvesta is for adults aged 18 years and older.")

st.header("Intellectual property")
st.caption("Draft, pending legal review")
st.write(
    "Harvesta branding and original platform content belong to Harvesta or its licensors. Users retain rights "
    "to original content they submit and grant Harvesta the permissions needed to store and display it."
)

st.header("Applicable law")
st.caption("Draft, pending legal review")
st.write("These terms are governed by the laws of Uganda.")

st.header("Disputes")
st.caption("Draft, pending legal review")
st.write(
    "Users should first contact Harvesta through a configured support channel. If a dispute cannot be resolved "
    "informally, it will be handled in Uganda under applicable Ugandan law."
)

st.header("Indemnification")
st.caption("Draft, pending legal review")
st.write(
    "To the extent permitted by law, a user is responsible for claims arising from their misuse, unlawful content "
    "or breach of these terms."
)

st.header("Limitation of liability")
st.caption("Draft, pending legal review")
st.write(
    "Harvesta provides its available features on an as-is basis to the extent permitted by law. "
    "Liability is limited for indirect or consequential loss; nothing excludes liability that cannot legally be excluded."
)

st.markdown("---")
st.caption("\u00a9 2026 Harvesta. All rights reserved.")
