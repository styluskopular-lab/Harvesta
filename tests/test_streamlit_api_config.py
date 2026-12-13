import pytest

from streamlit_app.api_config import normalize_backend_api_url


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
