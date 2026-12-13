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
        (0, "Good evening"),
        (4, "Good evening"),
        (5, "Good morning"),
        (11, "Good morning"),
        (12, "Good afternoon"),
        (16, "Good afternoon"),
        (17, "Good evening"),
        (23, "Good evening"),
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
    local_now = uganda_now()
    assert local_now.tzname() == "Africa/Kampala"
    assert local_now.utcoffset() == timedelta(hours=3)


def test_home_clock_is_read_again_each_time(monkeypatch):
    from datetime import datetime

    from streamlit_app import ui_helpers

    hours = iter((5, 6))

    class AdvancingClock:
        @classmethod
        def now(cls, tz):
            return datetime(2026, 12, 14, next(hours), tzinfo=tz)

    monkeypatch.setattr(ui_helpers, "datetime", AdvancingClock)

    assert ui_helpers.uganda_now().hour == 5
    assert ui_helpers.uganda_now().hour == 6


def test_contact_links_hide_blank_values_and_normalize_configured_values():
    links = normalize_contact_links(
        whatsapp="+256 700 000 000",
        x_link="",
        instagram="@harvesta",
    )

    assert links["WhatsApp"] == "https://wa.me/256700000000"
    assert links["X"] == ""
    assert links["Instagram"] == "https://instagram.com/harvesta"


def test_contact_links_use_environment_without_reading_missing_secrets(monkeypatch, tmp_path):
    from streamlit_app import ui_helpers

    monkeypatch.setattr(
        ui_helpers.st_config,
        "get_option",
        lambda option: [str(tmp_path / "secrets.toml")],
    )
    monkeypatch.setattr(ui_helpers, "st", _SecretsMustNotBeRead())
    monkeypatch.setenv("HARVESTA_WHATSAPP", "+256 700 000 000")
    monkeypatch.delenv("CONTACT_WHATSAPP", raising=False)

    assert ui_helpers.get_contact_links()["WhatsApp"] == "https://wa.me/256700000000"


def test_contact_links_read_secrets_when_secrets_file_exists(monkeypatch, tmp_path):
    from streamlit_app import ui_helpers

    secrets_file = tmp_path / "secrets.toml"
    secrets_file.touch()
    monkeypatch.setattr(
        ui_helpers.st_config,
        "get_option",
        lambda option: [str(secrets_file)],
    )
    monkeypatch.delenv("HARVESTA_X_URL", raising=False)
    monkeypatch.delenv("CONTACT_X_URL", raising=False)
    monkeypatch.setattr(
        ui_helpers,
        "st",
        type("StreamlitWithSecrets", (), {"secrets": {"CONTACT_X_URL": "@harvesta"}})(),
    )

    assert ui_helpers.get_contact_links()["X"] == "https://x.com/harvesta"


class _SecretsMustNotBeRead:
    @property
    def secrets(self):
        raise AssertionError("Secrets should not be accessed without a secrets file")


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
    assert '.stApp [data-testid="stAlert"]' in app.markdown[0].value
    assert '.stApp [data-testid="stAlert"] [role="alert"]' in app.markdown[0].value
    assert "background: transparent !important" in app.markdown[0].value
    assert "background: var(--harvesta-card) !important" in app.markdown[0].value
    assert "color: var(--harvesta-text) !important" in app.markdown[0].value
