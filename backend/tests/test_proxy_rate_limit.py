def test_spoofed_ip_headers_do_not_reset_login_limit(client, monkeypatch):
    monkeypatch.delenv("TRUSTED_PROXY_CIDRS", raising=False)
    from app.limiter import limiter
    limiter.reset()
    statuses = []
    for attempt in range(6):
        response = client.post(
            "/api/admin/auth/login",
            json={"email": "admin@test.com", "password": "wrong-password"},
            headers={
                "cf-connecting-ip": f"8.8.8.{attempt + 1}",
                "x-forwarded-for": f"1.1.1.{attempt + 1}",
                "x-real-ip": f"9.9.9.{attempt + 1}",
            },
        )
        statuses.append(response.status_code)
    assert statuses == [401, 401, 401, 401, 401, 429]
