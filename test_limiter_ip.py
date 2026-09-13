import pytest
from starlette.requests import Request
from backend.app.limiter import get_client_ip


def request(headers=None, peer="192.0.2.10"):
    return Request({
        "type": "http", "client": (peer, 1234),
        "headers": [(key.encode(), value.encode()) for key, value in (headers or {}).items()],
    })


@pytest.fixture(autouse=True)
def no_implicit_trust(monkeypatch):
    monkeypatch.delenv("TRUSTED_PROXY_CIDRS", raising=False)


@pytest.mark.parametrize("header", ["cf-connecting-ip", "x-forwarded-for", "x-real-ip"])
def test_untrusted_headers_cannot_change_client(header):
    for spoofed in ["8.8.8.8", "1.1.1.1", "::1", "garbage"]:
        assert get_client_ip(request({header: spoofed})) == "192.0.2.10"


def test_trusted_proxy_resolves_client(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_CIDRS", "192.0.2.10/32")
    assert get_client_ip(request({"x-forwarded-for": "8.8.8.8"})) == "8.8.8.8"
    assert get_client_ip(request({"cf-connecting-ip": "8.8.8.8"})) == "192.0.2.10"


def test_untrusted_hop_stops_chain(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_CIDRS", "192.0.2.10/32,192.0.2.11/32")
    assert get_client_ip(request({"x-forwarded-for": "1.1.1.1, 8.8.8.8, 192.0.2.11"})) == "8.8.8.8"


@pytest.mark.parametrize("value", ["", "garbage", "8.8.8.8, ", ",".join(["8.8.8.8"] * 33)])
def test_bad_chain_falls_back_to_peer(monkeypatch, value):
    monkeypatch.setenv("TRUSTED_PROXY_CIDRS", "192.0.2.10/32")
    assert get_client_ip(request({"x-forwarded-for": value})) == "192.0.2.10"


def test_ipv6_normalized(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_CIDRS", "::1/128")
    assert get_client_ip(request({"x-forwarded-for": "2001:db8:0:0::1"}, "::1")) == "2001:db8::1"


def test_invalid_allowlist_fails_closed(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_CIDRS", "*")
    assert get_client_ip(request({"x-forwarded-for": "8.8.8.8"})) == "192.0.2.10"
