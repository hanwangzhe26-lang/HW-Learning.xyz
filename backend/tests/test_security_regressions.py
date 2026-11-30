import asyncio,secrets
from datetime import timedelta
import pytest,httpx
from sqlalchemy import select
from app.core import SessionLocal
from app.models import *
from tests.test_workflow import account,ok,course_setup,order_setup,issue,refund,Client,unique

@pytest.mark.asyncio
async def test_malformed_csrf_header_is_rejected_without_server_error():
    c=Client();await c.call('GET','/auth/csrf')
    c.http._transport.raise_app_exceptions=False
    r=await c.http.post('/api/v1/auth/logout',headers=[(b'x-csrf-token',b'\xff')])
    assert r.status_code==403,r.text

@pytest.mark.asyncio
async def test_csrf_bootstrap_is_stable_across_tabs():
    c=Client();first=(await c.http.get('/api/v1/auth/csrf')).json()['csrf_token']
    second=(await c.http.get('/api/v1/auth/csrf')).json()['csrf_token']
    assert first==second,'Opening another tab must not invalidate existing tab CSRF state'

@pytest.mark.asyncio
async def test_partial_refund_not_relabelled_paid_by_repeat_verification():
    a,*_=await account('superadmin');c,l,asset,shop=await course_setup(a)
    o=await ok(a,'POST','/admin/orders',{'shop_id':shop['id'],'external_order_id':'MULTI-'+unique(),'source':'demo','items':[{'external_line_id':str(n),'sku':'SKU1','amount':10000} for n in (1,2)]},201)
    for i in o['items']:await ok(a,'POST','/admin/order-items/'+i['id']+'/verify-payment',{'reason':'人工核验测试'})
    await refund(a,o['items'][0]);await ok(a,'POST','/admin/order-items/'+o['items'][1]['id']+'/verify-payment',{'reason':'重复核验测试'})
    with SessionLocal() as db:assert db.get(Order,o['id']).status=='partially_refunded'

@pytest.mark.asyncio
async def test_invalid_range_cannot_raise_integer_conversion_error():
    a,*_=await account('superadmin');s,*_=await account();c,l,asset,shop=await course_setup(a);o,i=await order_setup(a,shop);code=await issue(a,i);await ok(s,'POST','/redeem',{'code':code['plaintext']});g=await ok(s,'POST','/lessons/'+l['id']+'/play-sessions',{})
    s.http._transport.raise_app_exceptions=False
    r=await s.call('GET','/media/'+g['session_id'],headers={'range':'bytes='+('9'*5000)+'-'})
    assert r.status_code==416,r.text

@pytest.mark.asyncio
async def test_concurrent_password_changes_only_one_can_use_old_password():
    a,u,name,pw=await account();b=Client();await b.login(name,pw)
    results=await asyncio.gather(a.call('POST','/auth/password/change',{'old_password':pw,'new_password':pw+'A'}),b.call('POST','/auth/password/change',{'old_password':pw,'new_password':pw+'B'}))
    codes=sorted(r.status_code for r in results)
    assert codes[0]==200 and codes[1] in (401,403),codes

@pytest.mark.asyncio
async def test_huge_order_amount_is_validation_error_not_db_overflow():
    a,*_=await account('superadmin');c,l,asset,shop=await course_setup(a);a.http._transport.raise_app_exceptions=False
    r=await a.call('POST','/admin/orders',{'shop_id':shop['id'],'external_order_id':unique(),'items':[{'external_line_id':'1','sku':'SKU1','amount':10**40}]})
    assert r.status_code==422,r.text

@pytest.mark.asyncio
async def test_auditor_operator_and_student_cannot_change_roles():
    admin,*_=await account('superadmin');student,u,*_=await account()
    for actor in (student,(await account('operator'))[0],(await account('auditor'))[0]):
        r=await actor.call('PATCH','/admin/users/'+u['id']+'/roles',{'roles':['superadmin'],'reason':'尝试越权变更角色'})
        assert r.status_code==403

