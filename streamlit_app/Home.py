import streamlit as st
import httpx
import sys
from pathlib import Path
import re
from datetime import date

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from streamlit_app.api_config import api_post, sidebar_api_url
    from streamlit_app.ui_helpers import (
        apply_shared_styles,
        daily_farming_tip,
        greeting_for_hour,
        holiday_message,
        render_notification_center,
        render_share_links,
        render_contact_links,
        uganda_now,
    )
except ImportError:
    from api_config import api_post, sidebar_api_url
    from ui_helpers import (
        apply_shared_styles,
        daily_farming_tip,
        greeting_for_hour,
        holiday_message,
        render_notification_center,
        render_share_links,
        render_contact_links,
        uganda_now,
    )

st.set_page_config(
    page_title="Harvesta",
    page_icon=str(Path(__file__).parents[1] / "harvesta_icon.png"),
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_shared_styles()

API_URL = sidebar_api_url()

# Session state
if "token" not in st.session_state:
    st.session_state.token = None
if "user" not in st.session_state:
    st.session_state.user = None
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "rules_accepted" not in st.session_state:
    st.session_state.rules_accepted = False

def api_headers():
    if st.session_state.token:
        return {"Authorization": f"Bearer {st.session_state.token}"}
    return {}


def login(email: str, password: str):
    try:
        r = api_post(
            f"{API_URL}/auth/login/json",
            json={"email": email, "password": password},
            timeout=10,
        )
        if r.status_code == 200:
            data = r.json()
            st.session_state.token = data["access_token"]
            st.session_state.authenticated = True
            # Fetch user
            me = httpx.get(f"{API_URL}/auth/me", headers=api_headers(), timeout=10)
            if me.status_code == 200:
                user = me.json()
                st.session_state.user = user
                st.session_state.authenticated = True
                st.session_state.rules_accepted = bool(user.get("privacy_consent", False))
                return True
            st.session_state.token = None
            st.session_state.authenticated = False
            st.error("Signed in, but your account could not be loaded. Please try again.")
            return False
        else:
            st.error(r.json().get("detail", "Login failed"))
            return False
    except Exception as e:
        st.error(f"Connection error: {e}")
        return False


def backend_error_message(response):
    try:
        payload = response.json()
    except Exception:
        return f"Registration failed ({response.status_code}). Please try again."

    detail = payload.get("detail")
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list):
        messages = []
        for item in detail:
            message = item.get("msg") if isinstance(item, dict) else str(item)
            location = item.get("loc", []) if isinstance(item, dict) else []
            field = str(location[-1]).replace("_", " ").title() if location else ""
            messages.append(f"{field}: {message}" if field else str(message))
        return "\n".join(messages)
    return f"Registration failed ({response.status_code}). Please check the form."


def logout():
    st.session_state.token = None
    st.session_state.user = None
    st.session_state.authenticated = False
    st.session_state.rules_accepted = False
    st.rerun()


