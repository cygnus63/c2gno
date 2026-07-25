from slowapi import Limiter
from slowapi.util import get_remote_address


def get_client_ip(request) -> str:
    """Prefer the IP address injected by the trusted reverse proxy."""
    ip = request.headers.get("x-real-ip")
    if not ip:
        ip = request.client.host if request.client else "unknown"
    return ip


limiter = Limiter(key_func=get_client_ip)
