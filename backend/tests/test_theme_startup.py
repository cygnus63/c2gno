"""The server-rendered detail must establish its theme before modules load."""
from pathlib import Path


def test_exhibition_bootstrap_matches_static_pages(client):
    response = client.post('/api/admin/auth/login', json={
        'email': 'admin@test.com', 'password': 'password123',
    })
    headers = {'Authorization': 'Bearer ' + response.json()['access_token']}
    created = client.post('/api/admin/exhibitions', headers=headers, json={
        'title_ko': '테마', 'title_en': 'Theme', 'slug': 'theme-startup', 'status': 'ACTIVE',
    })
    assert created.status_code == 201
    response = client.get('/exhibitions/theme-startup')
    assert response.status_code == 200
    static = (Path(__file__).resolve().parents[2] / 'frontend/visitor/index.html').read_text()
    start = static.index('  <!-- Keep this bootstrap')
    end = static.index('  <title>', start)
    assert static[start:end] in response.text
    assert response.text.index('root.style.colorScheme') < response.text.index('rel="stylesheet"')
    assert '/styles.css?v=20260924notch' in response.text

    assert '<script data-cfasync="false" type="module" src="/exhibition.js?v=20260927copy">' in response.text
    assert '<main class="shell" aria-busy="true">' in response.text
    assert '<p role="status">' in response.text
    assert 'href="/exhibition.html"' in response.text
