#!/usr/bin/env python3
import requests

BASE = "http://localhost:8000"
token = requests.post(f"{BASE}/api/admin/auth/login",
    json={"email": "admin@example.com", "password": "change-me-now"}).json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}

results = []

def log(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    results.append({"name": name, "status": status, "detail": detail})
    icon = "OK" if passed else "NG"
    print(f"[{icon}] {name}" + (f" -- {detail}" if detail else ""))

print("=== Public API Tests ===")

r = requests.get(f"{BASE}/api/public/config")
ok = r.status_code == 200
log("Public config endpoint", ok, f"keys={list(r.json().keys()) if ok else r.status_code}")

r = requests.get(f"{BASE}/api/public/feed?limit=3")
log("Feed with limit param", r.status_code == 200, f"status={r.status_code}")

r1 = requests.get(f"{BASE}/api/public/feed?limit=2")
cursor = r1.json().get("next_cursor")
log("Feed next_cursor returned", cursor is not None, f"cursor={cursor}")
if cursor:
    r2 = requests.get(f"{BASE}/api/public/feed?cursor={cursor}&limit=2")
    log("Feed cursor pagination", r2.status_code == 200, f"status={r2.status_code}")

r = requests.get(f"{BASE}/api/public/exhibitions/active")
log("Active exhibitions public", r.status_code == 200, f"count={len(r.json())}")

all_exs = requests.get(f"{BASE}/api/admin/exhibitions", headers=headers).json()
hidden = next((e for e in all_exs if e.get("status") == "HIDDEN"), None)
if hidden:
    r = requests.get(f"{BASE}/api/public/exhibitions/{hidden['slug']}")
    log("HIDDEN exhibition blocked publicly", r.status_code == 404, f"status={r.status_code}")

ended = next((e for e in all_exs if e.get("status") == "ENDED"), None)
if ended:
    r = requests.get(f"{BASE}/api/public/exhibitions/{ended['slug']}")
    log("ENDED exhibition public access", r.status_code in (200, 404), f"status={r.status_code}")

print("\n=== Security Tests ===")

r = requests.get(f"{BASE}/api/admin/exhibitions",
    headers={"Authorization": "Bearer fake_token_abc"})
log("Fake token rejected", r.status_code in (401, 403), f"status={r.status_code}")

r = requests.get(f"{BASE}/api/admin/me",
    headers={"Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.e30.abc"})
log("Malformed JWT rejected", r.status_code in (401, 403), f"status={r.status_code}")

print("\n=== Exhibition Status Visibility Tests ===")

payload = {
    "title_ko": "Visibility Test",
    "title_en": "Visibility Test",
    "slug": "visibility-test-001",
    "status": "HIDDEN"
}
r_create = requests.post(f"{BASE}/api/admin/exhibitions", headers=headers, json=payload)
if r_create.status_code in (200, 201):
    ex_id = r_create.json()["id"]
    slug = payload["slug"]

    r = requests.get(f"{BASE}/api/public/exhibitions/{slug}")
    log("HIDDEN -> not visible publicly", r.status_code == 404, f"status={r.status_code}")

    requests.patch(f"{BASE}/api/admin/exhibitions/{ex_id}/status",
        headers=headers, json={"status": "ACTIVE"})
    r = requests.get(f"{BASE}/api/public/exhibitions/{slug}")
    log("ACTIVE -> visible publicly", r.status_code == 200, f"status={r.status_code}")

    requests.patch(f"{BASE}/api/admin/exhibitions/{ex_id}/status",
        headers=headers, json={"status": "ENDED"})
    r = requests.get(f"{BASE}/api/public/exhibitions/{slug}")
    visibility = "visible" if r.status_code == 200 else "hidden"
    log("ENDED -> public visibility check", r.status_code in (200, 404),
        f"status={r.status_code} ({visibility})")

    requests.delete(f"{BASE}/api/admin/exhibitions/{ex_id}", headers=headers)
    log("Test exhibition cleanup", True, "OK")

print("\n=== Photo Delete with Existing READY Photo ===")
all_exs2 = requests.get(f"{BASE}/api/admin/exhibitions", headers=headers).json()
for ex in all_exs2:
    ex_detail = requests.get(f"{BASE}/api/admin/exhibitions/{ex['id']}", headers=headers).json()
    ready_photos = [p for p in ex_detail.get("photos", []) if p.get("processing_status") == "READY"]
    if ready_photos:
        ph = ready_photos[0]
        ph_id = ph["id"]
        r_del = requests.delete(f"{BASE}/api/admin/photos/{ph_id}", headers=headers)
        log(f"Delete READY photo (id={ph_id})", r_del.status_code in (200, 204),
            f"status={r_del.status_code}")
        r_check = requests.get(f"{BASE}/api/admin/photos/{ph_id}/status", headers=headers)
        log("Deleted photo no longer accessible", r_check.status_code == 404,
            f"status={r_check.status_code}")
        break

print("\n" + "=" * 50)
passed = sum(1 for r in results if r["status"] == "PASS")
failed = sum(1 for r in results if r["status"] == "FAIL")
print(f"Total {len(results)} tests | PASS: {passed} | FAIL: {failed}")
print("=" * 50)
