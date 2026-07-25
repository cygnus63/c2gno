#!/usr/bin/env python3
"""Test photo upload with a proper JPEG image using the correct 'files' field."""
import io
import time
import requests
from PIL import Image

BASE = "http://localhost:8000"

# Login
token = requests.post(f"{BASE}/api/admin/auth/login",
    json={"email": "admin@example.com", "password": "change-me-now"}).json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}

# Get first exhibition
exs = requests.get(f"{BASE}/api/admin/exhibitions", headers=headers).json()
if not exs:
    print("No exhibitions found — creating one")
    r = requests.post(f"{BASE}/api/admin/exhibitions", headers=headers,
        json={"title_ko": "업로드 테스트", "title_en": "Upload Test", "slug": "upload-test-proper", "status": "HIDDEN"})
    ex_id = r.json()["id"]
else:
    ex_id = exs[0]["id"]

print(f"Using exhibition id={ex_id}")

# Create a proper JPEG with gradient content (not a solid color)
img = Image.new("RGB", (400, 300))
pixels = []
for y in range(300):
    for x in range(400):
        r_val = int((x / 400) * 255)
        g_val = int((y / 300) * 255)
        b_val = 128
        pixels.append((r_val, g_val, b_val))
img.putdata(pixels)
buf = io.BytesIO()
img.save(buf, format="JPEG", quality=90)
buf.seek(0)
jpeg_bytes = buf.read()

print(f"JPEG size: {len(jpeg_bytes)} bytes")

# Upload using 'files' field (array of files)
r = requests.post(
    f"{BASE}/api/admin/exhibitions/{ex_id}/photos",
    headers=headers,
    files=[("files", ("test_gradient.jpg", io.BytesIO(jpeg_bytes), "image/jpeg"))]
)
print(f"Upload status: {r.status_code}")
if r.status_code not in (200, 201, 202):
    print(f"Upload failed: {r.text}")
    exit(1)

resp = r.json()
print(f"Response: {resp}")

# Handle both single and list responses
if isinstance(resp, list):
    photo_id = resp[0]["id"]
else:
    photo_id = resp.get("id") or resp.get("photo_id")

if not photo_id:
    print("No photo_id returned")
    exit(1)

print(f"Photo id={photo_id}, polling status...")

# Poll for up to 15 seconds
final_status = None
for i in range(15):
    time.sleep(1)
    sr = requests.get(f"{BASE}/api/admin/photos/{photo_id}/status", headers=headers)
    if sr.status_code == 404:
        print(f"  Poll {i+1}: photo not found (404)")
        break
    st = sr.json().get("processing_status")
    print(f"  Poll {i+1}: {st}")
    final_status = st
    if st in ("READY", "FAILED"):
        break

print()
if final_status == "READY":
    print("[OK] Photo upload and processing: PASS (READY)")

    # Now test delete
    print("\n=== Testing DELETE ===")
    r_del = requests.delete(f"{BASE}/api/admin/photos/{photo_id}", headers=headers)
    print(f"Delete status: {r_del.status_code}")
    if r_del.status_code in (200, 204):
        print("[OK] Photo delete: PASS")
        # Verify it's gone
        r_check = requests.get(f"{BASE}/api/admin/photos/{photo_id}/status", headers=headers)
        if r_check.status_code == 404:
            print("[OK] Deleted photo returns 404: PASS")
        else:
            print(f"[NG] Deleted photo still accessible: status={r_check.status_code}")
    else:
        print(f"[NG] Photo delete FAIL: {r_del.status_code} {r_del.text}")
elif final_status == "FAILED":
    print("[NG] Photo processing FAILED — checking backend log for error")
else:
    print(f"[NG] Unexpected final status: {final_status}")
