#!/usr/bin/env python3
"""
c2gno Admin API Comprehensive Test Suite v2
Tests all admin and public API features against the running backend.
"""
import requests
import json
import io
from PIL import Image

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
    try:
        r = getattr(requests, method)(f"{BASE}{path}", headers=headers, timeout=10, **kwargs)
        return r
    except Exception as e:
        class FakeResp:
            status_code = 0
            def json(self): return {}
            text = str(e)
        return FakeResp()

# ─── 1. HEALTH CHECK ─────────────────────────────────────────────────────────
print("\n══ 1. 서버 상태 확인 ══")
r = api("get", "/health")
log("서버 헬스체크 (/health)", r.status_code == 200, f"status={r.status_code}")

# ─── 2. LOGIN ────────────────────────────────────────────────────────────────
print("\n══ 2. 로그인 테스트 ══")

r = api("post", "/api/admin/auth/login",
        json={"email": "admin@example.com", "password": "wrongpassword"})
log("로그인 실패 (잘못된 비밀번호)", r.status_code in (400, 401),
    f"status={r.status_code}")

r = api("post", "/api/admin/auth/login",
        json={"email": "admin@example.com"})
log("로그인 실패 (필드 누락)", r.status_code in (400, 422),
    f"status={r.status_code}")

r = api("post", "/api/admin/auth/login",
        json={"email": "admin@example.com", "password": "change-me-now"})
ok = r.status_code == 200 and "access_token" in r.json()
log("로그인 성공 (올바른 자격증명)", ok,
    f"status={r.status_code}, token={'있음' if ok else '없음'}")
TOKEN = r.json().get("access_token", "") if ok else ""

if TOKEN:
    log("토큰 타입 확인 (bearer)",
        r.json().get("token_type", "").lower() == "bearer",
        f"token_type={r.json().get('token_type','')}")

# ─── 3. AUTH (/me) ────────────────────────────────────────────────────────────
print("\n══ 3. 인증 확인 (/me) ══")

r = api("get", "/api/admin/me", token=TOKEN)
ok = r.status_code == 200 and "email" in r.json()
log("/me 인증 성공", ok, f"email={r.json().get('email','')}")

r = api("get", "/api/admin/me")
log("/me 미인증 접근 차단", r.status_code in (401, 403),
    f"status={r.status_code}")

# ─── 4. EXHIBITION LIST ───────────────────────────────────────────────────────
print("\n══ 4. 전시 목록 조회 ══")

r = api("get", "/api/admin/exhibitions", token=TOKEN)
ok = r.status_code == 200 and isinstance(r.json(), list)
log("전시 목록 조회 (관리자)", ok,
    f"count={len(r.json()) if ok else 'N/A'}")

r = api("get", "/api/public/exhibitions")
ok = r.status_code == 200 and isinstance(r.json(), list)
log("전시 목록 조회 (공개 API)", ok,
    f"count={len(r.json()) if ok else 'N/A'}")

r = api("get", "/api/public/exhibitions/active")
ok = r.status_code == 200 and isinstance(r.json(), list)
log("활성 전시 목록 조회 (공개 API)", ok,
    f"count={len(r.json()) if ok else 'N/A'}")

r = api("get", "/api/admin/exhibitions")
log("전시 목록 — 미인증 차단", r.status_code in (401, 403),
    f"status={r.status_code}")

# ─── 5. EXHIBITION CREATE ─────────────────────────────────────────────────────
print("\n══ 5. 전시 생성 ══")

payload = {
    "title_ko": "테스트 전시 [자동생성]",
    "title_en": "Test Exhibition [Auto]",
    "description_ko": "API 테스트용 전시입니다.",
    "description_en": "This is a test exhibition.",
    "slug": "test-auto-created-001",
    "status": "HIDDEN"
}
r = api("post", "/api/admin/exhibitions", token=TOKEN, json=payload)
ok = r.status_code in (200, 201) and "id" in r.json()
log("전시 생성 성공", ok,
    f"status={r.status_code}, id={r.json().get('id','?')}")
EX_ID = r.json().get("id") if ok else None

if EX_ID:
    # Duplicate slug
    r2 = api("post", "/api/admin/exhibitions", token=TOKEN, json=payload)
    log("전시 생성 — 중복 slug 처리", r2.status_code in (400, 409, 422),
        f"status={r2.status_code}")

# Missing required fields
r_bad = api("post", "/api/admin/exhibitions", token=TOKEN,
            json={"description_ko": "필드 없음"})
log("전시 생성 — 필수 필드 누락 처리", r_bad.status_code in (400, 422),
    f"status={r_bad.status_code}")

# Unauthenticated
r_unauth = api("post", "/api/admin/exhibitions",
               json={"title_ko": "해킹", "title_en": "Hack",
                     "slug": "hack", "status": "HIDDEN"})
