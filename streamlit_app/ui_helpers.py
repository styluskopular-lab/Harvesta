from datetime import date, datetime, timedelta, timezone
import os
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import httpx
import streamlit as st
from streamlit import config as st_config

UGANDA_TIMEZONE = timezone(timedelta(hours=3), name="Africa/Kampala")


@st.cache_data
def _read_stylesheet(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _save_dark_mode_preference() -> None:
    st.session_state["dark_mode"] = st.session_state["dark_mode_toggle"]


def apply_shared_styles() -> None:
    st.session_state.setdefault("dark_mode", False)
    st.sidebar.toggle(
        "Dark mode",
        value=st.session_state["dark_mode"],
        key="dark_mode_toggle",
        on_change=_save_dark_mode_preference,
    )

    stylesheet = _read_stylesheet(str(Path(__file__).with_name("styles.css")))
    if st.session_state.dark_mode:
        stylesheet += """
        :root {
          color-scheme: dark;
          --harvesta-bg: #0b141a;
          --harvesta-sidebar: #111b21;
          --harvesta-card: #202c33;
          --harvesta-input: #2a3942;
          --harvesta-text: #e9edef;
          --harvesta-muted: #aebac1;
          --harvesta-accent: #00a884;
          --harvesta-border: #3b4a54;
        }
        .stApp, [data-testid="stAppViewContainer"],
        [data-testid="stAppViewContainer"] > .main, .block-container {
          background: var(--harvesta-bg) !important;
          color: var(--harvesta-text) !important;
        }
        [data-testid="stSidebar"], section[data-testid="stSidebar"],
        [data-testid="stHeader"], [data-testid="stToolbar"] {
          background: var(--harvesta-sidebar) !important;
          color: var(--harvesta-text) !important;
          border-color: var(--harvesta-border) !important;
        }
        .stApp p, .stApp span, .stApp label, .stApp li,
        .stApp .stMarkdown, .stApp .stCaption, .stApp strong,
        .stApp [data-testid="stMetricLabel"],
        .stApp [data-testid="stMetricValue"],
        .stApp [data-testid="stWidgetLabel"],
        .stApp [data-testid="stMarkdownContainer"],
        .stApp div[role="alert"], .stApp div[role="alert"] *,
        .stApp .stSuccess, .stApp .stError, .stApp .stWarning,
        .stApp .stInfo {
          color: var(--harvesta-text) !important;
        }
        .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6 {
          color: #43d9b2 !important;
        }
        .stApp .stat-card, .stApp .feature-card, .stApp .market-card,
        .stApp [data-testid="stForm"], .stApp [data-testid="stExpander"],
        .stApp [data-testid="stNotification"],
        .stApp [data-testid="stPopover"],
        .stApp [data-testid="stAlert"],
        .stApp [data-testid="stDataFrame"],
        .stApp [data-testid="stTable"],
        .stApp [data-testid="stMetric"],
        .stApp [data-testid="stFileUploaderDropzone"],
        .stApp [data-testid="stForm"] div[style*="#E5E7EB"] {
          background: var(--harvesta-card) !important;
          border-color: var(--harvesta-border) !important;
          color: var(--harvesta-text) !important;
        }
        .stApp [data-testid="stAlert"],
        .stApp [data-testid="stAlert"] [role="alert"] {
          background: var(--harvesta-card) !important;
          border-color: var(--harvesta-border) !important;
          color: var(--harvesta-text) !important;
        }
        .stApp [data-testid="stAlert"] *,
        .stApp [data-testid="stAlert"] [role="alert"] * {
          background: transparent !important;
          color: var(--harvesta-text) !important;
          -webkit-text-fill-color: var(--harvesta-text) !important;
        }
        .stApp [data-testid="stFileUploaderDropzone"] * {
          color: var(--harvesta-text) !important;
          -webkit-text-fill-color: var(--harvesta-text) !important;
        }
        .stApp [data-baseweb="input"] > div,
        .stApp [data-baseweb="textarea"] > div,
        .stApp [data-baseweb="select"] > div,
        .stApp input, .stApp textarea, .stApp select,
        .stApp [data-baseweb="input"] input,
        .stApp [data-baseweb="textarea"] textarea,
        .stApp [data-baseweb="select"] * {
          background: var(--harvesta-input) !important;
          color: var(--harvesta-text) !important;
          -webkit-text-fill-color: var(--harvesta-text) !important;
          border-color: var(--harvesta-border) !important;
          caret-color: var(--harvesta-text) !important;
        }
        .stApp input::placeholder, .stApp textarea::placeholder {
          color: var(--harvesta-muted) !important;
          -webkit-text-fill-color: var(--harvesta-muted) !important;
        }
        .stApp .stButton > button, .stApp .stFormSubmitButton > button,
        .stApp button[kind="primary"], .stApp button[kind="secondary"] {
          background: var(--harvesta-accent) !important;
          color: #06231b !important;
          border-color: var(--harvesta-accent) !important;
        }
        .stApp .stButton > button *, .stApp .stFormSubmitButton > button * {
          color: #06231b !important;
          -webkit-text-fill-color: #06231b !important;
        }
        .stApp .stButton > button:hover,
        .stApp .stFormSubmitButton > button:hover {
          background: #20c9a0 !important;
          border-color: #20c9a0 !important;
        }
        .stApp [data-baseweb="tab-list"] {
          border-color: var(--harvesta-border) !important;
        }
        .stApp [data-baseweb="tab"],
        .stApp [data-testid="stCode"],
        .stApp pre, .stApp code {
          color: var(--harvesta-text) !important;
          background: var(--harvesta-card) !important;
        }
        .stApp .harvesta-hero {
          background: linear-gradient(120deg, #102d2b, #075e54) !important;
          color: #fff !important;
          border-color: var(--harvesta-border) !important;
        }
        .stApp .harvesta-hero h1, .stApp .harvesta-hero p,
        .stApp .harvesta-hero .eyebrow { color: #fff !important; }
        .stApp .status-pill {
          background: #123d36 !important;
          color: #8ce8ce !important;
        }
        """
    st.markdown(f"<style>{stylesheet}</style>", unsafe_allow_html=True)


def uganda_now() -> datetime:
    return datetime.now(UGANDA_TIMEZONE)


def greeting_for_hour(hour: int) -> str:
    if 5 <= hour < 12:
        return "Good morning"
    if 12 <= hour < 17:
        return "Good afternoon"
    return "Good evening"


def holiday_message(today: date) -> str | None:
    if (today.month, today.day) in {(12, 24), (12, 25), (12, 26)}:
        return "Merry Christmas! Wishing you a peaceful holiday season."
    if (today.month, today.day) == (1, 1):
        return "Happy New Year! Wishing you a good start to the year."
    if (today.month, today.day) == (10, 9):
        return "Happy Independence Day, Uganda!"
    return None


def daily_farming_tip(today: date) -> str:
    tips = (
        "Check soil moisture before watering; too much water can harm roots.",
        "Keep tools clean between uses to reduce the spread of crop disease.",
        "Harvest leafy vegetables early in the day to keep them fresh.",
        "Rotate crops between seasons to help maintain healthy soil.",
        "Store harvested produce in a cool, shaded place while preparing it for market.",
        "Inspect the underside of leaves regularly for early signs of pests.",
        "Use mulch to help the soil hold moisture during dry spells.",
    )
    return tips[today.toordinal() % len(tips)]


def render_digger_loader(message: str = "Loading your farm overview") -> None:
    st.markdown(
        f"""
        <div class="digging-loader" role="status" aria-label="{message}">
          <div class="digging-scene" aria-hidden="true">
            <span class="rain-drop drop-one">•</span>
            <span class="rain-drop drop-two">•</span>
            <span class="rain-drop drop-three">•</span>
            <span class="digging-person">🧑‍🌾</span>
            <span class="digging-tool">🪏</span>
          </div>
          <span>{message}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_notification_center(api_url: str, headers: dict[str, str]) -> None:
    if not headers.get("Authorization"):
        return

    user = st.session_state.get("user") or {}
    cache_key = f"notification_feed_{user.get('id', 'current')}"
    cached = st.session_state.get(cache_key)
    now = datetime.now().timestamp()
    if not cached or now - cached["fetched_at"] > 15:
        try:
            response = httpx.get(
                f"{api_url}/notifications/",
                headers=headers,
                timeout=3,
            )
            response.raise_for_status()
            cached = {"items": response.json(), "error": None, "fetched_at": now}
        except httpx.HTTPError:
            cached = {
                "items": [],
                "error": "Notifications are temporarily unavailable.",
                "fetched_at": now,
            }
        st.session_state[cache_key] = cached

    with st.popover(f"Notifications ({len(cached['items'])})"):
        st.subheader("Recent updates")
        if st.button("Refresh notifications", key=f"refresh_{cache_key}"):
            st.session_state.pop(cache_key, None)
            st.rerun()
        if cached["error"]:
            st.warning(cached["error"])
        elif not cached["items"]:
            st.caption("Order and delivery updates will appear here.")
        else:
            for item in cached["items"]:
                with st.container(border=True):
                    st.markdown(f"**{item['subject']}**")
                    st.write(item["message"])
                    st.caption(item["created_at"][:16].replace("T", " "))


def render_share_links() -> None:
    context = getattr(st, "context", None)
    app_url = getattr(context, "url", "") if context is not None else ""
    if not app_url:
        st.caption("Open this page in your browser to copy or share its address.")
        return

    parsed_url = urlsplit(app_url)
    app_url = urlunsplit(
        (parsed_url.scheme, parsed_url.netloc, parsed_url.path, "", "")
    )
    share_text = quote(f"Take a look at Harvesta: {app_url}")
    whatsapp_url = f"https://wa.me/?text={share_text}"
    x_url = f"https://twitter.com/intent/tweet?text={share_text}"
    whatsapp, x_share = st.columns(2)
    whatsapp.link_button("Share on WhatsApp", whatsapp_url, use_container_width=True)
    x_share.link_button("Share on X", x_url, use_container_width=True)
    st.caption("Copy the link:")
    st.code(app_url, language=None)


def normalize_contact_links(
    whatsapp: str = "",
    x_link: str = "",
    instagram: str = "",
) -> dict[str, str]:
    whatsapp = whatsapp.strip()
    x_link = x_link.strip()
    instagram = instagram.strip()

    if whatsapp:
        if whatsapp.lower().startswith(("http://", "https://")):
            whatsapp = whatsapp
        elif whatsapp.lower().startswith("wa.me/"):
            whatsapp = f"https://{whatsapp}"
        else:
            digits = "".join(character for character in whatsapp if character.isdigit())
            whatsapp = f"https://wa.me/{digits}" if digits else ""

    if x_link and not x_link.lower().startswith(("http://", "https://")):
        x_link = f"https://x.com/{x_link.lstrip('@')}"

    if instagram and not instagram.lower().startswith(("http://", "https://")):
        instagram = f"https://instagram.com/{instagram.lstrip('@').strip('/')}"

    return {
        "WhatsApp": whatsapp,
        "X": x_link,
        "Instagram": instagram,
    }


def get_contact_links() -> dict[str, str]:
    secrets_files = st_config.get_option("secrets.files")
    secrets_file_exists = any(Path(path).is_file() for path in secrets_files)

    def configured_value(primary: str, fallback: str) -> str:
        value = os.getenv(primary, "").strip()
        if not value:
            value = os.getenv(fallback, "").strip()
        if not value and secrets_file_exists:
            value = str(st.secrets.get(primary) or st.secrets.get(fallback) or "").strip()
        return value

    whatsapp = configured_value("HARVESTA_WHATSAPP", "CONTACT_WHATSAPP")
    x_link = configured_value("HARVESTA_X_URL", "CONTACT_X_URL")
    instagram = configured_value("HARVESTA_INSTAGRAM_URL", "CONTACT_INSTAGRAM_URL")
    return normalize_contact_links(whatsapp, x_link, instagram)


def render_contact_links() -> None:
    links = get_contact_links()
    active_links = [(label, url) for label, url in links.items() if url]
    if not active_links:
        st.caption("No public contact links are configured.")
        return

    columns = st.columns(len(active_links))
    for column, (label, url) in zip(columns, active_links):
        with column:
            st.link_button(f"Chat on {label}" if label == "WhatsApp" else f"{label}", url, use_container_width=True)
