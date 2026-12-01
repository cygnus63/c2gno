"""Non-API endpoints served by the backend: health check and the server-rendered
exhibition share page (/exhibitions/{slug}) with Open Graph meta tags."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from .public import exhibition_og
from ..core.config import get_settings
from ..core.database import db_context


router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/exhibitions/{slug}")
def exhibition_page(slug: str, request: Request):
    return render_exhibition_html(slug, request)


def render_exhibition_html(slug: str, request: Request) -> HTMLResponse:
    with db_context() as db:
        og = exhibition_og(request, slug, db)
    import html as html_lib
    settings = get_settings()
    html_slug = html_lib.escape(slug)
    html_title = html_lib.escape(og.title)
    html_desc = html_lib.escape(og.description)
    html_url = html_lib.escape(og.url)
    html_img = html_lib.escape(og.image_url) if og.image_url else ""
    image_tag = (
        f'<meta property="og:image" content="{html_img}" />'
        if html_img
        else ""
    )
    content = f"""<!DOCTYPE html>
<html lang="ko">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <!-- Keep this bootstrap synchronous: Cloudflare must not defer the first-paint theme. -->
  <meta name="theme-color" content="#faf9f6" />
  <style>
    html {{ background: #faf9f6; color-scheme: light; }}
    html[data-theme="dark"] {{ background: #0a0a0c; color-scheme: dark; }}
    body {{ margin: 0; background: inherit; min-height: 100vh; min-height: 100svh; }}
    html.no-transition, html.no-transition *, html.no-transition *::before,
    html.no-transition *::after {{ transition: none !important; }}
  </style>
  <script data-cfasync="false">
    (() => {{
      const root = document.documentElement;
      let theme = "light";
      try {{ theme = localStorage.getItem("c2gno.theme") === "dark" ? "dark" : "light"; }} catch (_) {{}}
      root.classList.add("no-transition");
      root.dataset.theme = theme;
      root.style.colorScheme = theme;
      root.style.background = theme === "dark" ? "#0a0a0c" : "#faf9f6";
      document.querySelector('meta[name="theme-color"]').content = root.style.background;
      document.addEventListener("DOMContentLoaded", () => {{
        requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove("no-transition")));
      }}, {{ once: true }});
    }})();
  </script>
    <title>{html_title}</title>
    <meta name="description" content="{html_desc}" />
    <meta property="og:title" content="{html_title}" />
    <meta property="og:description" content="{html_desc}" />
    <meta property="og:url" content="{html_url}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:image" content="{html_img}" />
    <link rel="icon" href="/favicon.ico" sizes="any" />
    <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
    {image_tag}
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/fonts-archive/Paperlogy/Paperlogy.css" type="text/css" />
    <link rel="stylesheet" href="/styles.css?v=20261005" />
    <script data-cfasync="false" src="/transitions.js?v=20260924notch"></script>
  </head>
  <body data-page="exhibition" data-slug="{html_slug}" data-ga4="{settings.ga4_measurement_id}">
    <div id="visitor-app">
      <header class="site-header">
        <a class="site-mark" href="/index.html" aria-label="c2gno home">
          <img class="logo logo-light" src="/logo_black.png" alt="c2gno" />
          <img class="logo logo-dark" src="/logo_white.png" alt="c2gno" />
        </a>
      </header>
      <main class="shell" aria-busy="true">
        <h1>{html_title}</h1>
        <p role="status">전시를 불러오는 중입니다… / Loading exhibition…</p>
        <a class="recovery-link" href="/exhibition.html">전시 목록 / All exhibitions</a>
      </main>
    </div>
    <script data-cfasync="false" type="module" src="/exhibition.js?v=20261005"></script>
  </body>
</html>"""
    return HTMLResponse(
        content=content,
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
        },
    )
