from __future__ import annotations

from io import BytesIO

from PIL import Image


def auth_headers(client):
    response = client.post(
        "/api/admin/auth/login",
        json={"email": "admin@test.com", "password": "password123"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_image_bytes(color=(120, 80, 160)):
    image = Image.new("RGB", (800, 600), color)
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


def test_login_success(client):
    response = client.post(
        "/api/admin/auth/login",
        json={"email": "admin@test.com", "password": "password123"},
    )
    assert response.status_code == 200
    assert "access_token" in response.json()
    cookies = response.headers.get_list("set-cookie")
    access_token_cookie = next(cookie for cookie in cookies if cookie.startswith("access_token="))
    marker_cookie = next(cookie for cookie in cookies if cookie.startswith("access_token_present="))
    assert "httponly" in access_token_cookie.lower()
    assert "httponly" not in marker_cookie.lower()
    assert client.cookies.get("access_token_present") == "1"


def test_logout_clears_session_cookies(client):
    client.post(
        "/api/admin/auth/login",
        json={"email": "admin@test.com", "password": "password123"},
    )
    response = client.post("/api/admin/auth/logout")
    assert response.status_code == 200
    assert client.cookies.get("access_token") is None
    assert client.cookies.get("access_token_present") is None


def test_hidden_exhibition_not_in_public_detail(client):
    headers = auth_headers(client)
    create = client.post(
        "/api/admin/exhibitions",
        headers=headers,
        json={
            "title_ko": "스페인",
            "title_en": "Spain",
            "description_ko": "",
            "description_en": "",
            "slug": "spain",
            "status": "HIDDEN",
            "sort_order": 1,
        },
    )
    assert create.status_code == 201

    response = client.get("/api/public/exhibitions/spain")
    assert response.status_code == 404


def test_photo_upload_pipeline_and_feed(client):
    headers = auth_headers(client)
    create = client.post(
        "/api/admin/exhibitions",
        headers=headers,
        json={
            "title_ko": "서울",
            "title_en": "Seoul",
            "description_ko": "night walk",
            "description_en": "night walk",
            "slug": "seoul",
            "status": "ENDED",
            "sort_order": 1,
        },
    )
    exhibition_id = create.json()["id"]

    upload = client.post(
        f"/api/admin/exhibitions/{exhibition_id}/photos",
        headers=headers,
        files=[("files", ("night.jpg", make_image_bytes(), "image/jpeg"))],
    )
    assert upload.status_code == 202

    photo_id = upload.json()["photo_id"]
    status_response = client.get(f"/api/admin/photos/{photo_id}/status", headers=headers)
    assert status_response.status_code == 200
    assert status_response.json()["processing_status"] == "READY"

    feed = client.get("/api/public/feed")
    assert feed.status_code == 200
    assert len(feed.json()["items"]) == 1
    assert feed.json()["items"][0]["exhibition_slug"] == "seoul"


def test_exhibition_update_and_delete(client):
    headers = auth_headers(client)
    create = client.post(
        "/api/admin/exhibitions",
        headers=headers,
        json={
            "title_ko": "초기 전시",
            "title_en": "Initial Exhibition",
            "description_ko": "before",
            "description_en": "before",
            "slug": "initial-exhibition",
            "status": "HIDDEN",
            "sort_order": 7,
        },
    )
    exhibition_id = create.json()["id"]

    update = client.patch(
        f"/api/admin/exhibitions/{exhibition_id}",
        headers=headers,
        json={
            "title_ko": "수정된 전시",
            "title_en": "Updated Exhibition",
            "description_ko": "after",
            "description_en": "after",
            "slug": "updated-exhibition",
            "status": "ACTIVE",
            "sort_order": 3,
        },
    )
    assert update.status_code == 200
    assert update.json()["slug"] == "updated-exhibition"
    assert update.json()["status"] == "ACTIVE"

    delete_response = client.delete(f"/api/admin/exhibitions/{exhibition_id}", headers=headers)
    assert delete_response.status_code == 204

    missing = client.get(f"/api/admin/exhibitions/{exhibition_id}", headers=headers)
    assert missing.status_code == 404


def test_multi_photo_upload_and_delete(client):
    headers = auth_headers(client)
    create = client.post(
        "/api/admin/exhibitions",
        headers=headers,
        json={
            "title_ko": "파리",
            "title_en": "Paris",
            "description_ko": "trip",
            "description_en": "trip",
            "slug": "paris",
            "status": "ENDED",
            "sort_order": 2,
        },
    )
    exhibition_id = create.json()["id"]

    upload = client.post(
        f"/api/admin/exhibitions/{exhibition_id}/photos",
        headers=headers,
        files=[
            ("files", ("one.jpg", make_image_bytes((180, 80, 140)), "image/jpeg")),
            ("files", ("two.jpg", make_image_bytes((80, 130, 180)), "image/jpeg")),
        ],
    )
    assert upload.status_code == 202
    items = upload.json()["items"]
    assert len(items) == 2

    admin_exhibition = client.get(f"/api/admin/exhibitions/{exhibition_id}", headers=headers)
    assert admin_exhibition.status_code == 200
    assert len(admin_exhibition.json()["photos"]) == 2

    first_photo_id = admin_exhibition.json()["photos"][0]["id"]
    delete_response = client.delete(f"/api/admin/photos/{first_photo_id}", headers=headers)
    assert delete_response.status_code == 204

    exhibition_after_delete = client.get(f"/api/admin/exhibitions/{exhibition_id}", headers=headers)
    assert len(exhibition_after_delete.json()["photos"]) == 1


def test_multi_location_exhibition(client):
    headers = auth_headers(client)
    create = client.post(
        "/api/admin/exhibitions",
        headers=headers,
        json={
            "title_ko": "아시아 투어",
            "title_en": "Asia Tour",
            "description_ko": "서울, 부산, 도쿄 투어",
            "description_en": "Touring Seoul, Busan, Tokyo",
            "slug": "asia-tour",
            "status": "ACTIVE",
            "locations": [
                {"country_id": "KOR", "city_ko": "서울", "city_en": "Seoul", "latitude": 37.5665, "longitude": 126.9780, "sort_order": 0},
                {"country_id": "KOR", "city_ko": "부산", "city_en": "Busan", "latitude": 35.1796, "longitude": 129.0756, "sort_order": 1},
                {"country_id": "JPN", "city_ko": "도쿄", "city_en": "Tokyo", "latitude": 35.6762, "longitude": 139.6503, "sort_order": 2},
            ]
        },
    )
    assert create.status_code == 201
    data = create.json()
    assert len(data["locations"]) == 3
    assert data["country_id"] == "KOR"
    assert data["city_ko"] == "서울"
    assert data["city_en"] == "Seoul"

    ex_id = data["id"]
    update = client.patch(
        f"/api/admin/exhibitions/{ex_id}",
        headers=headers,
        json={
            "locations": [
                {"country_id": "KOR", "city_ko": "서울", "city_en": "Seoul", "latitude": 37.5665, "longitude": 126.9780, "sort_order": 0},
                {"country_id": "KOR", "city_ko": "제주", "city_en": "Jeju", "latitude": 33.4996, "longitude": 126.5312, "sort_order": 1},
            ]
        }
    )
    assert update.status_code == 200
    updated_data = update.json()
    assert len(updated_data["locations"]) == 2
    assert updated_data["locations"][1]["city_ko"] == "제주"
