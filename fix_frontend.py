import os
import re

FRONTEND_DIR = "/Users/cigno/Documents/Github/c2gno/frontend/visitor"

# 1. Update HTML files
html_files = ["about.html", "exhibition.html", "gallery.html", "index.html"]
old_script = """<script>!function(){var t=localStorage.getItem("c2gno.theme")||"light";document.documentElement.setAttribute("data-theme-init",t);document.documentElement.style.background=t==="dark"?"#0d0d0d":"#f8f8f6";document.addEventListener("DOMContentLoaded",function(){document.body.classList.add("no-transition");requestAnimationFrame(function(){requestAnimationFrame(function(){document.body.classList.remove("no-transition");});});});}();</script>"""
new_script = """<script>!function(){var t=localStorage.getItem("c2gno.theme")||"light";document.documentElement.setAttribute("data-theme",t);}();</script>"""

for hf in html_files:
    path = os.path.join(FRONTEND_DIR, hf)
    if os.path.exists(path):
        with open(path, "r") as f:
            content = f.read()
        
        # Replace old FOUC script with new one
        if old_script in content:
            content = content.replace(old_script, new_script)
        else:
            # Maybe it is slightly different, let's use regex
            content = re.sub(r'<script>!function\(\)\{var t=localStorage\.getItem\("c2gno\.theme"\).*?</script>', new_script, content)
            
        with open(path, "w") as f:
            f.write(content)

# 2. Update app.js
app_js_path = os.path.join(FRONTEND_DIR, "app.js")
with open(app_js_path, "r") as f:
    app_js = f.read()
app_js = app_js.replace('document.body.dataset.theme = state.theme;', 'document.documentElement.dataset.theme = state.theme;')
app_js = app_js.replace('document.documentElement.setAttribute("data-theme-init", state.theme);', '')
with open(app_js_path, "w") as f:
    f.write(app_js)

# 3. Update exhibition.js
exh_js_path = os.path.join(FRONTEND_DIR, "exhibition.js")
with open(exh_js_path, "r") as f:
    exh_js = f.read()
exh_js = exh_js.replace('document.body.dataset.theme = state.theme;', 'document.documentElement.dataset.theme = state.theme;')
exh_js = exh_js.replace('document.documentElement.setAttribute("data-theme-init", state.theme);', '')

# Restore hamburger in exhibition.js HTML
hamburger_html = """      <a class="site-mark" href="/" aria-label="c2gno home">
        <img class="logo logo-light" src="/logo_black.png" alt="c2gno" />
        <img class="logo logo-dark" src="/logo_white.png" alt="c2gno" />
      </a>
      <button class="hamburger" id="hamburger" aria-label="Open menu" aria-expanded="false">
        <span class="hamburger-bar"></span>
        <span class="hamburger-bar"></span>
        <span class="hamburger-bar"></span>
      </button>
      <nav class="site-nav">"""

old_nav_html = """      <a class="site-mark" href="/" aria-label="c2gno home">
        <img class="logo logo-light" src="/logo_black.png" alt="c2gno" />
        <img class="logo logo-dark" src="/logo_white.png" alt="c2gno" />
      </a>
      <nav class="site-nav">"""

if old_nav_html in exh_js:
    exh_js = exh_js.replace(old_nav_html, hamburger_html)

# Adjust title padding in exhibition.js
exh_js = exh_js.replace('<h1>${escapeHtml(title)}</h1>', '<h1 style="padding: 10px 0; margin: 0;">${escapeHtml(title)}</h1>')

# Add setupHamburger to exhibition.js
hamburger_code = """
function setupHamburger() {
  const btn = qs("#hamburger");
  const nav = qs("#site-nav");
  if (!btn || !nav) return;

  function openMenu() {
    document.body.classList.add("nav-open");
    btn.setAttribute("aria-expanded", "true");
    btn.setAttribute("aria-label", "메뉴 닫기");
  }
  function closeMenu() {
    document.body.classList.remove("nav-open");
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-label", "메뉴 열기");
  }
  function toggleMenu() {
    if (document.body.classList.contains("nav-open")) closeMenu();
    else openMenu();
  }

  btn.addEventListener("click", toggleMenu);

  nav.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", closeMenu);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("nav-open")) closeMenu();
  });

  document.addEventListener("click", (e) => {
    if (
      document.body.classList.contains("nav-open") &&
      !e.target.closest("#site-nav") &&
      !e.target.closest("#hamburger")
    ) {
      closeMenu();
    }
  });
}
"""

if "setupHamburger()" not in exh_js:
    exh_js += hamburger_code
    # And call it in init()
    exh_js = exh_js.replace('bindPageActions();', 'bindPageActions();\n  setupHamburger();')

with open(exh_js_path, "w") as f:
    f.write(exh_js)

print("Done updates!")
