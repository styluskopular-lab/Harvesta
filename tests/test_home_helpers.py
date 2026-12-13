from datetime import date, timedelta

import pytest

from streamlit_app.ui_helpers import (
    greeting_for_hour,
    holiday_message,
    normalize_contact_links,
    uganda_now,
)


@pytest.mark.parametrize(
    ("hour", "expected"),
    [
        (4, "Good evening"),
        (5, "Good morning"),
        (11, "Good morning"),
        (12, "Good afternoon"),
        (16, "Good afternoon"),
        (17, "Good evening"),
    ],
)
def test_greeting_changes_at_expected_local_hours(hour, expected):
    assert greeting_for_hour(hour) == expected


def test_holiday_messages_are_limited_to_configured_dates():
    assert holiday_message(date(2026, 12, 25)).startswith("Merry Christmas")
    assert holiday_message(date(2027, 1, 1)).startswith("Happy New Year")
    assert holiday_message(date(2026, 10, 9)) == "Happy Independence Day, Uganda!"
    assert holiday_message(date(2026, 10, 10)) is None


def test_home_clock_uses_uganda_timezone():
    assert uganda_now().utcoffset() == timedelta(hours=3)


def test_contact_links_hide_blank_values_and_normalize_configured_values():
    links = normalize_contact_links(
        whatsapp="+256 700 000 000",
        x_link="",
        instagram="@harvesta",
    )

    assert links["WhatsApp"] == "https://wa.me/256700000000"
    assert links["X"] == ""
    assert links["Instagram"] == "https://instagram.com/harvesta"


def test_dark_mode_styles_are_reapplied_with_persisted_session_state():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_string(
        "from streamlit_app.ui_helpers import apply_shared_styles\n"
        "apply_shared_styles()\n"
    ).run()
    app.sidebar.toggle[0].set_value(True).run()

    assert app.session_state["dark_mode"] is True
    assert "#0b141a" in app.markdown[0].value
    assert "#2a3942" in app.markdown[0].value
