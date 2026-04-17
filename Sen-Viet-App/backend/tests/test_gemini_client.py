from app.config import Settings
from app.gemini_client import make_client


def test_make_client_uses_configured_api_version():
    client = make_client(Settings(gemini_api_key="k"))
    assert client._api_client._http_options.api_version == "v1beta"
