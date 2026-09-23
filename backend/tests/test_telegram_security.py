import asyncio
from html import escape

import pytest


@pytest.mark.parametrize('value', [
    '<a href="https://example.invalid/">account-check</a>',
    '<unsupported>&broken;',
    '한글 & "quotes" < > \'apostrophe\'',
    '<&' * 1000,
])
def test_alert_fields_are_bounded_and_escaped(client, monkeypatch, value):
    import app.telegram as telegram
    messages = []
    async def capture(text, message_type=None):
        messages.append((text, message_type))
    monkeypatch.setattr(telegram, 'send_telegram_message', capture)
    # Exercise the renderer even if UA parsing returns attacker-controlled text.
    monkeypatch.setattr(telegram, 'parse_user_agent', lambda _: value)
    expected = escape(value[:255] + ('…' if len(value) > 255 else ''))
    asyncio.run(telegram.send_attack_alert(value, value, value))
    asyncio.run(telegram.send_login_alert(value, False, value))
    asyncio.run(telegram.send_visitor_alert(value, value, value, False))
    attack, login, visitor = [message for message, _ in messages]
    assert f'<b>IP:</b> {expected}\n' in attack
    assert f'<b>Path:</b> {expected}\n' in attack
    assert f'<b>Reason:</b> {expected}\n' in attack
    assert f'<b>Email:</b> {expected}\n' in login
    assert f'<b>IP:</b> {expected}\n' in login
    assert '<b>Status:</b> ❌ Failed' in login
    assert f'<b>IP:</b> {expected}\n' in visitor
    assert f'<b>Path:</b> {expected}\n' in visitor
    assert f'<b>Agent:</b> {expected}\n' in visitor
    assert all(len(text) < 4096 for text, _ in messages)


def test_anonymous_login_cannot_inject_notification_html(client, monkeypatch):
    import app.telegram as telegram
    messages = []
    async def capture(text, message_type=None):
        if message_type == 'login':
            messages.append(text)
    monkeypatch.setattr(telegram, 'send_telegram_message', capture)
    value = '<a href="https://example.invalid/">account-check</a>'
    response = client.post('/api/admin/auth/login', json={
        'email': value, 'password': 'wrong'})
    assert response.status_code == 401
    assert len(messages) == 1
    assert value not in messages[0]
    assert escape(value) in messages[0]
    assert '<b>Admin Login Attempt</b>' in messages[0]


def test_backup_error_is_escaped(client, monkeypatch):
    import app.scheduler as scheduler
    import app.backup_service as backups
    messages = []
    value = '</code><a href="https://example.invalid/">error</a>'
    def fail():
        raise RuntimeError(value)
    async def capture(text, message_type=None):
        messages.append(text)
    monkeypatch.setattr(backups, 'create_backup', fail)
    monkeypatch.setattr(scheduler, 'send_telegram_message', capture)
    asyncio.run(scheduler.auto_backup_job())
    assert len(messages) == 1
    assert f'<code>{escape(value)}</code>' in messages[0]
    assert value not in messages[0]