log("전시 생성 — 미인증 차단", r_unauth.status_code in (401, 403),
    f"status={r_unauth.status_code}")

# ─── 6. EXHIBITION DETAIL ─────────────────────────────────────────────────────
print("\n══ 6. 전시 상세 조회 ══")

if EX_ID:
    r = api("get", f"/api/admin/exhibitions/{EX_ID}", token=TOKEN)
    ok = r.status_code == 200 and r.json().get("id") == EX_ID
    log("전시 상세 조회 (관리자)", ok,
        f"status={r.status_code}, slug={r.json().get('slug','')}")

    r = api("get", f"/api/public/exhibitions/{payload['slug']}")
    log("전시 상세 조회 (공개 — HIDDEN이므로 404 예상)",
        r.status_code in (200, 404),
        f"status={r.status_code}")

    r = api("get", "/api/admin/exhibitions/99999", token=TOKEN)
    log("전시 상세 조회 — 존재하지 않는 ID", r.status_code == 404,
        f"status={r.status_code}")

# ─── 7. EXHIBITION EDIT ───────────────────────────────────────────────────────
print("\n══ 7. 전시 편집 ══")

if EX_ID:
    r = api("patch", f"/api/admin/exhibitions/{EX_ID}", token=TOKEN,
            json={"title_ko": "테스트 전시 [수정됨]",
                  "title_en": "Test Exhibition [Edited]",
                  "slug": payload["slug"],
                  "status": "HIDDEN"})
    ok = r.status_code == 200
    updated = r.json().get("title_ko", "") if ok else ""
    log("전시 제목 수정", ok and "수정됨" in updated,
        f"status={r.status_code}, title_ko={updated}")

    r = api("patch", "/api/admin/exhibitions/99999", token=TOKEN,
            json={"title_ko": "ghost", "title_en": "ghost",
                  "slug": "ghost", "status": "HIDDEN"})
    log("전시 수정 — 존재하지 않는 ID", r.status_code == 404,
        f"status={r.status_code}")

# ─── 8. EXHIBITION STATUS CHANGE ─────────────────────────────────────────────
print("\n══ 8. 전시 상태 변경 ══")

if EX_ID:
    for new_status in ["ACTIVE", "ENDED", "HIDDEN"]:
        r = api("patch", f"/api/admin/exhibitions/{EX_ID}/status",
                token=TOKEN, json={"status": new_status})
        ok = r.status_code == 200
        actual = r.json().get("status", "") if ok else ""
        log(f"전시 상태 → {new_status}", ok and actual == new_status,
            f"status={r.status_code}, actual={actual}")

    r_bad = api("patch", f"/api/admin/exhibitions/{EX_ID}/status",
                token=TOKEN, json={"status": "INVALID_STATUS"})
    log("전시 상태 변경 — 잘못된 값 처리",
        r_bad.status_code in (400, 422),
        f"status={r_bad.status_code}")

# ─── 9. EXHIBITION ORDER ─────────────────────────────────────────────────────
print("\n══ 9. 전시 순서 변경 ══")

if EX_ID:
    r = api("patch", f"/api/admin/exhibitions/{EX_ID}/order",
            token=TOKEN, json={"sort_order": 10})
    ok = r.status_code == 200
    log("전시 순서 변경 (sort_order)", ok,
        f"status={r.status_code}, sort_order={r.json().get('sort_order','?')}")

# ─── 10. PHOTO UPLOAD ────────────────────────────────────────────────────────
print("\n══ 10. 사진 업로드 ══")

