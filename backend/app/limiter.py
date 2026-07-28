from slowapi import Limiter
from slowapi.util import get_remote_address


def get_client_ip(request) -> str:
    """Prefer the IP address injected by the trusted reverse proxy."""
    client_host = request.client.host if request.client else "unknown"
    if client_host in ("127.0.0.1", "::1", "localhost") or client_host.startswith("10.") or client_host.startswith("192.168.") or client_host.startswith("172."):
        ip = request.headers.get("x-real-ip")
        if ip:
            return ip
    return client_host


limiter = Limiter(key_func=get_client_ip)
