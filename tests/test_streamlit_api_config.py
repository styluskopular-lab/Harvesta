import pytest

from streamlit_app.api_config import get_api_url, normalize_backend_api_url


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("http://localhost:8000/api/v1/", "http://localhost:8000/api/v1"),
        ("http://127.0.0.1:8000", "http://127.0.0.1:8000"),
        ("http://api.example.com/api/v1", "https://api.example.com/api/v1"),
        ("http://localhost.example.com", "https://localhost.example.com"),
    ],
)
def test_normalize_backend_api_url_scheme(url, expected):
    assert normalize_backend_api_url(url) == expected


def test_backend_api_url_environment_setting_remains_supported(monkeypatch):
    monkeypatch.setenv("BACKEND_API_URL", "http://localhost:8000")

    assert get_api_url() == "http://localhost:8000/api/v1"
