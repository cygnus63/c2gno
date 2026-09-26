from contextlib import closing
from pathlib import Path
import sqlite3
import tarfile

import pytest
from fastapi import HTTPException


def login(client):
    response = client.post('/api/admin/auth/login', json={'email': 'admin@test.com', 'password': 'password123'})
    return {'Authorization': 'Bearer ' + response.json()['access_token']}


def content(value=None):
    from app.database import db_context
    from app.models import SiteContent
    with db_context() as db:
        row = db.query(SiteContent).filter_by(key='about.name').one()
        if value is not None:
            row.value_en = value
        return row.value_en


@pytest.mark.parametrize('journal', ['DELETE', 'WAL'])
def test_restore_keeps_mount_root_and_refreshes_database(client, monkeypatch, journal):
    from app import backup_service as backups
    settings = backups.get_settings()
    root = settings.nas_photo_root
    inode = root.stat().st_ino
    photo = root / 'originals' / 'photo.jpg'
    photo.write_bytes(b'backup image')
    content('backup')
    # Keep an independent idle connection open, like another worker's pool.
    with closing(sqlite3.connect(settings.db_file_path)) as other_worker:
        other_worker.execute(f'PRAGMA journal_mode={journal}')
        filename = backups.create_backup(True)
        content('changed')
        photo.write_bytes(b'changed image')
        (root / 'later.jpg').write_bytes(b'later')
        rename = Path.rename
        def guard(self, target):
            assert self != root, 'must not rename the mount root'
            return rename(self, target)
        monkeypatch.setattr(Path, 'rename', guard)
        response = client.post(f'/api/admin/backups/{filename}/restore', headers=login(client))
        assert response.status_code == 200, response.text
        assert content() == 'backup'
        assert other_worker.execute("SELECT value_en FROM site_content WHERE key='about.name'").fetchone()[0] == 'backup'
        content('new write')
        assert content() == 'new write'
    assert root.stat().st_ino == inode
    assert photo.read_bytes() == b'backup image'
    assert not (root / 'later.jpg').exists()
    assert not list(root.glob('.restore-*'))


def test_restore_rolls_back_database_and_media_on_failure(client, monkeypatch):
    from app import backup_service as backups
    root = backups.get_settings().nas_photo_root
    photo = root / 'originals' / 'photo.jpg'
    photo.write_bytes(b'backup')
    filename = backups.create_backup(True)
    content('keep current')
    photo.write_bytes(b'current')
    original = backups._copy_database
    count = 0
    def fail_after_copy(source, destination):
        nonlocal count
        count += 1
        original(source, destination)
        if count == 2:
            raise OSError('simulated restore failure')
    monkeypatch.setattr(backups, '_copy_database', fail_after_copy)
    with pytest.raises(HTTPException, match='original data retained'):
        backups.restore_backup(filename)
    assert content() == 'keep current'
    assert photo.read_bytes() == b'current'
    assert not list(root.glob('.restore-*'))


def test_active_session_rejects_restore_and_exclusive_lease_rejects_sessions(client):
    from app import backup_service as backups
    from app.database import SessionLocal
    from app.maintenance import data_lease
    filename = backups.create_backup(True)
    with SessionLocal() as active:
        with pytest.raises(HTTPException) as error:
            backups.restore_backup(filename)
        assert error.value.status_code == 409
    with data_lease(exclusive=True):
        with pytest.raises(HTTPException) as error:
            SessionLocal()
        assert error.value.status_code == 409
    assert content()


def test_invalid_archive_cannot_replace_live_data(client, tmp_path):
    from app import backup_service as backups
    original = content()
    bad = tmp_path / 'app.db'
    bad.write_bytes(b'not sqlite')
    filename = 'invalid.tar.gz'
    with tarfile.open(backups.get_backups_dir() / filename, 'w:gz') as archive:
        archive.add(bad, arcname='app.db')
        archive.add(backups.get_settings().nas_photo_root, arcname='storage')
    with pytest.raises(HTTPException) as error:
        backups.restore_backup(filename)
    assert error.value.status_code == 400
    assert content() == original


