"""Non-API endpoints served by the backend: health check and the server-rendered
exhibition share page (/exhibitions/{slug}) that injects Open Graph meta tags."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from ..core.config import get_settings
from ..core.database import get_db
from .public import exhibition_og

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/exhibitions/{slug}")
def exhibition_page(slug: str, request: Request):
    return render_exhibition_html(slug, request)


def render_exhibition_html(slug: str, request: Request) -> HTMLResponse:
    db = next(get_db())
    try:
        og = exhibition_og(slug, db)
    finally:
        db.close()
    settings = get_settings()
    image_tag = (
        f'<meta property="og:image" content="{og.image_url}" />'
        if og.image_url
        else ""
    )
    html = f"""<!DOCTYPE html>
<html lang="ko">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, minimum-scale=1.0, user-scalable=no, viewport-fit=cover" />
    <title>{og.title}</title>
    <meta name="description" content="{og.description}" />
    <meta property="og:title" content="{og.title}" />
    <meta property="og:description" content="{og.description}" />
    <meta property="og:url" content="{og.url}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:image" content="{og.image_url}" />
    <link rel="icon" href="/favicon.ico" sizes="any" />
    <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
    {image_tag}
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/fonts-archive/Paperlogy/Paperlogy.css" type="text/css" />
    <link rel="stylesheet" href="/styles.css" />
  </head>
  <body data-page="exhibition" data-slug="{slug}" data-ga4="{settings.ga4_measurement_id}">
    <div id="visitor-app"></div>
    <script type="module" src="/exhibition.js"></script>
  </body>
</html>"""
    return HTMLResponse(
        content=html,
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
        },
    )