# Sidebar
with st.sidebar:
    st.markdown("# Harvesta")
    st.caption("Uganda-grown. Uganda-built.")

    if st.session_state.user:
        st.success(f"Logged in as **{st.session_state.user['full_name']}**")
        st.write(f"Role: `{st.session_state.user['role']}`")
        if st.button("Logout"):
            logout()
    else:
        auth_tab, register_tab = st.tabs(["Sign in", "Create account"])
        with auth_tab:
            email = st.text_input("Gmail or phone", key="login_email")
            password = st.text_input("Password", type="password", key="login_password")
            if st.button("Sign In", use_container_width=True, key="login_button"):
                if login(email, password):
                    st.switch_page("pages/6_Dashboard.py")
        with register_tab:
            role_label = st.selectbox(
                "Role",
                ["Farmer", "Driver / Transporter", "Buyer"],
                key="register_role",
            )
            role = {"Farmer": "farmer", "Driver / Transporter": "driver", "Buyer": "buyer"}[role_label]
            with st.form("create_account_form", clear_on_submit=False):
                full_name = st.text_input("Full name", key="register_name")
                country_codes = [
                    ("Uganda (+256)", "+256"),
                    ("Afghanistan (+93)", "+93"), ("Albania (+355)", "+355"),
                    ("Algeria (+213)", "+213"), ("Andorra (+376)", "+376"),
                    ("Angola (+244)", "+244"), ("Argentina (+54)", "+54"),
                    ("Armenia (+374)", "+374"), ("Australia (+61)", "+61"),
                    ("Austria (+43)", "+43"), ("Azerbaijan (+994)", "+994"),
                    ("Bahamas (+1242)", "+1242"), ("Bahrain (+973)", "+973"),
                    ("Bangladesh (+880)", "+880"), ("Barbados (+1246)", "+1246"),
                    ("Belarus (+375)", "+375"), ("Belgium (+32)", "+32"),
                    ("Belize (+501)", "+501"), ("Benin (+229)", "+229"),
                    ("Bhutan (+975)", "+975"), ("Bolivia (+591)", "+591"),
                    ("Bosnia and Herzegovina (+387)", "+387"), ("Botswana (+267)", "+267"),
                    ("Brazil (+55)", "+55"), ("Brunei (+673)", "+673"),
                    ("Bulgaria (+359)", "+359"), ("Burkina Faso (+226)", "+226"),
                    ("Burundi (+257)", "+257"), ("Cambodia (+855)", "+855"),
                    ("Cameroon (+237)", "+237"), ("Canada (+1)", "+1"),
                    ("Central African Republic (+236)", "+236"), ("Chad (+235)", "+235"),
                    ("Chile (+56)", "+56"), ("China (+86)", "+86"),
                    ("Colombia (+57)", "+57"), ("Comoros (+269)", "+269"),
                    ("Congo (+242)", "+242"), ("Costa Rica (+506)", "+506"),
                    ("Cote d'Ivoire (+225)", "+225"), ("Croatia (+385)", "+385"),
                    ("Cuba (+53)", "+53"), ("Cyprus (+357)", "+357"),
                    ("Czechia (+420)", "+420"), ("DR Congo (+243)", "+243"),
                    ("Denmark (+45)", "+45"), ("Djibouti (+253)", "+253"),
                    ("Dominican Republic (+1809)", "+1809"), ("Ecuador (+593)", "+593"),
                    ("Egypt (+20)", "+20"), ("El Salvador (+503)", "+503"),
                    ("Eritrea (+291)", "+291"), ("Estonia (+372)", "+372"),
                    ("Eswatini (+268)", "+268"), ("Ethiopia (+251)", "+251"),
                    ("Fiji (+679)", "+679"), ("Finland (+358)", "+358"),
                    ("France (+33)", "+33"), ("Gabon (+241)", "+241"),
                    ("Gambia (+220)", "+220"), ("Georgia (+995)", "+995"),
                    ("Germany (+49)", "+49"), ("Ghana (+233)", "+233"),
                    ("Greece (+30)", "+30"), ("Guatemala (+502)", "+502"),
                    ("Guinea (+224)", "+224"), ("Guyana (+592)", "+592"),
                    ("Haiti (+509)", "+509"), ("Honduras (+504)", "+504"),
                    ("Hong Kong (+852)", "+852"), ("Hungary (+36)", "+36"),
                    ("Iceland (+354)", "+354"), ("India (+91)", "+91"),
                    ("Indonesia (+62)", "+62"), ("Iran (+98)", "+98"),
                    ("Iraq (+964)", "+964"), ("Ireland (+353)", "+353"),
                    ("Israel (+972)", "+972"), ("Italy (+39)", "+39"),
                    ("Jamaica (+1876)", "+1876"), ("Japan (+81)", "+81"),
                    ("Jordan (+962)", "+962"), ("Kazakhstan (+7)", "+7"),
                    ("Kenya (+254)", "+254"), ("Kosovo (+383)", "+383"),
                    ("Kuwait (+965)", "+965"), ("Kyrgyzstan (+996)", "+996"),
                    ("Laos (+856)", "+856"), ("Latvia (+371)", "+371"),
                    ("Lebanon (+961)", "+961"), ("Lesotho (+266)", "+266"),
                    ("Liberia (+231)", "+231"), ("Libya (+218)", "+218"),
                    ("Lithuania (+370)", "+370"), ("Luxembourg (+352)", "+352"),
                    ("Madagascar (+261)", "+261"), ("Malawi (+265)", "+265"),
                    ("Malaysia (+60)", "+60"), ("Maldives (+960)", "+960"),
                    ("Mali (+223)", "+223"), ("Malta (+356)", "+356"),
                    ("Mauritania (+222)", "+222"), ("Mauritius (+230)", "+230"),
                    ("Mexico (+52)", "+52"), ("Moldova (+373)", "+373"),
                    ("Monaco (+377)", "+377"), ("Mongolia (+976)", "+976"),
                    ("Montenegro (+382)", "+382"), ("Morocco (+212)", "+212"),
                    ("Mozambique (+258)", "+258"), ("Myanmar (+95)", "+95"),
                    ("Namibia (+264)", "+264"), ("Nepal (+977)", "+977"),
                    ("Netherlands (+31)", "+31"), ("New Zealand (+64)", "+64"),
                    ("Nicaragua (+505)", "+505"), ("Niger (+227)", "+227"),
                    ("Nigeria (+234)", "+234"), ("North Korea (+850)", "+850"),
                    ("North Macedonia (+389)", "+389"), ("Norway (+47)", "+47"),
                    ("Oman (+968)", "+968"), ("Pakistan (+92)", "+92"),
                    ("Palestine (+970)", "+970"), ("Panama (+507)", "+507"),
                    ("Papua New Guinea (+675)", "+675"), ("Paraguay (+595)", "+595"),
                    ("Peru (+51)", "+51"), ("Philippines (+63)", "+63"),
                    ("Poland (+48)", "+48"), ("Portugal (+351)", "+351"),
                    ("Qatar (+974)", "+974"), ("Romania (+40)", "+40"),
                    ("Russia (+7)", "+7"), ("Rwanda (+250)", "+250"),
                    ("Saudi Arabia (+966)", "+966"), ("Senegal (+221)", "+221"),
                    ("Serbia (+381)", "+381"), ("Seychelles (+248)", "+248"),
                    ("Sierra Leone (+232)", "+232"), ("Singapore (+65)", "+65"),
                    ("Slovakia (+421)", "+421"), ("Slovenia (+386)", "+386"),
                    ("Somalia (+252)", "+252"), ("South Africa (+27)", "+27"),
                    ("South Korea (+82)", "+82"), ("South Sudan (+211)", "+211"),
                    ("Spain (+34)", "+34"), ("Sri Lanka (+94)", "+94"),
                    ("Sudan (+249)", "+249"), ("Suriname (+597)", "+597"),
                    ("Sweden (+46)", "+46"), ("Switzerland (+41)", "+41"),
                    ("Syria (+963)", "+963"), ("Taiwan (+886)", "+886"),
                    ("Tajikistan (+992)", "+992"), ("Tanzania (+255)", "+255"),
                    ("Thailand (+66)", "+66"), ("Togo (+228)", "+228"),
                    ("Trinidad and Tobago (+1868)", "+1868"), ("Tunisia (+216)", "+216"),
                    ("Turkey (+90)", "+90"), ("Uganda (+256)", "+256"),
                    ("Ukraine (+380)", "+380"), ("United Arab Emirates (+971)", "+971"),
                    ("United Kingdom (+44)", "+44"), ("United States (+1)", "+1"),
                    ("Uruguay (+598)", "+598"), ("Uzbekistan (+998)", "+998"),
                    ("Vanuatu (+678)", "+678"), ("Venezuela (+58)", "+58"),
                    ("Vietnam (+84)", "+84"), ("Yemen (+967)", "+967"),
                    ("Zambia (+260)", "+260"), ("Zimbabwe (+263)", "+263"),
                ]
                country_label = st.selectbox(
                    "Country code",
                    country_codes,
                    index=0,
                    format_func=lambda item: item[0],
                    key="register_country_code",
                )
                local_phone = st.text_input(
                    "Local phone number (Optional)",
                    placeholder="700000000",
                    key="register_phone",
                )
                reg_email = st.text_input("Gmail address", placeholder="name@gmail.com", key="register_email")
                notification_label = st.selectbox(
                    "Preferred notifications",
                    ["Email", "SMS", "Email and SMS"],
                    key="register_notification_preference",
                    help="Notifications are recorded in Harvesta until provider credentials are configured.",
                )
                nin = ""
                if role == "driver":
                    nin = st.text_input(
                        "Ugandan National Identification Number (NIN)",
                        placeholder="CM123456789012",
                        key="register_nin",
                    )
                dob = st.date_input("Date of Birth", value=date(2000, 1, 1), key="register_dob")
                district = st.text_input("District", placeholder="Mukono", key="register_district")
                subcounty = st.text_input("Sub-county / Parish (Optional)", placeholder="Mukono Central", key="register_subcounty")
                village = st.text_input("Village (Optional)", placeholder="Ntawo", key="register_village")
                location_name = f"{district.strip()}, {subcounty.strip()}, {village.strip()}".strip(", ")
                profile_picture = st.file_uploader(
                    "Profile picture (Optional, JPG or PNG, max 2 MB / 2,097,152 bytes)",
                    type=["jpg", "jpeg", "png"],
                    key="register_profile_picture",
                )
                reg_password = st.text_input("Password", type="password", key="register_password")
                primary_farm_enterprise = None
                farm_size_acres = None
                dfa_cooperative_id = None
                driving_permit_number = None
                driving_permit_class = None
                vehicle_type = None
                vehicle_plate = None
                goods_insurance_status = None
                if role == "farmer":
                    primary_farm_enterprise = st.selectbox(
                        "Primary Farm Enterprise",
                        ["Crops", "Livestock", "Mixed"],
                        key="register_farm_enterprise",
                    )
                    farm_acres_text = st.text_input(
                        "Farm Size (Acres, Optional)",
                        placeholder="Leave blank if unknown",
                        key="register_farm_acres",
                    )
                    try:
                        farm_size_acres = float(farm_acres_text) if farm_acres_text.strip() else None
                    except ValueError:
                        farm_size_acres = -1
                    dfa_cooperative_id = st.text_input(
                        "UNFFE District Farmer Association / Cooperative Society Membership ID (Optional)",
                        key="register_dfa_id",
                    )
                if role == "driver":
                    driving_permit_number = st.text_input("Uganda Driving Permit Number", key="register_permit_number")
                    driving_permit_class = st.radio(
                        "Driving Permit Class",
                        ["B", "C1", "CM", "C", "D"],
                        horizontal=True,
                        key="register_permit_class",
                    )
                    vehicle_type = st.selectbox(
                        "Vehicle Type",
                        ["Boda Boda", "Pickup/Van", "Lorry/Truck"],
                        key="register_vehicle_type",
                    )
                    vehicle_plate = st.text_input("Vehicle Registration Plate", placeholder="UBX 123A", key="register_vehicle_plate")
                    goods_insurance_status = st.selectbox(
                        "PSV / Goods-in-Transit Insurance Status",
                        ["Active", "Pending", "Not applicable", "Expired"],
                        key="register_insurance",
                    )
                st.markdown(
                    '<div style="background:#E5E7EB;border:2px solid #000000;border-radius:12px;padding:16px;color:#000000;font-size:16px;">'
                    '<strong>General Rules, Uganda PDPO Privacy Policy &amp; UNFFE/NARO/MAAIF/MTIC Guidelines</strong><br>'
                    'By continuing, you agree to lawful use, privacy protection, accurate farm records, '
                    'UNFFE farmer organization structures, NARO research/IP attribution, MAAIF standards and MTIC trading rules.'
                    '</div>',
                    unsafe_allow_html=True,
                )
                consent = st.checkbox(
                    "I accept the General Rules, Uganda PDPO Privacy Policy & UNFFE/NARO/MAAIF/MTIC Guidelines.",
                    key="register_consent",
                )
                st.page_link("pages/8_Privacy.py", label="Read Privacy Policy and Terms of Use")
                submitted = st.form_submit_button("Create account", use_container_width=True)

            if submitted:
                errors = []
                phone_digits = re.sub(r"\D", "", local_phone)
                phone = (
                    f"{country_label[1]}{phone_digits}"
                    if local_phone.strip()
                    else None
                )
                if len(full_name.strip()) < 2:
                    errors.append("Enter your full name.")
                nin_normalized = nin.strip().upper() if nin.strip() else None
                if role == "driver" and not re.fullmatch(r"(CM|CF)[A-Z0-9]{12}", nin_normalized or ""):
                    errors.append("NIN must be 14 characters and begin with CM or CF.")
                today = date.today()
                age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
                if age < 18:
                    errors.append("You must be at least 18 years old.")
                if local_phone.strip() and not re.fullmatch(
                    r"[0-9]{6,14}", phone_digits
                ):
                    errors.append("Enter a valid local phone number.")
                if not re.fullmatch(r"[A-Za-z0-9._%+-]+@gmail\.com", reg_email.strip(), re.IGNORECASE):
                    errors.append("Enter a valid Gmail address.")
                if len(district.strip()) < 2:
                    errors.append("Enter district.")
                if village.strip() and len(village.strip()) < 2:
                    errors.append("Village must contain at least 2 characters.")
                if profile_picture is not None and profile_picture.size > 2 * 1024 * 1024:
                    errors.append("Profile picture must be 2 MB or smaller.")
                if len(reg_password) < 6:
                    errors.append("Password must contain at least 6 characters.")
                if not consent:
                    errors.append("Consent to the Privacy Policy and Terms of Use is required.")
                if role == "farmer" and farm_size_acres == -1:
                    errors.append("Farm size must be a number in acres or left blank.")
                if role == "driver" and any(not value for value in [
                    driving_permit_number,
                    driving_permit_class,
                    vehicle_type,
                    vehicle_plate,
                    goods_insurance_status,
                ]):
                    errors.append("Complete all driver permit, vehicle and insurance fields.")

                if errors:
                    for error in errors:
                        st.error(error)
                else:
                    try:
                        response = api_post(
                            f"{API_URL}/auth/register",
                            json={
                                "email": reg_email.strip().lower(),
                                "full_name": full_name,
                                "phone": phone,
                                "location_name": location_name or None,
                                "role": role,
                                "notification_preference": {
                                    "Email": "email",
                                    "SMS": "sms",
                                    "Email and SMS": "both",
                                }[notification_label],
                                "password": reg_password,
                                "privacy_consent": consent,
                                "nin": nin_normalized,
                                "date_of_birth": str(dob),
                                "district": district,
                                "subcounty": subcounty.strip() or None,
                                "village": village.strip() or None,
                                "primary_farm_enterprise": primary_farm_enterprise,
                                "farm_size_acres": farm_size_acres,
                                "dfa_cooperative_id": dfa_cooperative_id or None,
                                "driving_permit_number": driving_permit_number,
                                "driving_permit_class": driving_permit_class,
                                "vehicle_type": vehicle_type,
                                "vehicle_plate": vehicle_plate,
                                "goods_insurance_status": goods_insurance_status,
                            },
                            timeout=10,
                        )
                        if response.status_code == 201:
                            account = response.json()
                            st.session_state.token = account["access_token"]
                            if profile_picture is not None:
                                upload_response = httpx.post(
                                    f"{API_URL}/auth/me/profile-picture",
                                    headers={"Authorization": f"Bearer {account['access_token']}"},
                                    files={"file": (profile_picture.name, profile_picture.getvalue(), profile_picture.type)},
                                    timeout=15,
                                )
                                if upload_response.status_code == 200:
                                    account = upload_response.json()
                                else:
                                    st.warning(upload_response.json().get("detail", "Profile picture could not be uploaded."))
                            st.session_state.user = {
                                "id": account["id"],
                                "email": account["email"],
                                "full_name": account["full_name"],
                                "phone": account.get("phone"),
                                "role": account["role"],
                                "notification_preference": account.get("notification_preference", "email"),
                                "location_name": account.get("location_name"),
                                "district": account.get("district"),
                                "subcounty": account.get("subcounty"),
                                "village": account.get("village"),
                                "profile_picture_url": account.get("profile_picture_url"),
                                "is_active": account["is_active"],
                                "created_at": account["created_at"],
                                "privacy_consent": True,
                            }
                            st.session_state.authenticated = True
                            st.session_state.rules_accepted = True
                            st.toast("Account created!")
                            st.switch_page("pages/6_Dashboard.py")
                        else:
                            st.error(backend_error_message(response))
                    except Exception as e:
                        st.error(f"Connection error: {e}")

    st.divider()
  
