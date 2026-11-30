"""Independent purchase-state oracle and operational recovery checks, real PostgreSQL."""
import random
import pytest
from tests.test_workflow import account,course_setup,order_setup,issue,refund,ok

@pytest.mark.asyncio
@pytest.mark.parametrize('seed',[19,43,71])
async def test_purchase_state_sequences_match_independent_access_oracle(seed):
    rng=random.Random(seed);admin,*_=await account('superadmin');student,*_=await account()
    course,lesson,asset,shop=await course_setup(admin)
    expected={}  # Oracle uses commands we intentionally completed, never production status helpers.
    rows=[]
    for _ in range(5):
        order,item=await order_setup(admin,shop);code=await issue(admin,item)
        entitlement=await ok(student,'POST','/redeem',{'code':code['plaintext']})
        expected[item['id']]=True;rows.append((item,entitlement))
    rng.shuffle(rows)
    for index,(item,entitlement) in enumerate(rows):
        if rng.choice([True,False]):await refund(admin,item)
        else:await ok(admin,'POST','/admin/entitlements/'+entitlement['entitlement_id']+'/revoke',{'reason':'state oracle deliberate revocation'})
        expected[item['id']]=False
        owned=await ok(student,'GET','/me/courses')
        should_own=any(expected.values())
        assert any(c['id']==course['id'] for c in owned['items'])==should_own
        grant=await student.call('POST','/lessons/'+lesson['id']+'/play-sessions',{'replace_existing':True})
        assert grant.status_code==(200 if should_own else 403)
        if should_own:
            media=await student.call('GET','/media/'+grant.json()['session_id'],headers={'range':'bytes=0-31'})
            assert media.status_code==206 and len(media.content)==32
        with __import__('app.core',fromlist=['SessionLocal']).SessionLocal() as db:
            from sqlalchemy import select,func
            from app.models import Entitlement
            active=db.scalar(select(func.count()).select_from(Entitlement).where(Entitlement.course_id==course['id'],Entitlement.status=='active'))
            assert active==sum(expected.values())

@pytest.mark.asyncio
async def test_disabled_account_can_recover_after_operator_reenables_it():
    admin,*_=await account('superadmin');student,user,name,password=await account()
    course,lesson,asset,shop=await course_setup(admin);order,item=await order_setup(admin,shop);code=await issue(admin,item)
    await ok(student,'POST','/redeem',{'code':code['plaintext']});grant=await ok(student,'POST','/lessons/'+lesson['id']+'/play-sessions',{})
    await ok(admin,'PATCH','/admin/users/'+user['id']+'/status',{'status':'disabled','reason':'temporary operational review'})
    assert (await student.call('GET','/media/'+grant['session_id'])).status_code in (401,403)
    await ok(admin,'PATCH','/admin/users/'+user['id']+'/status',{'status':'active','reason':'review complete restore access'})
    assert (await student.login(name,password)).status_code==200
    recovered=await ok(student,'POST','/lessons/'+lesson['id']+'/play-sessions',{'replace_existing':True})
    assert (await student.call('GET','/media/'+recovered['session_id'],headers={'range':'bytes=0-31'})).status_code==206

@pytest.mark.asyncio
async def test_course_and_lesson_unpublish_restore_does_not_destroy_paid_rights():
    admin,*_=await account('superadmin');student,*_=await account();course,lesson,asset,shop=await course_setup(admin)
    order,item=await order_setup(admin,shop);code=await issue(admin,item);await ok(student,'POST','/redeem',{'code':code['plaintext']})
    grant=await ok(student,'POST','/lessons/'+lesson['id']+'/play-sessions',{})
    await ok(admin,'PATCH','/admin/courses/'+course['id'],{'status':'archived'})
    assert (await student.call('GET','/media/'+grant['session_id'])).status_code in (403,404)
    await ok(admin,'PATCH','/admin/courses/'+course['id'],{'status':'published'})
    await ok(admin,'PATCH','/admin/lessons/'+lesson['id'],{'status':'archived'})
    assert (await student.call('POST','/lessons/'+lesson['id']+'/play-sessions',{'replace_existing':True})).status_code in (403,404)
    await ok(admin,'PATCH','/admin/lessons/'+lesson['id'],{'status':'active'})
    recovered=await ok(student,'POST','/lessons/'+lesson['id']+'/play-sessions',{'replace_existing':True})
    assert (await student.call('GET','/media/'+recovered['session_id'],headers={'range':'bytes=0-31'})).status_code==206

@pytest.mark.asyncio
async def test_slow_body_deadline_returns_408_and_service_recovers(monkeypatch):
    import asyncio
    from app import protection
    from tests.test_workflow import Client
    c=Client();await c.call('GET','/auth/csrf')
    async def slow():
        yield b'{';await asyncio.sleep(.2);yield b'}'
    with monkeypatch.context() as m:
        m.setattr(protection,'MAX_BODY_SECONDS',.04)
        result=await c.http.post('/api/v1/auth/register',headers={'x-csrf-token':c.csrf,'content-type':'application/json'},content=slow())
    assert result.status_code==408 and result.json()['code']=='REQUEST_TIMEOUT'
    assert (await c.call('GET','/health')).status_code==200
    assert not protection.admission.counts

@pytest.mark.asyncio
async def test_one_ip_cannot_fill_all_normal_request_slots(monkeypatch):
    import asyncio,httpx
    from app import main,protection
    from tests.test_workflow import Client
    c=Client();await c.call('GET','/auth/csrf');release=asyncio.Event();entered=0;all_entered=asyncio.Event()
    async def held_body():
        nonlocal entered
        yield b'{';entered+=1
        if entered==3:all_entered.set()
        await release.wait();yield b'}'
    tasks=[]
    with monkeypatch.context() as m:
        m.setattr(protection.admission,'per_ip',3)
        try:
            for _ in range(3):tasks.append(asyncio.create_task(c.http.post('/api/v1/auth/register',headers={'x-csrf-token':c.csrf,'content-type':'application/json'},content=held_body())))
            await asyncio.wait_for(all_entered.wait(),2)
            assert (await c.call('GET','/health')).status_code==429
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app,client=('203.0.113.17',1)),base_url='http://localhost:5173') as other:
                assert (await other.get('/api/v1/health')).status_code==200
        finally:
            release.set();results=await asyncio.gather(*tasks)
        assert all(r.status_code==422 for r in results)
    assert (await c.call('GET','/health')).status_code==200
    assert not protection.admission.counts

@pytest.mark.asyncio
async def test_request_body_deadline_does_not_cut_off_finished_body_streams(monkeypatch):
    import asyncio
    from app import protection
    sent=[];calls=0
    async def receive():
        nonlocal calls
        calls+=1
        if calls==1:return {'type':'http.request','body':b'','more_body':False}
        await asyncio.sleep(.03)
        return {'type':'http.disconnect'}
    async def app(scope,receive,send):
        assert (await receive())['type']=='http.request'
        assert (await receive())['type']=='http.disconnect'
        await send({'type':'http.response.start','status':200,'headers':[]})
        await send({'type':'http.response.body','body':b'ok'})
    async def send(message):sent.append(message)
    with monkeypatch.context() as m:
        m.setattr(protection,'MAX_BODY_SECONDS',.01)
        await protection.RequestProtection(app)({'type':'http','path':'/api/v1/health','method':'GET','client':('203.0.113.18',1),'headers':[]},receive,send)
    assert sent[0]['status']==200 and not protection.admission.counts
