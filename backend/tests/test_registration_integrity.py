import asyncio
import secrets
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from sqlalchemy import func, insert, select, text

from app import main
from app.core import SessionLocal, passwords
from app.models import AuthSession, User
from tests.test_workflow import Client, account, ok, unique


@pytest.mark.asyncio
async def test_normalized_duplicate_username_does_not_replace_existing_password():
    client = Client()
    name = 'Audit_' + unique()
    original = {'username': ' ' + name + ' ', 'password': 'original-password'}
    first = await ok(client, 'POST', '/auth/register', original, 201)
    second = await client.call('POST', '/auth/register', {'username': name.lower(), 'password': 'different-password'})
    assert second.status_code == 409
    assert second.json()['code'] == 'USERNAME_TAKEN'
    with SessionLocal() as db:
        users = list(db.scalars(select(User).where(User.username == name.lower())))
        assert len(users) == 1 and users[0].id == first['id']
        assert passwords.verify(users[0].password_hash, original['password'])
    assert (await client.login(name.upper(), original['password'])).json()['id'] == first['id']
    assert (await client.login(name, 'different-password')).status_code == 401


@pytest.mark.asyncio
async def test_public_code_collision_retries_without_touching_existing_user(monkeypatch):
    _, existing, _, _ = await account()
    random_hex = main.secrets.token_hex
    calls = []
    def generate(n):
        if n in (5, 10):
            calls.append(n)
            if len(calls) == 1:
                return existing['public_code'][2:].lower()
        return random_hex(n)
    monkeypatch.setattr(main.secrets, 'token_hex', generate)
    client = Client()
    name = 'collision_' + unique()
    result = await client.call('POST', '/auth/register', {'username': name, 'password': 'collision-password'})
    assert result.status_code == 201, result.text
    assert result.json()['public_code'] != existing['public_code']
    assert result.json()['id'] != existing['id']
    assert len(calls) >= 2
    with SessionLocal() as db:
        assert db.get(User, existing['id']).public_code == existing['public_code']
        assert db.scalar(select(func.count()).select_from(User).where(User.username == name)) == 1
    assert (await client.login(name, 'collision-password')).json()['id'] == result.json()['id']


@pytest.mark.asyncio
async def test_exhausted_public_code_collisions_leave_no_partial_account(monkeypatch):
    _, existing, _, _ = await account()
    random_hex = main.secrets.token_hex
    monkeypatch.setattr(main.secrets, 'token_hex', lambda n: existing['public_code'][2:].lower() if n in (5, 10) else random_hex(n))
    name = 'exhausted_' + unique()
    result = await Client().call('POST', '/auth/register', {'username': name, 'password': 'collision-password'})
    assert result.status_code == 503
    assert result.json()['code'] == 'REGISTRATION_BUSY'
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User).where(User.username == name)) == 0


def sync_registration(name, password, ip):
    # Run each ASGI client in its own thread and event loop to exercise database concurrency.
    async def request():
        transport = httpx.ASGITransport(app=main.app, client=(ip, 12345))
        async with httpx.AsyncClient(transport=transport, base_url='http://localhost:5173') as c:
            csrf = (await c.get('/api/v1/auth/csrf')).json()['csrf_token']
            response = await c.post('/api/v1/auth/register', json={'username': name, 'password': password}, headers={'x-csrf-token': csrf})
            return password, response.status_code, response.json()
    return asyncio.run(request())


def test_simultaneous_same_username_has_one_owner():
    name = 'race_' + unique()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(sync_registration, name, 'race-password-' + str(i), '198.51.100.' + str(i + 1)) for i in range(2)]
        results = [future.result() for future in futures]
    assert sorted(r[1] for r in results) == [201, 409]
    winner = next(r for r in results if r[1] == 201)
    with SessionLocal() as db:
        rows = list(db.scalars(select(User).where(User.username == name)))
        assert len(rows) == 1 and rows[0].id == winner[2]['id']
        assert passwords.verify(rows[0].password_hash, winner[0])


def test_simultaneous_distinct_users_do_not_share_identity():
    names = ['distinct_' + unique() for _ in range(2)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(sync_registration, name, 'distinct-password-' + str(i), '198.51.100.' + str(i + 10)) for i, name in enumerate(names)]
        results = [future.result() for future in futures]
    assert [r[1] for r in results] == [201, 201]
    assert len({r[2]['id'] for r in results}) == 2
    assert len({r[2]['public_code'] for r in results}) == 2