# Home
user = st.session_state.get("user") or {}
local_now = uganda_now()
display_name = user.get("full_name", "").split(" ")[0]
welcome = f"{greeting_for_hour(local_now.hour)}, {display_name}" if display_name else greeting_for_hour(local_now.hour)
st.title(welcome)
if st.session_state.get("token"):
    render_notification_center(API_URL, api_headers())

wish = holiday_message(local_now.date())
if wish:
    st.markdown(
        f'<div class="holiday-banner" role="status">{wish}</div>',
        unsafe_allow_html=True,
    )

st.markdown(
    '<section class="harvesta-hero">'
    '<span class="eyebrow">Seeds of Good Ideas</span>'
    '<h1>Good food starts close to home.</h1>'
    '<p>Find local produce, manage your farm and follow deliveries in one place.</p>'
    '</section>',
    unsafe_allow_html=True,
)

role = user.get("role")
quick_actions = {
    "farmer": [
        ("My farm", "pages/2_My_Farm.py"),
        ("List or find produce", "pages/1_Marketplace.py"),
        ("Orders", "pages/3_Orders_and_Deliveries.py"),
        ("Weather forecast", "pages/4_Farm_Weather.py"),
    ],
    "buyer": [
        ("Browse produce", "pages/1_Marketplace.py"),
        ("My orders", "pages/3_Orders_and_Deliveries.py"),
        ("Weather forecast", "pages/4_Farm_Weather.py"),
        ("Account and wallet", "pages/7_Account_Settings.py"),
    ],
    "driver": [
        ("Delivery board", "pages/3_Orders_and_Deliveries.py"),
        ("Orders", "pages/3_Orders_and_Deliveries.py"),
        ("Weather forecast", "pages/4_Farm_Weather.py"),
        ("Account settings", "pages/7_Account_Settings.py"),
    ],
    "shop_manager": [
        ("Orders and deliveries", "pages/3_Orders_and_Deliveries.py"),
        ("Browse produce", "pages/1_Marketplace.py"),
        ("Dashboard", "pages/6_Dashboard.py"),
    ],
    "admin": [
        ("Dashboard", "pages/6_Dashboard.py"),
        ("Orders and deliveries", "pages/3_Orders_and_Deliveries.py"),
        ("Account settings", "pages/7_Account_Settings.py"),
    ],
}
actions = quick_actions.get(
    role,
    [
        ("Browse produce", "pages/1_Marketplace.py"),
        ("Weather forecast", "pages/4_Farm_Weather.py"),
    ],
)
st.subheader("Quick actions")
action_columns = st.columns(min(len(actions), 4))
for column, (label, page) in zip(action_columns, actions):
    with column:
        st.page_link(page, label=label, use_container_width=True)

