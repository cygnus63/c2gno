"""Regression cases reproduced during release QA; all data is temporary."""
import pytest


def login(client):
    response = client.post('/api/admin/auth/login', json={'email': 'admin@test.com', 'password': 'password123'})
    assert response.status_code == 200
    return {'Authorization': 'Bearer ' + response.json()['access_token']}


def create(client, headers, **overrides):
    payload = {'title_ko': '서울', 'title_en': 'Seoul', 'slug': 'qa-seoul', 'status': 'ACTIVE'}
    payload.update(overrides)
    return client.post('/api/admin/exhibitions', headers=headers, json=payload)


@pytest.mark.parametrize('changes', [{'title_ko':'   '}, {'title_en':''}, {'title_ko':'a'*256}, {'latitude':91}, {'longitude':-181}, {'locations':[{'latitude':999}]}])
def test_invalid_exhibition_input(client, changes):
    headers = login(client)
    response = create(client, headers, **changes)
    assert response.status_code == 422
    assert client.get('/api/admin/exhibitions', headers=headers).json() == []


def test_patch_null_required_field_rejected(client):
    headers = login(client)
    item = create(client, headers).json()
    response = client.patch(f"/api/admin/exhibitions/{item['id']}", headers=headers, json={'title_ko':None})
    assert response.status_code == 422
    assert client.get(f"/api/admin/exhibitions/{item['id']}", headers=headers).json()['title_ko'] == '서울'


def test_reorder_duplicate_ids(client):
    headers = login(client)
    item = create(client, headers).json()
    response = client.patch('/api/admin/exhibitions/reorder', headers=headers, json={'exhibition_ids':[item['id'], item['id']]})
    assert response.status_code == 422


@pytest.mark.parametrize('query', ['limit=0','limit=-1','cursor=-1'])
def test_invalid_feed_pagination(client, query):
    assert client.get('/api/public/feed?' + query).status_code == 422


def test_logout_revokes_bearer_token(client):
    headers = login(client)
    assert client.get('/api/admin/me', headers=headers).status_code == 200
    assert client.post('/api/admin/auth/logout', headers=headers).status_code == 200
    client.cookies.clear()
    assert client.get('/api/admin/me', headers=headers).status_code == 401
    fresh = login(client)
    assert fresh != headers
    assert client.get('/api/admin/me', headers=fresh).status_code == 200


def test_cover_photo_must_belong_to_exhibition(client):
    from app.database import db_context
    from app.models import Photo, ProcessingStatus
    headers = login(client)
    item = create(client, headers).json()
    other = create(client, headers, slug='private', status='HIDDEN').json()
    with db_context() as db:
        photo = Photo(exhibition_id=other['id'], original_filename='private.jpg', storage_key='qa-private', processing_status=ProcessingStatus.READY)
        db.add(photo)
        db.flush()
        photo_id = photo.id
    response = client.patch(f"/api/admin/exhibitions/{item['id']}", headers=headers, json={'cover_photo_id':photo_id})
    assert response.status_code == 422


def test_system_settings_are_validated_and_saved_together(client):
    headers = login(client)
    endpoint = '/api/admin/content/system'
    valid = {
        'system.alert_weekly': 'false',
        'system.weekly_report_day': 'fri',
        'system.weekly_report_hour': '18',
    }
    response = client.patch(endpoint, headers=headers, json={'items': valid})
    assert response.status_code == 200
    assert {item['key']: item['value_en'] for item in response.json()['items']} == valid

    invalid = dict(valid, **{'system.weekly_report_hour': '24'})
    assert client.patch(endpoint, headers=headers, json={'items': invalid}).status_code == 422
    stored = client.get('/api/admin/content', headers=headers).json()['items']
    stored = {item['key']: item['value_en'] for item in stored}
    assert {key: stored[key] for key in valid} == valid


def test_system_settings_reject_unknown_keys(client):
    headers = login(client)
    response = client.patch(
        '/api/admin/content/system',
        headers=headers,
        json={'items': {'system.unexpected': 'true'}},
    )
    assert response.status_code == 422
    bypass = client.patch(
        '/api/admin/content',
        headers=headers,
        json={'key': 'system.weekly_report_hour', 'value_en': '99'},
    )
    assert bypass.status_code == 400