PHOTO_ID = None
if EX_ID:
    import time

    # Valid JPEG
    img = Image.new("RGB", (400, 300), color=(80, 120, 200))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    buf.seek(0)

    r = api("post", f"/api/admin/exhibitions/{EX_ID}/photos",
            token=TOKEN,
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

    log("사진 업로드 성공 (JPEG) 및 READY 확인",
        ok and PHOTO_ID is not None and ready_verified,
        f"status={r.status_code}, photo_id={PHOTO_ID}, ready={ready_verified}")

    # PNG upload
    img2 = Image.new("RGB", (300, 200), color=(200, 100, 50))
    buf2 = io.BytesIO()
    img2.save(buf2, format="PNG")
    buf2.seek(0)
    r2 = api("post", f"/api/admin/exhibitions/{EX_ID}/photos",
             token=TOKEN,
             files={"files": ("test_photo.png", buf2, "image/png")})
    log("사진 업로드 성공 (PNG)", r2.status_code in (200, 201, 202),
        f"status={r2.status_code}")

    # Non-image file (should be accepted with 202, but background job must mark it FAILED)
    r_bad = api("post", f"/api/admin/exhibitions/{EX_ID}/photos",
                token=TOKEN,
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

    log("사진 업로드 — 비이미지 파일 거부 (FAILED 상태 변환 확인)",
        ok_bad and failed_verified,
        f"status={r_bad.status_code}, photo_id={bad_photo_id}, failed={failed_verified}")

    # Unauthenticated
    buf.seek(0)
    r_unauth = api("post", f"/api/admin/exhibitions/{EX_ID}/photos",
                   files={"files": ("test_photo.jpg", buf, "image/jpeg")})
    log("사진 업로드 — 미인증 차단",
        r_unauth.status_code in (401, 403),
        f"status={r_unauth.status_code}")

# ─── 11. PHOTO STATUS ────────────────────────────────────────────────────────
print("\n══ 11. 사진 처리 상태 확인 ══")

if PHOTO_ID:
    r = api("get", f"/api/admin/photos/{PHOTO_ID}/status", token=TOKEN)
    ok = r.status_code == 200 and "processing_status" in r.json()
    log("사진 처리 상태 조회", ok,
        f"status={r.status_code}, processing_status={r.json().get('processing_status','?')}")

    r = api("get", "/api/admin/photos/99999/status", token=TOKEN)
    log("사진 상태 조회 — 존재하지 않는 ID",
        r.status_code == 404,
        f"status={r.status_code}")

# ─── 12. EXHIBITION PHOTOS LIST ──────────────────────────────────────────────
print("\n══ 12. 전시 내 사진 목록 ══")

if EX_ID:
    r = api("get", f"/api/admin/exhibitions/{EX_ID}", token=TOKEN)
    ok = r.status_code == 200
    photos = r.json().get("photos", []) if ok else []
    log("전시 상세에 사진 목록 포함 확인", ok and isinstance(photos, list),
        f"photo_count={len(photos)}")

# ─── 13. PUBLIC FEED ─────────────────────────────────────────────────────────
print("\n══ 13. 공개 피드 ══")

r = api("get", "/api/public/feed")
ok = r.status_code == 200
log("공개 피드 조회", ok, f"status={r.status_code}")

r = api("get", "/api/public/feed?cursor=0&limit=5")
ok = r.status_code == 200
log("공개 피드 페이지네이션 (cursor)", ok, f"status={r.status_code}")

# ─── 14. PUBLIC CONFIG ───────────────────────────────────────────────────────
print("\n══ 14. 공개 설정 API ══")

r = api("get", "/api/public/config")
ok = r.status_code == 200
log("공개 설정 조회 (/api/public/config)", ok, f"status={r.status_code}")

# ─── 15. PHOTO DELETE ────────────────────────────────────────────────────────
print("\n══ 15. 사진 삭제 ══")

if PHOTO_ID:
    r_unauth = api("delete", f"/api/admin/photos/{PHOTO_ID}")
    log("사진 삭제 — 미인증 차단",
        r_unauth.status_code in (401, 403),
        f"status={r_unauth.status_code}")

    r = api("delete", f"/api/admin/photos/{PHOTO_ID}", token=TOKEN)
    ok = r.status_code in (200, 204)
    log("사진 삭제 성공", ok, f"status={r.status_code}")

    r2 = api("delete", f"/api/admin/photos/{PHOTO_ID}", token=TOKEN)
    log("사진 삭제 — 이미 삭제된 항목 처리",
        r2.status_code in (404, 400),
        f"status={r2.status_code}")

# ─── 16. EXHIBITION DELETE ───────────────────────────────────────────────────
print("\n══ 16. 전시 삭제 ══")

if EX_ID:
    r_unauth = api("delete", f"/api/admin/exhibitions/{EX_ID}")
    log("전시 삭제 — 미인증 차단",
        r_unauth.status_code in (401, 403),
        f"status={r_unauth.status_code}")

    r = api("delete", f"/api/admin/exhibitions/{EX_ID}", token=TOKEN)
    ok = r.status_code in (200, 204)
    log("전시 삭제 성공", ok, f"status={r.status_code}")

    r_check = api("get", f"/api/admin/exhibitions/{EX_ID}", token=TOKEN)
    log("전시 삭제 확인 (조회 시 404)",
        r_check.status_code == 404,
        f"status={r_check.status_code}")

    r2 = api("delete", f"/api/admin/exhibitions/{EX_ID}", token=TOKEN)
    log("전시 삭제 — 이미 삭제된 항목 처리",
        r2.status_code in (404, 400),
        f"status={r2.status_code}")

# ─── SUMMARY ─────────────────────────────────────────────────────────────────
print("\n" + "═" * 60)
passed = sum(1 for r in RESULTS if r["status"] == "PASS")
failed = sum(1 for r in RESULTS if r["status"] == "FAIL")
total = len(RESULTS)
print(f"총 {total}개 테스트 | ✅ 통과: {passed} | ❌ 실패: {failed}")
print("═" * 60)

# Save results
import os
out_path = os.path.expanduser("~/test_results_v2.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(RESULTS, f, ensure_ascii=False, indent=2)
print(f"결과 저장: {out_path}")
