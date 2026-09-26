#!/usr/bin/env python3
import requests
import io
import time
from PIL import Image

BASE = "http://localhost:8920"
RESULTS = []

def log(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    RESULTS.append({"name": name, "status": status, "detail": detail})
    icon = "✅" if passed else "❌"
    print(f"{icon} [{status}] {name}" + (f" — {detail}" if detail else ""))

# Login
token = requests.post(f"{BASE}/api/admin/auth/login",
    json={"email": "admin@example.com", "password": "change-me-now"}).json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}

# Get first exhibition
exs = requests.get(f"{BASE}/api/admin/exhibitions", headers=headers).json()
ex_id = exs[0]["id"]
print(f"Using exhibition id={ex_id}\n")

print("══ 사진 업로드 상세 테스트 ══")

# Upload JPEG
img = Image.new("RGB", (200, 150), color=(255, 100, 50))
buf = io.BytesIO()
img.save(buf, format="JPEG")
buf.seek(0)
r = requests.post(f"{BASE}/api/admin/exhibitions/{ex_id}/photos",
    headers=headers, files={"files": ("del_test.jpg", buf, "image/jpeg")})
photo_id = r.json().get("photo_id")
log("사진 업로드 (202 Accepted — 비동기 처리)", r.status_code == 202, f"photo_id={photo_id}")

# Poll status
print("  처리 상태 폴링...")
final_status = None
for i in range(8):
    time.sleep(1)
    rs = requests.get(f"{BASE}/api/admin/photos/{photo_id}/status", headers=headers)
    ps = rs.json().get("processing_status", "?")
    print(f"    Poll {i+1}: {ps}")
    if ps in ("READY", "FAILED"):
        final_status = ps
        break
log("사진 처리 상태 폴링 (READY 도달)", final_status == "READY", f"final={final_status}")

# Photo status endpoint
rs = requests.get(f"{BASE}/api/admin/photos/{photo_id}/status", headers=headers)
ok = rs.status_code == 200 and "processing_status" in rs.json()
log("사진 처리 상태 조회 (/status)", ok, f"status={rs.status_code}, processing_status={rs.json().get('processing_status','?')}")

# Non-existent photo status
rs2 = requests.get(f"{BASE}/api/admin/photos/99999/status", headers=headers)
log("사진 상태 조회 — 존재하지 않는 ID", rs2.status_code == 404, f"status={rs2.status_code}")

# Non-image file (txt)
r_bad = requests.post(f"{BASE}/api/admin/exhibitions/{ex_id}/photos",
    headers=headers, files={"files": ("test.txt", b"not an image", "text/plain")})
# Backend accepts all files for async processing — check if it's 202 or 400
log("비이미지 파일 업로드 처리 확인",
    r_bad.status_code in (202, 400, 415, 422),
    f"status={r_bad.status_code} ({'비동기 수락' if r_bad.status_code == 202 else '즉시 거부'})")

# Unauthenticated upload
buf.seek(0)
r_unauth = requests.post(f"{BASE}/api/admin/exhibitions/{ex_id}/photos",
    files={"files": ("test.jpg", buf, "image/jpeg")})
log("사진 업로드 — 미인증 차단", r_unauth.status_code in (401, 403), f"status={r_unauth.status_code}")

print("\n══ 사진 삭제 테스트 ══")

# Unauthenticated delete
r_unauth_del = requests.delete(f"{BASE}/api/admin/photos/{photo_id}")
log("사진 삭제 — 미인증 차단", r_unauth_del.status_code in (401, 403), f"status={r_unauth_del.status_code}")

# Delete photo
rd = requests.delete(f"{BASE}/api/admin/photos/{photo_id}", headers=headers)
log("사진 삭제 성공", rd.status_code in (200, 204), f"status={rd.status_code}")

# Verify deleted
rv = requests.get(f"{BASE}/api/admin/photos/{photo_id}/status", headers=headers)
log("사진 삭제 확인 (조회 시 404)", rv.status_code == 404, f"status={rv.status_code}")

# Double delete
rd2 = requests.delete(f"{BASE}/api/admin/photos/{photo_id}", headers=headers)
log("사진 삭제 — 이미 삭제된 항목 처리", rd2.status_code in (404, 400), f"status={rd2.status_code}")

# Non-existent
rd3 = requests.delete(f"{BASE}/api/admin/photos/99999", headers=headers)
log("사진 삭제 — 존재하지 않는 ID", rd3.status_code in (404, 400), f"status={rd3.status_code}")

print("\n══ 공개 전시 상세 및 OG 테스트 ══")

# Get an active exhibition slug
all_exs = requests.get(f"{BASE}/api/admin/exhibitions", headers=headers).json()
active_ex = next((e for e in all_exs if e.get("status") == "ACTIVE"), None)
if active_ex:
    slug = active_ex["slug"]
    r_pub = requests.get(f"{BASE}/api/public/exhibitions/{slug}")
    log("공개 전시 상세 조회 (ACTIVE)", r_pub.status_code == 200, f"slug={slug}, status={r_pub.status_code}")

    r_og = requests.get(f"{BASE}/api/public/exhibitions/{slug}/og")
    ok_og = r_og.status_code == 200 and "title" in r_og.json()
    log("OG 메타데이터 조회 (/og)", ok_og, f"status={r_og.status_code}")
else:
    print("  (활성 전시 없음 — 공개 전시 상세 테스트 건너뜀)")

# Summary
print("\n" + "═" * 60)
passed = sum(1 for r in RESULTS if r["status"] == "PASS")
failed = sum(1 for r in RESULTS if r["status"] == "FAIL")
print(f"총 {len(RESULTS)}개 테스트 | ✅ 통과: {passed} | ❌ 실패: {failed}")
print("═" * 60)
