"""Regression coverage for backup freshness, photo moves and feed cursors."""
from contextlib import closing
import json
import sqlite3
import tarfile

import pytest


@pytest.mark.parametrize('journal_mode', ['DELETE', 'WAL'])
@pytest.mark.parametrize('is_manual', [True, False])
def test_backup_preserves_database_only_changes(client, journal_mode, is_manual, tmp_path):
    from app import backup_service as backups
    settings = backups.get_settings()
    # Keep the WAL connection open so the update need not reach the main file.
    with closing(sqlite3.connect(settings.db_file_path)) as db:
        db.execute(f'PRAGMA journal_mode={journal_mode}')
        db.execute('CREATE TABLE audit_value (value TEXT)')
        db.execute("INSERT INTO audit_value VALUES ('before')")
        db.commit()
        first_fingerprint = backups.get_current_state_fingerprint(settings)
        first = backups.create_backup(is_manual=True)
        assert backups.get_current_state_fingerprint(settings) == first_fingerprint
        assert backups.create_backup(is_manual=True) == 'skipped'

        # Avoid same-second archive name collisions without a timing-based test.
        directory = backups.get_backups_dir()
        (directory / first).rename(directory / 'previous.tar.gz')
        state_path = directory / '.backup_state.json'
        state = json.loads(state_path.read_text())
        state['last_backup_filename'] = 'previous.tar.gz'
        state_path.write_text(json.dumps(state))

        db.execute("UPDATE audit_value SET value = 'after'")
        db.commit()
        assert backups.get_current_state_fingerprint(settings) != first_fingerprint
        second = backups.create_backup(is_manual=is_manual)
        assert second != 'skipped'
        with tarfile.open(directory / second) as archive:
            archive.extract('app.db', path=tmp_path / 'extracted', filter='data')
        with closing(sqlite3.connect(tmp_path / 'extracted/app.db')) as restored:
            assert restored.execute('SELECT value FROM audit_value').fetchone() == ('after',)


@pytest.mark.parametrize('source_kind', ['sole_cover', 'replacement', 'unassigned', 'same'])
def test_assign_repairs_both_covers(client, source_kind):
    from app.database import db_context
    from app.models import Exhibition, Photo, ProcessingStatus
    with db_context() as db:
        source = Exhibition(title_ko='원본', title_en='Source', slug='source')
        target = Exhibition(title_ko='대상', title_en='Target', slug='target')
        db.add_all([source, target])
        db.flush()
        photo = Photo(
            exhibition_id=None if source_kind == 'unassigned' else source.id,
            original_filename='move.jpg', storage_key='move.jpg',
            processing_status=ProcessingStatus.READY,
        )
        db.add(photo)
        db.flush()
        if source_kind != 'unassigned':
            source.cover_photo_id = photo.id
        replacement_id = None
        if source_kind == 'replacement':
            replacement = Photo(exhibition_id=source.id, original_filename='stay.jpg',
                                storage_key='stay.jpg', processing_status=ProcessingStatus.READY)
            db.add(replacement)
            db.flush()
            replacement_id = replacement.id
        source_id, target_id, photo_id = source.id, target.id, photo.id
        if source_kind == 'same':
            target_id = source_id

    response = client.post('/api/admin/auth/login', json={
        'email': 'admin@test.com', 'password': 'password123'})
    headers = {'Authorization': 'Bearer ' + response.json()['access_token']}
    response = client.patch(f'/api/admin/photos/{photo_id}/assign', headers=headers,
                            json={'exhibition_id': target_id})
    assert response.status_code == 200
    source = client.get(f'/api/admin/exhibitions/{source_id}', headers=headers).json()
    target = client.get(f'/api/admin/exhibitions/{target_id}', headers=headers).json()
    assert source['cover_photo_id'] == (photo_id if source_kind == 'same' else replacement_id)
    assert target['cover_photo_id'] == photo_id
    assert photo_id in [photo['id'] for photo in target['photos']]
    if source_kind != 'same':
        assert photo_id not in [photo['id'] for photo in source['photos']]


def test_feed_cursor_roundtrip_across_negative_orders(client):
    from app.database import db_context
    from app.models import Exhibition, ExhibitionStatus, Photo, ProcessingStatus
    expected_ids = []
    with db_context() as db:
        for order in [1, 0, -1, -2]:
            exhibition = Exhibition(title_ko='전시', title_en='Exhibition',
                                    slug=f'exhibition-{len(expected_ids)}',
                                    status=ExhibitionStatus.ACTIVE, sort_order=order)
            db.add(exhibition)
            db.flush()
            for index, sort_key in enumerate([10.0, -5.0, None]):
                photo = Photo(exhibition_id=exhibition.id, original_filename='x.jpg',
                              storage_key=f'{order}-{index}.jpg', sort_key=sort_key,
                              processing_status=ProcessingStatus.READY)
                db.add(photo)
                db.flush()
                expected_ids.append(photo.id)
    cursor = None
    actual_ids = []
    for _ in expected_ids:
        params = {'limit': 1}
        if cursor is not None:
            params['cursor'] = cursor
        response = client.get('/api/public/feed', params=params)
        assert response.status_code == 200, response.text
        page = response.json()
        actual_ids.extend(item['photo']['id'] for item in page['items'])
        cursor = page['next_cursor']
        if cursor is None:
            break
    assert cursor is None
    assert actual_ids == expected_ids
    assert client.get('/api/public/feed?cursor=-1_none_-1').status_code == 422
