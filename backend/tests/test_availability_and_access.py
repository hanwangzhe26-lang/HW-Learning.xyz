import asyncio,time,threading,secrets
from pathlib import Path
import pytest,httpx
from sqlalchemy import select,func
from argon2 import PasswordHasher
from app import main
from app.core import SessionLocal,passwords
from app.models import User,Audit
from tests.test_workflow import Client,account,ok,unique

@pytest.mark.asyncio
async def test_password_whitespace_is_preserved_for_valid_users():
    c=Client();name='spaces_'+unique();raw=' '+secrets.token_urlsafe(16)+' '
    u=await ok(c,'POST','/auth/register',{'username':name,'password':raw},201)
    with SessionLocal() as db:assert passwords.verify(db.get(User,u['id']).password_hash,raw)
    await ok(c,'POST','/auth/login',{'username':name,'password':raw})
    new='  '+secrets.token_urlsafe(16)+' '
    await ok(c,'POST','/auth/password/change',{'old_password':raw,'new_password':new})
    await ok(c,'POST','/auth/login',{'username':name,'password':new})

async def unread_upload(c,status):
    if not c.csrf:c.csrf=(await c.http.get('/api/v1/auth/csrf')).json()['csrf_token']
    reads=[]
    async def stream():
        reads.append(True)
        yield b'--boundary\r\nContent-Disposition: form-data; name="file"; filename="test.mp4"\r\nContent-Type: video/mp4\r\n\r\n'
        yield (Path(__file__).resolve().parents[2]/'data/demo.mp4').read_bytes()
        yield b'\r\n--boundary--\r\n'
    r=await c.http.post('/api/v1/admin/assets',headers={'x-csrf-token':c.csrf,'content-type':'multipart/form-data; boundary=boundary'},content=stream())
    assert r.status_code==status,r.text
    assert not reads,'Unauthorized request body was consumed before permission was checked'

@pytest.mark.asyncio
async def test_anonymous_upload_is_denied_before_body_parsing():await unread_upload(Client(),401)

@pytest.mark.asyncio
async def test_operator_upload_is_denied_before_body_parsing():
    c,*_=await account('operator');await unread_upload(c,403)

@pytest.mark.asyncio
async def test_denied_request_flood_does_not_amplify_audit_rows():
    c=Client()
    with SessionLocal() as db:before=db.scalar(select(func.count()).select_from(Audit))
    for _ in range(80):
        r=await c.call('GET','/definitely-missing')
        assert r.status_code in (404,429)
    with SessionLocal() as db:after=db.scalar(select(func.count()).select_from(Audit))
    assert after-before<=4,after-before

@pytest.mark.asyncio
async def test_audit_storage_failure_does_not_change_authorization_response(monkeypatch):
    c=Client();await c.call('GET','/auth/csrf');c.http._transport.raise_app_exceptions=False
    def unavailable(*args,**kwargs):raise RuntimeError('simulated audit storage outage')
    with monkeypatch.context() as m:
        m.setattr(main,'audit',unavailable)
        r=await c.call('GET','/definitely-missing')
    assert r.status_code==404,r.text

@pytest.mark.asyncio
async def test_parallel_password_work_is_bounded(monkeypatch):
    lock=threading.Lock();active=0;peak=0
    def simulated_verify(self,*args,**kwargs):
        nonlocal active,peak
        with lock:active+=1;peak=max(peak,active)
        try:time.sleep(.12);return True
        finally:
            with lock:active-=1
    c=Client();await c.call('GET','/auth/csrf')
    with monkeypatch.context() as m:
        m.setattr(PasswordHasher,'verify',simulated_verify)
        results=await asyncio.gather(*[c.call('POST','/auth/login',{'username':'absent_'+unique(),'password':'test-password-long'}) for _ in range(10)])
    assert peak<=2,peak
    assert all(r.status_code in (401,503,429) for r in results)
    assert (await c.call('GET','/health')).status_code==200

@pytest.mark.asyncio
async def test_large_query_and_page_are_rejected_without_db_overflow():
    c=Client();c.http._transport.raise_app_exceptions=False
    assert (await c.call('GET','/courses?p='+str(10**30))).status_code==422
    assert (await c.call('GET','/courses?q='+'a'*400)).status_code==422

@pytest.mark.asyncio
async def test_existing_legacy_passwords_still_work_and_change_to_exact():
    c,u,name,pw=await account()
    with SessionLocal.begin() as db:db.get(User,u['id']).password_mode='legacy_trim'
    await ok(c,'POST','/auth/logout')
    await ok(c,'POST','/auth/login',{'username':name,'password':' '+pw+' '})
    changed=' '+secrets.token_urlsafe(16)+' '
    await ok(c,'POST','/auth/password/change',{'old_password':' '+pw+' ','new_password':changed})
    assert (await c.call('POST','/auth/login',{'username':name,'password':changed.strip()})).status_code==401
    await ok(c,'POST','/auth/login',{'username':name,'password':changed})