@pytest.mark.asyncio
async def test_registration_failure_rolls_back_user_and_password(monkeypatch):
    client = Client()
    client.http._transport.raise_app_exceptions = False
    name = 'atomic_' + unique()
    def fail_audit(*args, **kwargs):
        raise RuntimeError('isolated test audit failure')
    monkeypatch.setattr(main, 'audit', fail_audit)
    result = await client.call('POST', '/auth/register', {'username': name, 'password': 'atomic-password'})
    assert result.status_code == 500
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User).where(User.username == name)) == 0


@pytest.mark.asyncio
async def test_expired_session_does_not_destroy_account_or_other_user_session():
    from datetime import timedelta
    from app.models import now
    a, ua, name, password = await account()
    b, ub, _, _ = await account()
    with SessionLocal.begin() as db:
        for session in db.scalars(select(AuthSession).where(AuthSession.user_id == ua['id'])):
            session.expires_at = now() - timedelta(seconds=1)
    assert (await a.call('GET', '/auth/me')).status_code == 401
    assert (await b.call('GET', '/auth/me')).json()['id'] == ub['id']
    assert (await a.login(name, password)).json()['id'] == ua['id']


@pytest.mark.asyncio
async def test_password_is_hashed_and_session_tokens_are_not_in_public_responses():
    client = Client()
    body = {'username': 'private_' + unique(), 'password': 'private-password'}
    registration = await ok(client, 'POST', '/auth/register', body, 201)
    assert set(registration) == {'id', 'username', 'public_code', 'status', 'roles'}
    with SessionLocal() as db:
        assert db.get(User, registration['id']).password_hash.startswith('$argon2id$')
        assert db.scalar(select(func.count()).select_from(AuthSession).where(AuthSession.user_id == registration['id'])) == 0
    login = await ok(client, 'POST', '/auth/login', body)
    assert set(login) == set(registration)
    with SessionLocal() as db:
        session = db.scalar(select(AuthSession).where(AuthSession.user_id == registration['id']))
        assert session.token_hash != client.http.cookies.get('hw_session')


@pytest.mark.asyncio
async def test_invalid_registration_does_not_create_user():
    client = Client()
    prefix = 'invalid_' + unique()
    for body in (
        {'username': prefix, 'password': 'short'},
        {'username': prefix, 'password': '123456', 'roles': ['superadmin']},
        {'username': prefix + "' OR 1=1", 'password': '123456'},
        {'username': 'x' * 161, 'password': '123456'},
    ):
        assert (await client.call('POST', '/auth/register', body)).status_code == 422
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User).where(User.username.like(prefix + '%'))) == 0


@pytest.mark.asyncio
async def test_register_limit_is_temporary_and_does_not_lock_existing_account(monkeypatch):
    client, user, name, password = await account()
    real_time = main.time.time
    instant = (real_time() // 60 + 2) * 60
    monkeypatch.setattr(main.time, 'time', lambda: instant)
    for _ in range(10):
        assert (await client.call('POST', '/auth/register', {'username': name, 'password': password})).status_code == 409
    assert (await client.call('POST', '/auth/register', {'username': 'limited_' + unique(), 'password': password})).status_code == 429
    assert (await client.login(name, password)).json()['id'] == user['id']
    monkeypatch.setattr(main.time, 'time', lambda: instant + 61)
    assert (await client.call('POST', '/auth/register', {'username': 'later_' + unique(), 'password': password})).status_code == 201


@pytest.mark.asyncio
async def test_ten_thousand_accounts_keep_login_lookup_and_ownership_separate():
    prefix = 'bulk_' + unique() + '_'
    secret = 'bulk-sample-password'
    hashed = passwords.hash(secret)
    with SessionLocal.begin() as db:
        for start in range(0, 10000, 1000):
            db.execute(insert(User), [{'username': prefix + str(i), 'public_code': 'HW' + secrets.token_hex(10).upper(), 'password_hash': hashed, 'password_mode': 'exact', 'status': 'active'} for i in range(start, start + 1000)])
        db.execute(text('ANALYZE users'))
    identities = []
    for n in (0, 4999, 9999):
        client = Client()
        login = await ok(client, 'POST', '/auth/login', {'username': prefix + str(n), 'password': secret})
        assert login['username'] == prefix + str(n)
        assert (await ok(client, 'GET', '/auth/me'))['id'] == login['id']
        identities.append(login['id'])
    assert len(set(identities)) == 3
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User).where(User.username.like(prefix + '%'))) == 10000
        plan = db.execute(text('EXPLAIN (FORMAT JSON) SELECT id FROM users WHERE username=:name'), {'name': prefix + '9999'}).scalar()[0]['Plan']
        assert 'Index' in plan['Node Type'], plan