st.subheader("Today's farming tip")
st.info(daily_farming_tip(local_now.date()))

st.subheader("Highlights")
highlight_columns = st.columns(3)
highlights = (
    ("Local produce", "Browse goods listed by farmers across Uganda."),
    ("Order updates", "Check order and delivery progress in one place."),
    ("Farm tools", "Keep farm records and check the local forecast."),
)
for column, (title, description) in zip(highlight_columns, highlights):
    with column:
        st.markdown(
            f'<div class="feature-card"><h3>{title}</h3><p>{description}</p></div>',
            unsafe_allow_html=True,
        )

weather_col, rating_col = st.columns(2)
with weather_col:
    st.page_link(
        "pages/4_Farm_Weather.py",
        label="Open the 7-day weather forecast",
        use_container_width=True,
    )
with rating_col:
    st.page_link(
        "pages/7_Account_Settings.py",
        label="Rate Harvesta or share feedback",
        use_container_width=True,
    )

st.subheader("Frequently asked questions")
faqs = (
    (
        "How do I place an order?",
        "Open the marketplace, choose available produce and follow the checkout steps.",
    ),
    (
        "Where can I see delivery progress?",
        "Open Orders and Deliveries to see the latest status and assigned driver.",
    ),
    (
        "How do I change my notification preferences?",
        "Open Account Settings to choose email, SMS or both.",
    ),
    (
        "Are payments processed automatically?",
        "Some payments are recorded for manual verification; check the payment status on your order.",
    ),
)
for question, answer in faqs:
    with st.expander(question):
        st.write(answer)

st.subheader("Share Harvesta")
render_share_links()

st.subheader("About")
st.write(
    "Harvesta is a Uganda-focused marketplace and farm-management app. "
    "It supports produce listings, orders and deliveries, farm records, weather forecasts, "
    "wallet records, notifications and veterinary provider bookings."
)
st.caption("Draft, pending legal review")
st.page_link("pages/8_Privacy.py", label="Terms and About")

st.subheader("Contact Us")
render_contact_links()

st.markdown("---")
st.caption("Harvesta · Farm-to-table services in Uganda")