@pytest.mark.asyncio
async def test_lost_redeem_response_can_recover_owned_course_without_double_grant():
    from tests.test_workflow import course_setup,order_setup,issue,refund
    from app.models import Entitlement
    a,*_=await account('superadmin');s,u,*_=await account();c,l,asset,shop=await course_setup(a);o,i=await order_setup(a,shop);code=await issue(a,i)
    first=await ok(s,'POST','/redeem',{'code':code['plaintext']})
    replay=await s.call('POST','/redeem',{'code':code['plaintext']})
    assert replay.status_code==409 and replay.json()['code']=='ALREADY_REDEEMED_BY_YOU'
    assert any(x['id']==c['id'] for x in (await ok(s,'GET','/me/courses'))['items'])
    with SessionLocal() as db:assert db.scalar(select(func.count()).select_from(Entitlement).where(Entitlement.order_item_id==i['id']))==1
    await refund(a,i)
    replay=await s.call('POST','/redeem',{'code':code['plaintext']})
    assert replay.status_code==409 and replay.json()['code']=='CODE_UNAVAILABLE'

@pytest.mark.asyncio
async def test_body_limit_checks_content_length_and_streamed_json():
    c=Client();await c.call('GET','/auth/csrf');read=[]
    async def oversized():read.append(True);yield b'{}'
    r=await c.http.post('/api/v1/auth/register',headers={'x-csrf-token':c.csrf,'content-type':'application/json','content-length':'70000'},content=oversized())
    assert r.status_code==413 and not read
    async def chunked():yield b'{"username":"'+b'a'*40000;yield b'a'*40000+b'"}'
    r=await c.http.post('/api/v1/auth/register',headers={'x-csrf-token':c.csrf,'content-type':'application/json'},content=chunked())
    assert r.status_code==413 and r.json()['code']=='PAYLOAD_TOO_LARGE'

@pytest.mark.asyncio
async def test_slow_authorized_upload_does_not_block_other_users(monkeypatch):
    from app.protection import admission
    a,*_=await account('asset_manager');entered=asyncio.Event();release=asyncio.Event()
    raw=(Path(__file__).resolve().parents[2]/'data/demo.mp4').read_bytes()
    async def slow():
        yield b'--slow\r\nContent-Disposition: form-data; name="file"; filename="test.mp4"\r\nContent-Type: video/mp4\r\n\r\n'
        entered.set();await release.wait();yield raw;yield b'\r\n--slow--\r\n'
    with monkeypatch.context() as m:
        m.setitem(admission.limits,'upload',1)
        task=asyncio.create_task(a.http.post('/api/v1/admin/assets',headers={'x-csrf-token':a.csrf,'content-type':'multipart/form-data; boundary=slow'},content=slow()))
        try:
            await asyncio.wait_for(entered.wait(),2)
            healthy=await asyncio.wait_for(a.call('GET','/health'),1)
            assert healthy.status_code==200
            rejected=await a.call('POST','/admin/assets',files={'file':('test.mp4',raw,'video/mp4')})
            assert rejected.status_code==503 and rejected.headers['retry-after']=='2'
        finally:release.set()
        finished=await asyncio.wait_for(task,4);assert finished.status_code==201,finished.text

@pytest.mark.asyncio
async def test_abusive_ip_is_limited_while_another_client_stays_healthy(monkeypatch):
    from app.protection import admission
    c=Client();await c.call('GET','/auth/csrf')
    with monkeypatch.context() as m:
        m.setattr(admission,'burst',5);m.setattr(admission,'refill',0)
        results=[await c.call('GET','/health') for _ in range(15)]
        assert any(r.status_code==429 for r in results)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app,client=('203.0.113.2',123)),base_url='http://localhost:5173') as legitimate:
            assert (await legitimate.get('/api/v1/health')).status_code==200

def test_forwarded_address_is_only_accepted_from_configured_proxy():
    from app.protection import client_address,Admission
    assert client_address({'client':('198.51.100.1',1),'headers':[(b'x-forwarded-for',b'203.0.113.4')]})=='198.51.100.1'
    assert client_address({'client':('127.0.0.1',1),'headers':[(b'x-forwarded-for',b'203.0.113.4')]})=='203.0.113.4'
    assert client_address({'client':('127.0.0.1',1),'headers':[(b'x-forwarded-for',b'invalid')]})=='127.0.0.1'
    local=Admission()
    for n in range(5000):
        assert local.admit(str(n),'request')==0;local.leave(str(n),'request');local.audit_allowed(str(n))
    assert len(local.buckets)<=4096 and len(local.audit_windows)<=2048 and not local.counts

@pytest.mark.asyncio
async def test_database_lock_timeout_returns_retryable_response_and_recovers():
    from tests.test_workflow import course_setup
    from app.models import Course
    a,*_=await account('superadmin');c,l,asset,shop=await course_setup(a)
    with SessionLocal() as blocker:
        blocker.scalar(select(Course).where(Course.id==c['id']).with_for_update())
        r=await asyncio.wait_for(a.call('PATCH','/admin/courses/'+c['id'],{'title':'blocked-update'}),4)
        assert r.status_code==503 and r.headers['retry-after']=='2'
        blocker.rollback()
    r=await a.call('PATCH','/admin/courses/'+c['id'],{'title':'recovered-update'});assert r.status_code==200
