from __future__ import annotations

from fastapi import Request


def get_client_ip(request: Request) -> str:
    """Resolve the client IP: X-Forwarded-For (first hop) → X-Real-IP → socket peer → "unknown"."""
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or request.headers.get("x-real-ip")
    if not ip:
        ip = request.client.host if request.client else "unknown"
    return ip
