"""Security regressions use temporary data and bounded synthetic workloads."""
import asyncio
from io import BytesIO
import os
import time

from PIL import Image
import pytest


def image_bytes(fmt='JPEG'):
    out = BytesIO()
    Image.new('RGB', (80, 60), (20, 40, 60)).save(out, format=fmt)
    return out.getvalue()


def auth(client):
    response = client.post('/api/admin/auth/login', json={
        'email': 'admin@test.com', 'password': 'password123'})
    return {'Authorization': 'Bearer ' + response.json()['access_token']}


def test_logs_sample_across_paths_and_skip_health(client):
    from app.database import db_context
    from app.models import VisitorLog
    for _ in range(65):
        assert client.get('/health').status_code == 200
    with db_context() as db:
        assert db.query(VisitorLog).count() == 0
    for n in range(30):
        assert client.get(f'/missing-{n}').status_code == 404
        assert client.get('/api/admin/me').status_code == 401
    with db_context() as db:
        assert db.query(VisitorLog).count() == 1


def test_log_global_budget_cannot_be_evaded_by_new_ips(client, monkeypatch):
    import app.main as main
    import app.monitoring as monitoring
    from app.database import db_context
    from app.models import VisitorLog
    clock = [100.0]
    monkeypatch.setattr(monitoring, 'monotonic', lambda: clock[0])
    # Supply peers internally; this is not a trusted forwarded-header override.
    monkeypatch.setattr(main, 'get_client_ip', lambda request: request.headers['x-test-peer'])
    main.visitor_log_budget = monitoring.LogBudget(limit=3)
    for n in range(10):
        assert client.get('/missing', headers={'x-test-peer': str(n)}).status_code == 404
    with db_context() as db:
        assert db.query(VisitorLog).count() == 3
    clock[0] += 61
    client.get('/missing', headers={'x-test-peer': 'next'})
    with db_context() as db:
        assert db.query(VisitorLog).count() == 4


def test_notifications_have_no_unbounded_waiters(client):
    import app.main as main

    async def check():
        event = asyncio.Event()
        async def blocked():
            await event.wait()
        for _ in range(100):
            main.fire_and_forget(blocked())
        assert len(main.notification_tasks) == main.MAX_NOTIFICATION_TASKS
        pending = list(main.notification_tasks)
        event.set()
        await asyncio.gather(*pending)
        await asyncio.sleep(0)
        assert not main.notification_tasks
    asyncio.run(check())


def test_image_timeout_kills_child_and_cleans_files(client, tmp_path, monkeypatch):
    import app.storage as storage
    pid_file = tmp_path / 'worker.pid'
    worker = tmp_path / 'slow_worker.py'
    worker.write_text(
        'import os, time\nfrom pathlib import Path\n'
        f'Path({str(pid_file)!r}).write_text(str(os.getpid()))\n'
        'time.sleep(60)\n')
    monkeypatch.setattr(storage, '_IMAGE_WORKER', worker)
    monkeypatch.setattr(storage, 'IMAGE_TIMEOUT_SECONDS', 0.5)
    started = time.monotonic()
    with pytest.raises(RuntimeError, match='timed out'):
        storage.save_assets('timeout.jpg', image_bytes())
    assert time.monotonic() - started < 5
    assert pid_file.exists()
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_file.read_text()), 0)
    root = storage.get_settings().nas_photo_root
    assert list((root / '.processing').iterdir()) == []
    assert not (root / 'originals/timeout.jpg').exists()
    assert not (root / 'derived/webp/timeout.webp').exists()
    # Timeout must release the processing slot.
    assert storage._image_slots.acquire(blocking=False)
    assert storage._image_slots.acquire(blocking=False)
    storage._image_slots.release()
    storage._image_slots.release()


def test_image_rejects_disguised_format_without_publishing(client):
    from app.storage import save_assets, get_settings
    with pytest.raises(ValueError, match='Invalid image'):
        save_assets('disguised.jpg', image_bytes('GIF'))
    assert not (get_settings().nas_photo_root / 'originals/disguised.jpg').exists()


def test_image_pixel_limit_is_hard_before_decode(client, monkeypatch, tmp_path):
    import app.image_worker as worker
    source = tmp_path / 'input.jpg'
    source.write_bytes(image_bytes())
    monkeypatch.setattr(Image, 'MAX_IMAGE_PIXELS', Image.MAX_IMAGE_PIXELS)
    monkeypatch.setattr(worker, 'MAX_IMAGE_PIXELS', 4000)
    with pytest.raises((ValueError, Image.DecompressionBombWarning)):
        worker.process_image(source, tmp_path)
    assert not (tmp_path / 'image.webp').exists()


def test_image_capacity_rejects_without_queued_work(client):
    from app import storage
    storage._image_slots.acquire()
    storage._image_slots.acquire()
    try:
        with pytest.raises(RuntimeError, match='capacity'):
            storage.save_assets('busy.jpg', image_bytes())
    finally:
        storage._image_slots.release()
        storage._image_slots.release()


def test_unauthenticated_upload_never_parses_body(client, monkeypatch):
    import python_multipart
    def forbidden(*args, **kwargs):
        pytest.fail('Anonymous upload reached multipart parser')
    monkeypatch.setattr(python_multipart.MultipartParser, 'write', forbidden)
    for route in ['/api/admin/photos', '/api/admin/exhibitions/1/photos']:
        assert client.post(route, files={'files': ('x.jpg', b'benign', 'image/jpeg')}).status_code == 401


def test_failed_login_runs_alert(client, monkeypatch):
    import app.routes.admin as admin
    calls = []
    async def spy(*args):
        calls.append(args)
    monkeypatch.setattr(admin, 'send_login_alert', spy)
    assert client.post('/api/admin/auth/login', json={
        'email': 'admin@test.com', 'password': 'wrong'}).status_code == 401
    assert len(calls) == 1 and calls[0][1] is False


def test_hidden_media_remains_private(client):
    headers = auth(client)
    exhibition = client.post('/api/admin/exhibitions', headers=headers, json={
        'title_ko': '검증', 'title_en': 'Test', 'slug': 'secure-media', 'status': 'ACTIVE'}).json()
    assert client.post(f"/api/admin/exhibitions/{exhibition['id']}/photos", headers=headers,
                       files={'files': ('photo.jpg', image_bytes(), 'image/jpeg')}).status_code == 202
    photo = client.get('/api/public/exhibitions/secure-media').json()['photos'][0]
    assert client.get(photo['webp_url']).status_code == 200
    assert client.patch(f"/api/admin/exhibitions/{exhibition['id']}/status", headers=headers,
                        json={'status': 'HIDDEN'}).status_code == 200
    client.cookies.clear()
    for url in [photo['webp_url'], photo['thumb_url']]:
        assert client.get(url).status_code == 404
        assert client.get(url, headers=headers).status_code == 200
