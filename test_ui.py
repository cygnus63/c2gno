"""Opt-in browser smoke tests. Use an isolated QA instance and test credentials."""
import os

import pytest

BASE_URL = os.getenv("C2GNO_UI_TEST_BASE_URL", "").rstrip("/")
if not BASE_URL:
    pytest.skip("Set C2GNO_UI_TEST_BASE_URL to an isolated QA instance", allow_module_level=True)

playwright = pytest.importorskip("playwright.sync_api")
Page, expect = playwright.Page, playwright.expect
EMAIL = os.getenv("C2GNO_UI_TEST_EMAIL", "")
PASSWORD = os.getenv("C2GNO_UI_TEST_PASSWORD", "")


def test_visitor_home(page: Page):
    page.goto(BASE_URL + "/")
    expect(page.locator("body")).to_be_visible()


def test_visitor_gallery(page: Page):
    page.goto(BASE_URL + "/gallery.html")
    expect(page.locator("body")).to_be_visible()


@pytest.mark.skipif(not (EMAIL and PASSWORD), reason="Set test-only UI credentials to enable login check")
def test_admin_login(page: Page):
    page.goto(BASE_URL + "/admin/")
    page.fill('input[type="email"]', EMAIL)
    page.fill('input[type="password"]', PASSWORD)
    page.click('button[type="submit"]')
    page.wait_for_url("**/dashboard.html")
    expect(page.locator("#dashboard-panel")).to_be_visible()