def test_legacy_archive_layout_is_supported(client, tmp_path):
    from app import backup_service as backups
    filename = backups.create_backup(True)
    with tarfile.open(backups.get_backups_dir() / filename) as archive:
        archive.extractall(tmp_path / 'legacy', filter='data')
    with tarfile.open(backups.get_backups_dir() / 'renamed.tar.gz', 'w:gz') as archive:
        archive.add(tmp_path / 'legacy', arcname='old-backup-name')
    content('changed')
    backups.restore_backup('renamed.tar.gz')
    assert content() != 'changed'


def test_backup_fails_when_configured_db_is_missing(client, monkeypatch, tmp_path):
    from app import backup_service as backups
    settings = backups.get_settings()
    monkeypatch.setattr(settings, 'database_url', f'sqlite:///{tmp_path}/absent/app.db')
    with pytest.raises(FileNotFoundError):
        backups.create_backup(True)
    assert not settings.db_file_path.exists()


def test_reorder_equal_orders_survives_reload_and_keeps_unselected_slots(client):
    headers = login(client)
    for slug in ['a', 'b', 'c']:
        response = client.post('/api/admin/exhibitions', headers=headers, json={
            'title_ko': slug, 'title_en': slug, 'slug': slug, 'sort_order': 100})
        assert response.status_code == 201
    initial = [row['id'] for row in client.get('/api/admin/exhibitions', headers=headers).json()]
    desired = [initial[2], initial[0]]
    response = client.patch('/api/admin/exhibitions/reorder', headers=headers, json={'exhibition_ids': desired})
    assert response.status_code == 200
    actual = client.get('/api/admin/exhibitions', headers=headers).json()
    assert [row['id'] for row in actual] == [initial[2], initial[1], initial[0]]
    assert len({row['sort_order'] for row in actual}) == 3


def test_restore_lock_is_visible_to_other_processes(client):
    import subprocess
    import sys
    from app.maintenance import data_lease
    from app.config import get_settings
    path = get_settings().db_file_path.parent / '.maintenance.lock'
    probe = '''import fcntl,sys
with open(sys.argv[1], 'a+b') as stream:
    try: fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError: sys.exit(23)
'''
    with data_lease(exclusive=True):
        result = subprocess.run([sys.executable, '-c', probe, str(path)])
        assert result.returncode == 23
    assert subprocess.run([sys.executable, '-c', probe, str(path)]).returncode == 0


def test_failed_rollback_retains_recovery_files_and_blocks_access(client, monkeypatch):
    from app import backup_service as backups
    from app.database import SessionLocal
    settings = backups.get_settings()
    filename = backups.create_backup(True)
    original = backups._copy_database
    calls = 0
    def fail(source, destination):
        nonlocal calls
        calls += 1
        if calls > 1:
            raise OSError('disk failure')
        original(source, destination)
    monkeypatch.setattr(backups, '_copy_database', fail)
    with pytest.raises(HTTPException, match='recovery files retained'):
        backups.restore_backup(filename)
    marker = settings.db_file_path.parent / '.restore-recovery-required'
    assert (Path(marker.read_text()) / 'app.db').is_file()
    with pytest.raises(HTTPException) as error:
        SessionLocal()
    assert error.value.status_code == 503
    # Fixture teardown does not need database access; preserve files in tmp_path.


def test_requests_during_restore_return_busy_without_logging_failure(client):
    from app.maintenance import data_lease
    with data_lease(exclusive=True):
        response = client.get('/api/public/exhibitions')
        assert response.status_code == 409
    assert client.get('/api/public/exhibitions').status_code == 200


def test_media_preparation_failure_restores_already_moved_files(client, monkeypatch):
    from app import backup_service as backups
    root = backups.get_settings().nas_photo_root
    (root / 'originals' / 'photo.jpg').write_bytes(b'current')
    filename = backups.create_backup(True)
    original = Path.rename
    moved = []
    def fail_second(self, target):
        if self.parent == root and not self.name.startswith('.restore-'):
            moved.append(self.name)
            if len(moved) == 2:
                raise OSError('simulated media move failure')
        return original(self, target)
    monkeypatch.setattr(Path, 'rename', fail_second)
    with pytest.raises(HTTPException, match='original data retained'):
        backups.restore_backup(filename)
    assert (root / 'originals' / 'photo.jpg').read_bytes() == b'current'
    assert (root / 'derived').is_dir()
    assert content()