@pytest.mark.asyncio
async def test_same_user_other_login_cannot_copy_playback_link():
    a,*_=await account('superadmin');s,u,name,pw=await account();other=Client();await other.login(name,pw)
    c,l,asset,shop=await course_setup(a);o,i=await order_setup(a,shop);code=await issue(a,i);await ok(s,'POST','/redeem',{'code':code['plaintext']});g=await ok(s,'POST','/lessons/'+l['id']+'/play-sessions',{})
    assert (await other.call('GET','/media/'+g['session_id'],headers={'range':'bytes=0-31'})).status_code==403
    await ok(s,'POST','/auth/logout');assert (await s.call('GET','/media/'+g['session_id'])).status_code==401

@pytest.mark.asyncio
async def test_sql_and_html_input_is_data_not_executable():
    a,*_=await account('superadmin');title="<img src=x onerror=alert(1)> ' OR 1=1 --"
    c=await ok(a,'POST','/admin/courses',{'code':'XSS-'+unique(),'title':title},201)
    result=await ok(a,'GET','/admin/courses?q='+httpx.QueryParams({'q':title})['q'])
    assert any(x['id']==c['id'] and x['title']==title for x in result['items'])
    r=await a.call('POST','/admin/courses',{'code':unique(),'title':'blocked','cover':'javascript:alert(1)'})
    assert r.status_code==422

@pytest.mark.asyncio
async def test_video_probe_timeout_is_controlled_and_leaves_no_orphan(monkeypatch):
    from pathlib import Path
    from app.core import MEDIA
    from app import adapters
    import subprocess
    a,*_=await account('superadmin');raw=(Path(__file__).resolve().parents[2]/'data/demo.mp4').read_bytes();before=set(MEDIA.iterdir())
    def timeout(*args,**kwargs):raise subprocess.TimeoutExpired('ffprobe',20)
    with monkeypatch.context() as m:
        m.setattr(adapters.subprocess,'run',timeout)
        r=await a.call('POST','/admin/assets',files={'file':('slow.mp4',raw,'video/mp4')})
    assert r.status_code==422 and r.json()['code']=='INVALID_ASSET'
    assert set(MEDIA.iterdir())==before

@pytest.mark.asyncio
async def test_strict_money_and_registration_mass_assignment():
    a,*_=await account('superadmin');c,l,asset,shop=await course_setup(a)
    for amount in [True,10.5,-1]:
        r=await a.call('POST','/admin/orders',{'shop_id':shop['id'],'external_order_id':unique(),'items':[{'external_line_id':'1','sku':'SKU1','amount':amount}]})
        assert r.status_code==422
    guest=Client();r=await guest.call('POST','/auth/register',{'username':'u'+unique(),'password':secrets.token_urlsafe(16),'roles':['superadmin']});assert r.status_code==422

@pytest.mark.asyncio
async def test_expired_entitlement_is_not_usable_even_if_status_active():
    a,*_=await account('superadmin');s,*_=await account();c,l,asset,shop=await course_setup(a);o,i=await order_setup(a,shop);code=await issue(a,i);e=await ok(s,'POST','/redeem',{'code':code['plaintext']});g=await ok(s,'POST','/lessons/'+l['id']+'/play-sessions',{})
    with SessionLocal.begin() as db:db.get(Entitlement,e['entitlement_id']).expires_at=now()-timedelta(seconds=1)
    assert (await s.call('GET','/media/'+g['session_id'],headers={'range':'bytes=0-31'})).status_code==403
    assert not any(x['id']==c['id'] for x in (await ok(s,'GET','/me/courses'))['items'])

@pytest.mark.asyncio
async def test_refund_races_playback_replacement_without_deadlock_or_live_rights():
    a,*_=await account('superadmin');s,*_=await account();c,l,asset,shop=await course_setup(a)
    for _ in range(5):
        o,i=await order_setup(a,shop);code=await issue(a,i);e=await ok(s,'POST','/redeem',{'code':code['plaintext']});await ok(s,'POST','/lessons/'+l['id']+'/play-sessions',{})
        result=await asyncio.wait_for(asyncio.gather(s.call('POST','/lessons/'+l['id']+'/play-sessions',{'replace_existing':True}),a.call('POST','/admin/order-items/'+i['id']+'/refunds',{'reason':'播放替换并发退款','external_refund_id':unique()})),timeout=8)
        assert result[0].status_code in (200,403) and result[1].status_code==200
        with SessionLocal() as db:assert not db.scalar(select(PlaySession.id).where(PlaySession.entitlement_id==e['entitlement_id'],PlaySession.status=='active'))
