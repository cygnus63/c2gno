import ipaddress
import os
from functools import lru_cache

from slowapi import Limiter


@lru_cache(maxsize=16)
def _trusted_proxies(value: str):
    return tuple(
        ipaddress.ip_network(item.strip(), strict=False)
        for item in value.split(",") if item.strip()
    )


def get_client_ip(request) -> str:
    """Trust forwarded addresses only from explicitly allowed socket peers.

    Run Uvicorn with --no-proxy-headers to preserve the real socket peer.
    """
    peer = request.client.host if request.client else "unknown"
    try:
        address = ipaddress.ip_address(peer)
        trusted = _trusted_proxies(os.getenv("TRUSTED_PROXY_CIDRS", ""))
    except ValueError:
        return peer

    def is_trusted(ip):
        return any(ip in network for network in trusted)

    if not is_trusted(address):
        return str(address)
    forwarded = request.headers.get("x-forwarded-for", "")
    if not forwarded:
        return str(address)
    parts = forwarded.split(",")
    if len(parts) > 32:
        return str(address)
    try:
        chain = [ipaddress.ip_address(part.strip()) for part in parts]
    except ValueError:
        return str(address)
    # Stop at the first untrusted hop, ignoring any client-supplied prefix.
    for hop in reversed(chain):
        if not is_trusted(address):
            break
        address = hop
    return str(address)


limiter = Limiter(key_func=get_client_ip)
