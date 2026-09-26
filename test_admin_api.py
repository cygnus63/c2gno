#!/usr/bin/env python3
"""
c2gno Admin API Comprehensive Test Suite
Tests all admin features via direct API calls to the running backend.
"""
import requests
import json
import os
import tempfile
from pathlib import Path
from PIL import Image
import io

BASE = "http://localhost:8920"
RESULTS = []

def log(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    RESULTS.append({"name": name, "status": status, "detail": detail})
    icon = "✅" if passed else "❌"
    print(f"{icon} [{status}] {name}" + (f" — {detail}" if detail else ""))

def api(method, path, token=None, **kwargs):
    headers = kwargs.pop("headers", {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = getattr(requests, method)(f"{BASE}{path}", headers=headers, **kwargs)
    return r

# ─── 1. LOGIN ────────────────────────────────────────────────────────────────
print("\n══ 1. 로그인 테스트 ══")

# 1-1. Wrong credentials
r = api("post", "/api/admin/auth/login", json={"email":"admin@example.com","password":"wrong"})
log("로그인 실패 (잘못된 비밀번호)", r.status_code == 401 or r.status_code == 400,
    f"status={r.status_code}")

# 1-2. Missing fields
r = api("post", "/api/admin/auth/login", json={"email":"admin@example.com"})
log("로그인 실패 (필드 누락)", r.status_code in (400, 422),
    f"status={r.status_code}")

# 1-3. Correct credentials
r = api("post", "/api/admin/auth/login",
        json={"email":"admin@example.com","password":"change-me-now"})
ok = r.status_code == 200 and "access_token" in r.json()
log("로그인 성공 (올바른 자격증명)", ok, f"status={r.status_code}")
TOKEN = r.json().get("access_token", "") if ok else ""

# 1-4. Token type check
if TOKEN:
    token_type = r.json().get("token_type", "")
    log("토큰 타입 확인 (bearer)", token_type.lower() == "bearer", f"token_type={token_type}")

# ─── 2. /me ENDPOINT ─────────────────────────────────────────────────────────
print("\n══ 2. 인증 확인 (/me) ══")

r = api("get", "/api/admin/me", token=TOKEN)
ok = r.status_code == 200 and "email" in r.json()
log("/me 인증 성공", ok, f"email={r.json().get('email','')}")

r_unauth = api("get", "/api/admin/me")
log("/me 미인증 접근 차단", r_unauth.status_code in (401, 403),
    f"status={r_unauth.status_code}")

# ─── 3. EXHIBITION LIST ───────────────────────────────────────────────────────
print("\n══ 3. 전시 목록 조회 ══")

r = api("get", "/api/admin/exhibitions", token=TOKEN)
ok = r.status_code == 200 and isinstance(r.json(), list)
log("전시 목록 조회 (관리자)", ok, f"count={len(r.json()) if ok else 'N/A'}")

r_pub = api("get", "/api/public/exhibitions")
ok_pub = r_pub.status_code == 200 and isinstance(r_pub.json(), list)
log("전시 목록 조회 (공개 API)", ok_pub, f"count={len(r_pub.json()) if ok_pub else 'N/A'}")

# ─── 4. EXHIBITION CREATE ─────────────────────────────────────────────────────
print("\n══ 4. 전시 생성 ══")

payload = {
    "title_ko": "테스트 전시 [자동생성]",
    "title_en": "Test Exhibition [Auto]",
    "description_ko": "API 테스트용 전시입니다.",
    "description_en": "This is a test exhibition.",
    "slug": "test-auto-created",
    "status": "HIDDEN"
}
r = api("post", "/api/admin/exhibitions", token=TOKEN, json=payload)
ok = r.status_code in (200, 201) and "id" in r.json()
log("전시 생성 성공", ok, f"status={r.status_code}, id={r.json().get('id','?')}")
EX_ID = r.json().get("id") if ok else None

# Duplicate slug test
if EX_ID:
    r2 = api("post", "/api/admin/exhibitions", token=TOKEN, json=payload)
    log("전시 생성 — 중복 slug 처리", r2.status_code in (400, 409, 422),
        f"status={r2.status_code}")

# Create without auth
r_unauth = api("post", "/api/admin/exhibitions",
               json={"title_ko":"Hack","title_en":"Hack","slug":"hack","status":"HIDDEN"})
log("전시 생성 — 미인증 차단", r_unauth.status_code in (401, 403),
    f"status={r_unauth.status_code}")

# ─── 5. EXHIBITION EDIT ───────────────────────────────────────────────────────
print("\n══ 5. 전시 편집 ══")

if EX_ID:
    r = api("patch", f"/api/admin/exhibitions/{EX_ID}", token=TOKEN,
            json={"title_ko": "테스트 전시 [수정됨]", "title_en": "Test Exhibition [Edited]", "description_ko": "수정된 설명"})
    ok = r.status_code == 200
    updated_title = r.json().get("title_ko","") if ok else ""
    log("전시 제목/설명 수정", ok and "수정됨" in updated_title,
        f"status={r.status_code}, title_ko={updated_title}")

    # Edit non-existent exhibition
    r_404 = api("patch", "/api/admin/exhibitions/99999", token=TOKEN,
                json={"title_ko":"ghost"})
    log("전시 수정 — 존재하지 않는 ID 처리", r_404.status_code in (404, 422),
        f"status={r_404.status_code}")

# ─── 6. EXHIBITION STATUS CHANGE ─────────────────────────────────────────────
print("\n══ 6. 전시 상태 변경 ══")

if EX_ID:
    for new_status in ["ACTIVE", "ENDED", "HIDDEN"]:
        r = api("patch", f"/api/admin/exhibitions/{EX_ID}/status", token=TOKEN,
                json={"status": new_status})
        ok = r.status_code == 200
        actual = r.json().get("status","") if ok else ""
        log(f"전시 상태 → {new_status}", ok and actual == new_status,
            f"status={r.status_code}, actual={actual}")

    # Invalid status
    r_bad = api("patch", f"/api/admin/exhibitions/{EX_ID}/status", token=TOKEN,
                json={"status": "INVALID_STATUS"})
    log("전시 상태 변경 — 잘못된 값 처리", r_bad.status_code in (400, 422),
        f"status={r_bad.status_code}")

# ─── 7. PHOTO UPLOAD ─────────────────────────────────────────────────────────
print("\n══ 7. 사진 업로드 ══")

PHOTO_ID = None
if EX_ID:
    import time

    # Create a small test image in memory
    img = Image.new("RGB", (200, 150), color=(100, 150, 200))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    r = api("post", f"/api/admin/exhibitions/{EX_ID}/photos", token=TOKEN,
            files={"files": ("test_photo.jpg", buf, "image/jpeg")})
    ok = r.status_code in (200, 201, 202)
    resp_data = r.json() if ok else {}
    if isinstance(resp_data, list):
        photo_obj = resp_data[0] if resp_data else {}
    else:
        photo_obj = resp_data
    PHOTO_ID = photo_obj.get("photo_id")
    
    # Poll until READY
    ready_verified = False
    if PHOTO_ID:
        for _ in range(15):
            r_check = api("get", f"/api/admin/photos/{PHOTO_ID}/status", token=TOKEN)
            if r_check.status_code == 200 and r_check.json().get("processing_status") == "READY":
                ready_verified = True
                break
            time.sleep(0.5)

    log("사진 업로드 성공 (JPEG)", ok and PHOTO_ID is not None and ready_verified,
        f"status={r.status_code}, photo_id={PHOTO_ID}, ready={ready_verified}")

    # Upload non-image file (should be accepted with 202, but background job must mark it FAILED)
    r_bad = api("post", f"/api/admin/exhibitions/{EX_ID}/photos", token=TOKEN,
                files={"files": ("test.txt", b"not an image", "text/plain")})
    ok_bad = r_bad.status_code in (200, 201, 202)
    bad_photo_id = None
    if ok_bad:
        resp_bad = r_bad.json()
        bad_photo_obj = resp_bad[0] if isinstance(resp_bad, list) else resp_bad
        bad_photo_id = bad_photo_obj.get("photo_id")
    
    failed_verified = False
    if bad_photo_id:
        for _ in range(15):
            r_check = api("get", f"/api/admin/photos/{bad_photo_id}/status", token=TOKEN)
            if r_check.status_code == 200 and r_check.json().get("processing_status") == "FAILED":
                failed_verified = True
                break
            time.sleep(0.5)

    log("사진 업로드 — 비이미지 파일 거부 (FAILED 상태 변환 확인)", ok_bad and failed_verified,
        f"status={r_bad.status_code}, photo_id={bad_photo_id}, failed={failed_verified}")

    # Upload without auth
    buf.seek(0)
    r_unauth = api("post", f"/api/admin/exhibitions/{EX_ID}/photos",
                   files={"files": ("test_photo.jpg", buf, "image/jpeg")})
    log("사진 업로드 — 미인증 차단", r_unauth.status_code in (401, 403),
        f"status={r_unauth.status_code}")

# ─── 8. PHOTO LIST ───────────────────────────────────────────────────────────
print("\n══ 8. 사진 목록 조회 ══")

if EX_ID:
    # Notice: In the current backend API, to get the list of photos inside an exhibition,
    # we get the exhibition details which includes the serialize_photo list.
    # The endpoint /api/admin/exhibitions/{exhibition_id} has this data.
    r = api("get", f"/api/admin/exhibitions/{EX_ID}", token=TOKEN)
    ok = r.status_code == 200
    photos_list = r.json().get("photos", []) if ok else []
    log("전시 내 사진 목록 조회", ok and isinstance(photos_list, list), f"count={len(photos_list)}")

# ─── 9. PUBLIC FEED ──────────────────────────────────────────────────────────
print("\n══ 9. 공개 피드 조회 ══")

r = api("get", "/api/public/feed")
ok = r.status_code == 200
log("공개 피드 조회", ok, f"status={r.status_code}")

r_cursor = api("get", "/api/public/feed?cursor=0&limit=5")
ok2 = r_cursor.status_code == 200
log("공개 피드 페이지네이션 (cursor)", ok2, f"status={r_cursor.status_code}")

# ─── 10. PHOTO DELETE ────────────────────────────────────────────────────────
print("\n══ 10. 사진 삭제 ══")

if PHOTO_ID:
    r = api("delete", f"/api/admin/photos/{PHOTO_ID}", token=TOKEN)
    ok = r.status_code in (200, 204)
    log("사진 삭제 성공", ok, f"status={r.status_code}")

    # Delete again (should 404)
    r2 = api("delete", f"/api/admin/photos/{PHOTO_ID}", token=TOKEN)
    log("사진 삭제 — 이미 삭제된 항목 처리", r2.status_code in (404, 400),
        f"status={r2.status_code}")

    # Delete without auth
    r_unauth = api("delete", f"/api/admin/photos/{PHOTO_ID}")
    log("사진 삭제 — 미인증 차단", r_unauth.status_code in (401, 403),
        f"status={r_unauth.status_code}")

# ─── 11. EXHIBITION DELETE ────────────────────────────────────────────────────
print("\n══ 11. 전시 삭제 ══")

if EX_ID:
    # Delete without auth
    r_unauth = api("delete", f"/api/admin/exhibitions/{EX_ID}")
    log("전시 삭제 — 미인증 차단", r_unauth.status_code in (401, 403),
        f"status={r_unauth.status_code}")

    r = api("delete", f"/api/admin/exhibitions/{EX_ID}", token=TOKEN)
    ok = r.status_code in (200, 204)
    log("전시 삭제 성공", ok, f"status={r.status_code}")

    # Verify deleted
    r_check = api("get", f"/api/admin/exhibitions/{EX_ID}", token=TOKEN)
    log("전시 삭제 확인 (조회 시 404)", r_check.status_code == 404,
        f"status={r_check.status_code}")

# ─── 12. PUBLIC CONFIG ────────────────────────────────────────────────────────
print("\n══ 12. 공개 설정 API ══")

r = api("get", "/api/public/config")
ok = r.status_code == 200
log("공개 설정 조회 (/api/public/config)", ok, f"status={r.status_code}")

# ─── SUMMARY ─────────────────────────────────────────────────────────────────
print("\n" + "═"*60)
passed = sum(1 for r in RESULTS if r["status"] == "PASS")
failed = sum(1 for r in RESULTS if r["status"] == "FAIL")
total = len(RESULTS)
print(f"총 {total}개 테스트 | ✅ 통과: {passed} | ❌ 실패: {failed}")
print("═"*60)

# Save results to JSON
import os
out_path = os.path.expanduser("~/test_results.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, ensure_ascii=False, indent=2)
print(f"결과 저장: {out_path}")
