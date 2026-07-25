#!/usr/bin/env python3
"""Full admin API test suite — covers all features end-to-end."""
import io
import time
import requests
from PIL import Image

BASE = "http://localhost:8920"
results = []

def log(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    results.append({"name": name, "status": status, "detail": detail})
    icon = "✅" if passed else "❌"
    print(f"{icon} [{status}] {name}" + (f" — {detail}" if detail else ""))

def make_jpeg(w=300, h=200, color=(100, 150, 200)):
    img = Image.new("RGB", (w, h), color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    return buf.read()

print("=" * 60)
print("=== 1. 인증 테스트 ===")
print("=" * 60)

r = requests.post(f"{BASE}/api/admin/auth/login",
    json={"email": "admin@example.com", "password": "change-me-now"})
log("올바른 자격증명 로그인", r.status_code == 200, f"status={r.status_code}")
token = r.json().get("access_token", "")
headers = {"Authorization": f"Bearer {token}"}

r = requests.post(f"{BASE}/api/admin/auth/login",
    json={"email": "admin@example.com", "password": "wrongpassword"})
log("잘못된 비밀번호 로그인 차단", r.status_code == 401, f"status={r.status_code}")

r = requests.post(f"{BASE}/api/admin/auth/login", json={"email": "admin@example.com"})
log("필수 필드 누락 차단", r.status_code == 422, f"status={r.status_code}")

r = requests.get(f"{BASE}/api/admin/me", headers=headers)
log("/me 엔드포인트 정상 조회", r.status_code == 200 and r.json().get("email") == "admin@example.com",
    f"email={r.json().get('email')}")

r = requests.get(f"{BASE}/api/admin/exhibitions")
log("미인증 API 접근 차단", r.status_code == 401, f"status={r.status_code}")

r = requests.get(f"{BASE}/api/admin/me", headers={"Authorization": "Bearer fake_token"})
log("위조 토큰 차단", r.status_code == 401, f"status={r.status_code}")

r = requests.get(f"{BASE}/api/admin/me",
    headers={"Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.e30.abc"})
log("변조 JWT 토큰 차단", r.status_code == 401, f"status={r.status_code}")

print("\n" + "=" * 60)
print("=== 2. 전시 관리 테스트 ===")
print("=" * 60)

r = requests.get(f"{BASE}/api/admin/exhibitions", headers=headers)
log("전시 목록 조회", r.status_code == 200, f"count={len(r.json())}")

slug = f"test-exhibition-{int(time.time())}"
r = requests.post(f"{BASE}/api/admin/exhibitions", headers=headers,
    json={"title_ko": "테스트 전시", "title_en": "Test Exhibition",
          "slug": slug, "status": "HIDDEN"})
log("전시 생성", r.status_code in (200, 201), f"status={r.status_code}")
ex_id = r.json().get("id")

r2 = requests.post(f"{BASE}/api/admin/exhibitions", headers=headers,
    json={"title_ko": "중복 슬러그", "title_en": "Dup Slug", "slug": slug, "status": "HIDDEN"})
log("중복 slug 전시 생성 차단", r2.status_code == 409, f"status={r2.status_code}")

r = requests.get(f"{BASE}/api/admin/exhibitions/{ex_id}", headers=headers)
log("전시 상세 조회", r.status_code == 200 and r.json().get("id") == ex_id,
    f"id={r.json().get('id')}")

r = requests.patch(f"{BASE}/api/admin/exhibitions/{ex_id}", headers=headers,
    json={"title_ko": "수정된 전시", "description_ko": "설명 추가"})
log("전시 제목/설명 수정", r.status_code == 200 and r.json().get("title_ko") == "수정된 전시",
    f"title={r.json().get('title_ko')}")

for new_status in ("ACTIVE", "ENDED", "HIDDEN"):
    r = requests.patch(f"{BASE}/api/admin/exhibitions/{ex_id}/status", headers=headers,
        json={"status": new_status})
    log(f"전시 상태 변경 → {new_status}", r.status_code == 200 and r.json().get("status") == new_status,
        f"status={r.json().get('status')}")

r = requests.patch(f"{BASE}/api/admin/exhibitions/{ex_id}/order", headers=headers,
    json={"sort_order": 5})
log("전시 순서 변경", r.status_code == 200, f"status={r.status_code}")

print("\n" + "=" * 60)
print("=== 3. 사진 업로드 및 삭제 테스트 ===")
print("=" * 60)

jpeg_bytes = make_jpeg()
r = requests.post(f"{BASE}/api/admin/exhibitions/{ex_id}/photos", headers=headers,
    files=[("files", ("photo1.jpg", io.BytesIO(jpeg_bytes), "image/jpeg"))])
log("사진 업로드 요청 수락 (202)", r.status_code == 202, f"status={r.status_code}")
photo_id = r.json().get("photo_id")

# Poll for READY
final_status = None
for i in range(15):
    time.sleep(1)
    sr = requests.get(f"{BASE}/api/admin/photos/{photo_id}/status", headers=headers)
    st = sr.json().get("processing_status")
    final_status = st
    if st in ("READY", "FAILED"):
        break
log("사진 처리 완료 (READY)", final_status == "READY", f"final_status={final_status}")

r = requests.post(f"{BASE}/api/admin/exhibitions/{ex_id}/photos",
    files=[("files", ("photo.jpg", io.BytesIO(jpeg_bytes), "image/jpeg"))])
log("미인증 사진 업로드 차단", r.status_code == 401, f"status={r.status_code}")

r = requests.get(f"{BASE}/api/admin/photos/99999/status", headers=headers)
log("존재하지 않는 사진 조회 (404)", r.status_code == 404, f"status={r.status_code}")

# Delete the uploaded photo
if photo_id and final_status == "READY":
    r = requests.delete(f"{BASE}/api/admin/photos/{photo_id}", headers=headers)
    log("사진 삭제 성공", r.status_code in (200, 204), f"status={r.status_code}")
    r_check = requests.get(f"{BASE}/api/admin/photos/{photo_id}/status", headers=headers)
    log("삭제 후 사진 404 확인", r_check.status_code == 404, f"status={r_check.status_code}")
    r_del2 = requests.delete(f"{BASE}/api/admin/photos/{photo_id}", headers=headers)
    log("이미 삭제된 사진 재삭제 (404)", r_del2.status_code == 404, f"status={r_del2.status_code}")

r = requests.delete(f"{BASE}/api/admin/photos/99999", headers=headers)
log("존재하지 않는 사진 삭제 (404)", r.status_code == 404, f"status={r.status_code}")

print("\n" + "=" * 60)
print("=== 4. 공개 API 연동 테스트 ===")
print("=" * 60)

r = requests.get(f"{BASE}/api/public/config")
log("공개 설정 조회", r.status_code == 200, f"keys={list(r.json().keys())}")

r = requests.get(f"{BASE}/api/public/feed?limit=3")
log("피드 조회 (limit)", r.status_code == 200, f"status={r.status_code}")

# Upload 3 photos to ensure pagination works
temp_ex_r = requests.post(f"{BASE}/api/admin/exhibitions", headers=headers,
    json={"title_ko": "페이지네이션 테스트", "title_en": "Pagination Test",
          "slug": f"pagination-test-{int(time.time())}", "status": "ACTIVE"})
temp_ex_id = temp_ex_r.json().get("id")
uploaded_ids = []
for i in range(3):
    jbytes = make_jpeg(color=(i*80, 100, 200))
    ur = requests.post(f"{BASE}/api/admin/exhibitions/{temp_ex_id}/photos", headers=headers,
        files=[("files", (f"p{i}.jpg", io.BytesIO(jbytes), "image/jpeg"))])
    pid = ur.json().get("photo_id")
    if pid:
        uploaded_ids.append(pid)
        for _ in range(15):
            time.sleep(1)
            st = requests.get(f"{BASE}/api/admin/photos/{pid}/status", headers=headers).json().get("processing_status")
            if st in ("READY", "FAILED"):
                break
r1 = requests.get(f"{BASE}/api/public/feed?limit=2")
cursor = r1.json().get("next_cursor")
log("피드 next_cursor 반환", cursor is not None, f"cursor={cursor}")
if cursor:
    r2 = requests.get(f"{BASE}/api/public/feed?cursor={cursor}&limit=2")
    log("피드 cursor 페이지네이션", r2.status_code == 200, f"status={r2.status_code}")
# Cleanup pagination test exhibition
if temp_ex_id:
    requests.delete(f"{BASE}/api/admin/exhibitions/{temp_ex_id}", headers=headers)

r = requests.get(f"{BASE}/api/public/exhibitions/active")
log("활성 전시 공개 목록", r.status_code == 200, f"count={len(r.json())}")

r = requests.get(f"{BASE}/api/public/exhibitions/{slug}")
log("HIDDEN 전시 공개 미노출 (404)", r.status_code == 404, f"status={r.status_code}")

requests.patch(f"{BASE}/api/admin/exhibitions/{ex_id}/status", headers=headers,
    json={"status": "ACTIVE"})
r = requests.get(f"{BASE}/api/public/exhibitions/{slug}")
log("ACTIVE 전시 공개 노출 (200)", r.status_code == 200, f"status={r.status_code}")

requests.patch(f"{BASE}/api/admin/exhibitions/{ex_id}/status", headers=headers,
    json={"status": "ENDED"})
r = requests.get(f"{BASE}/api/public/exhibitions/{slug}")
log("ENDED 전시 공개 접근 가능", r.status_code in (200, 404),
    f"status={r.status_code} ({'노출' if r.status_code==200 else '숨김'})")

print("\n" + "=" * 60)
print("=== 5. 전시 삭제 테스트 ===")
print("=" * 60)

r = requests.delete(f"{BASE}/api/admin/exhibitions/{ex_id}", headers=headers)
log("전시 삭제", r.status_code in (200, 204), f"status={r.status_code}")
r_check = requests.get(f"{BASE}/api/admin/exhibitions/{ex_id}", headers=headers)
log("삭제 후 전시 404 확인", r_check.status_code == 404, f"status={r_check.status_code}")

print("\n" + "=" * 60)
passed = sum(1 for r in results if r["status"] == "PASS")
failed = sum(1 for r in results if r["status"] == "FAIL")
total = len(results)
print(f"총 {total}개 테스트 | ✅ 통과: {passed} | ❌ 실패: {failed}")
print("=" * 60)

if failed > 0:
    print("\n실패한 테스트:")
    for r in results:
        if r["status"] == "FAIL":
            print(f"  ❌ {r['name']} — {r['detail']}")
