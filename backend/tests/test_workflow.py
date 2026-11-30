import asyncio, uuid, secrets, time
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
import pytest, httpx
from sqlalchemy import select, text, func, update
from sqlalchemy.exc import DBAPIError
from app.main import app
from app.core import SessionLocal,passwords,code_hash,MEDIA,engine
from app.models import *

P='/api/v1'
def unique():return uuid.uuid4().hex[:16]
class Client:
    def __init__(self):self.http=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://localhost:5173');self.csrf=''
    async def call(self,method,path,data=None,**kwargs):
        if not self.csrf:self.csrf=(await self.http.get(P+'/auth/csrf')).json()['csrf_token']
        headers={**kwargs.pop('headers',{}),'x-csrf-token':self.csrf}
        return await self.http.request(method,P+path,json=data,headers=headers,**kwargs)
    async def login(self,user,password):return await self.call('POST','/auth/login',{'username':user,'password':password})
async def account(role=None):
    c=Client();user='u'+unique();pw=secrets.token_urlsafe(18)
    r=await c.call('POST','/auth/register',{'username':user,'password':pw});assert r.status_code==201,r.text
    u=r.json()
    if role:
        with SessionLocal.begin() as db:db.add(UserRole(user_id=u['id'],role=role))
    assert (await c.login(user,pw)).status_code==200
    return c,u,user,pw
async def ok(c,method,path,data=None,status=200):
    r=await c.call(method,path,data);assert r.status_code==status,r.text;return r.json()
async def course_setup(admin):
    # Valid, locally generated H.264 video; no mock asset metadata.
    from pathlib import Path
    raw=(Path(__file__).resolve().parents[2]/'data/demo.mp4').read_bytes()
    r=await admin.call('POST','/admin/assets',files={'file':('test.mp4',raw,'video/mp4')});assert r.status_code==201,r.text;a=r.json()
    c=await ok(admin,'POST','/admin/courses',{'code':'C'+unique(),'title':'测试课程','description':'本地测试素材'},201)
    l=await ok(admin,'POST','/admin/courses/'+c['id']+'/lessons',{'title':'课时一','sort_order':1,'asset_id':a['id'],'duration':60},201)
    await ok(admin,'PATCH','/admin/courses/'+c['id'],{'status':'published'})
    shop=await ok(admin,'POST','/admin/shops',{'channel':'taobao','external_shop_id':'demo-'+unique()},201)
    await ok(admin,'POST','/admin/product-mappings',{'shop_id':shop['id'],'external_sku':'SKU1','course_id':c['id']},201)
    return c,l,a,shop
async def order_setup(admin,shop,verified=True):
    o=await ok(admin,'POST','/admin/orders',{'shop_id':shop['id'],'external_order_id':'DEMO-'+unique(),'source':'demo','items':[{'external_line_id':'1','sku':'SKU1','quantity':1,'amount':10000}]},201);i=o['items'][0]
    if verified:await ok(admin,'POST','/admin/order-items/'+i['id']+'/verify-payment',{'reason':'核验演示订单付款'})
    return o,i
async def issue(admin,i):return await ok(admin,'POST','/admin/order-items/'+i['id']+'/redeem-codes',{'days':30},201)
async def refund(admin,i,key=None):return await ok(admin,'POST','/admin/order-items/'+i['id']+'/refunds',{'reason':'演示整行退款','external_refund_id':key or unique()})

@pytest.mark.asyncio
async def test_s0_health_and_database_schema():
    c=Client();r=await c.call('GET','/health');assert r.status_code==200 and r.json()['database']=='postgresql'
    with SessionLocal() as db: assert db.scalar(text("select count(*) from information_schema.tables where table_schema='public'"))>=18
@pytest.mark.asyncio
async def test_a01_auth_password_sessions_and_persistence():
    c,u,name,pw=await account();other=Client();await other.login(name,pw)
    assert (await other.call('GET','/auth/me')).json()['id']==u['id']
    await ok(c,'POST','/auth/sessions/revoke-others');assert (await other.call('GET','/auth/me')).status_code==401
    with SessionLocal() as db: assert db.get(User,u['id']).password_hash.startswith('$argon2id$')
    await ok(c,'POST','/auth/password/change',{'old_password':pw,'new_password':pw+'x'})
    assert (await c.call('GET','/auth/me')).status_code==401
    assert (await c.login(name,pw+'x')).status_code==200
    await ok(c,'POST','/auth/logout');assert (await c.call('GET','/auth/me')).status_code==401
@pytest.mark.asyncio
async def test_a02_a03_rbac_csrf_and_source_isolation():
    student,*_=await account();operator,*_=await account('operator');auditor,*_=await account('auditor')
    assert (await student.call('GET','/admin/dashboard')).status_code==403
    assert (await operator.call('GET','/admin/assets')).status_code==403
    assert (await operator.call('GET','/admin/assets/'+unique()+'/source')).status_code==403
    assert (await auditor.call('POST','/admin/courses',{'code':unique(),'title':'bad'})).status_code==403
    assert (await student.http.post(P+'/auth/logout')).status_code==403
    assert (await student.call('POST','/auth/logout',headers={'origin':'https://evil.example'})).status_code==403
@pytest.mark.asyncio
async def test_a04_upload_publish_metadata_and_integrity():
    a,*_=await account('superadmin');c,l,asset,shop=await course_setup(a)
    public=Client();data=await ok(public,'GET','/courses/'+c['id'])
    assert 'asset_id' not in str(data) and 'private_object_key' not in str(data)
    with SessionLocal() as db:
        stored=db.get(VideoAsset,asset['id']);import hashlib
        assert hashlib.sha256((MEDIA/stored.private_object_key).read_bytes()).hexdigest()==asset['sha256']
    r=await a.call('POST','/admin/assets',files={'file':('../../bad.mp4',b'not a video','video/mp4')});assert r.status_code==422
@pytest.mark.asyncio
async def test_a05_a06_a10_a11_real_delivery_range_progress_and_idor():
    a,*_=await account('superadmin');s,u,*_=await account();other,*_=await account();c,l,asset,shop=await course_setup(a)
    assert (await s.call('POST','/lessons/'+l['id']+'/play-sessions',{})).status_code==403
    o,i=await order_setup(a,shop);code=await issue(a,i);await ok(s,'POST','/redeem',{'code':code['plaintext']})
    with SessionLocal() as db:
        x=db.scalar(select(Entitlement).where(Entitlement.order_item_id==i['id']));assert x.user_id==u['id'] and x.course_id==c['id']
        assert db.get(RedeemCode,code['id']).code_hmac==code_hash(code['plaintext'])
    grant=await ok(s,'POST','/lessons/'+l['id']+'/play-sessions',{})
    assert u['public_code'] in grant['watermark']
    r=await s.call('GET','/media/'+grant['session_id'],headers={'range':'bytes=0-31'});assert r.status_code==206 and len(r.content)==32 and r.headers['content-range'].startswith('bytes 0-31/')
    assert (await other.call('GET','/media/'+grant['session_id'])).status_code==403
    assert (await s.call('GET','/media/'+grant['session_id'],headers={'range':'bytes=999999999-'})).status_code==416
    await ok(s,'PUT','/lessons/'+l['id']+'/progress',{'position_seconds':42});assert (await ok(s,'GET','/lessons/'+l['id']+'/progress'))['position_seconds']==42
    assert (await other.call('PUT','/lessons/'+l['id']+'/progress',{'position_seconds':1})).status_code==403
@pytest.mark.asyncio
async def test_a07_concurrent_redeem_one_success():
    a,*_=await account('superadmin');s,*_=await account();s2,*_=await account();c,l,asset,shop=await course_setup(a);o,i=await order_setup(a,shop);code=await issue(a,i)
    results=await asyncio.gather(s.call('POST','/redeem',{'code':code['plaintext']}),s2.call('POST','/redeem',{'code':code['plaintext']}))
    assert sorted(r.status_code for r in results)==[200,409]
    with SessionLocal() as db: assert db.scalar(select(func.count()).select_from(Entitlement).where(Entitlement.order_item_id==i['id']))==1
@pytest.mark.asyncio
async def test_a08_a09_invalid_expired_void_unpaid_and_duplicates():
    a,*_=await account('superadmin');s,*_=await account();c,l,asset,shop=await course_setup(a);o,i=await order_setup(a,shop,False)
    assert (await a.call('POST','/admin/order-items/'+i['id']+'/redeem-codes',{})).status_code==409
    duplicate={'shop_id':shop['id'],'external_order_id':o['external_order_id'],'source':'demo','items':[{'external_line_id':'1','sku':'SKU1','amount':10000}]}
    assert (await a.call('POST','/admin/orders',duplicate)).status_code==409
    await ok(a,'POST','/admin/order-items/'+i['id']+'/verify-payment',{'reason':'核验完成'});code=await issue(a,i)
    assert (await a.call('POST','/admin/order-items/'+i['id']+'/redeem-codes',{})).status_code==409
    await ok(a,'POST','/admin/redeem-codes/'+code['id']+'/void',{'reason':'演示作废'})
    assert (await s.call('POST','/redeem',{'code':code['plaintext']})).status_code==409
    code=await issue(a,i)
    with SessionLocal.begin() as db:db.get(RedeemCode,code['id']).expires_at=now()-timedelta(seconds=1)
    assert (await s.call('POST','/redeem',{'code':code['plaintext']})).status_code==409
    assert (await s.call('POST','/redeem',{'code':'HW-NOT-A-VALID-CODE'})).status_code==400
@pytest.mark.asyncio
async def test_a12_concurrency_timeout_and_disable():
    a,*_=await account('superadmin');s,u,*_=await account();c,l,asset,shop=await course_setup(a);o,i=await order_setup(a,shop);code=await issue(a,i);await ok(s,'POST','/redeem',{'code':code['plaintext']})
    results=await asyncio.gather(s.call('POST','/lessons/'+l['id']+'/play-sessions',{}),s.call('POST','/lessons/'+l['id']+'/play-sessions',{}));assert sorted(r.status_code for r in results)==[200,409]
    g=[r.json() for r in results if r.status_code==200][0]
    new=await ok(s,'POST','/lessons/'+l['id']+'/play-sessions',{'replace_existing':True});assert (await s.call('GET','/media/'+g['session_id'])).status_code==403
    with SessionLocal.begin() as db:db.get(PlaySession,new['session_id']).expires_at=now()-timedelta(seconds=1)
    assert (await s.call('POST','/play-sessions/'+new['session_id']+'/heartbeat')).status_code==403
    await ok(a,'PATCH','/admin/users/'+u['id']+'/status',{'status':'disabled','reason':'测试账号停用'})
    assert (await s.call('GET','/auth/me')).status_code in (401,403)
@pytest.mark.asyncio
async def test_a13_a14_refund_independent_purchase_and_revocation_window():
    a,*_=await account('superadmin');s,*_=await account();c,l,asset,shop=await course_setup(a)
    purchases=[]
    for _ in range(2):
        o,i=await order_setup(a,shop);code=await issue(a,i);await ok(s,'POST','/redeem',{'code':code['plaintext']});purchases.append(i)
    g=await ok(s,'POST','/lessons/'+l['id']+'/play-sessions',{})
    with SessionLocal() as db:session_item=db.get(Entitlement,db.get(PlaySession,g['session_id']).entitlement_id).order_item_id
    target=next(i for i in purchases if i['id']==session_item);t=time.monotonic();await refund(a,target)
    assert (await s.call('GET','/media/'+g['session_id'],headers={'range':'bytes=0-31'})).status_code==403
    print('refund to denied new media request seconds:',round(time.monotonic()-t,4))
    g2=await ok(s,'POST','/lessons/'+l['id']+'/play-sessions',{});assert (await s.call('GET','/media/'+g2['session_id'],headers={'range':'bytes=-32'})).status_code==206
    remaining=next(i for i in purchases if i['id']!=target['id']);await refund(a,remaining)
    assert (await s.call('POST','/lessons/'+l['id']+'/play-sessions',{})).status_code==403
    assert (await ok(s,'GET','/me/courses'))['total']==0
    o,i=await order_setup(a,shop);code=await issue(a,i);await refund(a,i);assert (await s.call('POST','/redeem',{'code':code['plaintext']})).status_code==409
@pytest.mark.asyncio
async def test_a15_refund_redeem_race_and_idempotency():
    a,*_=await account('superadmin');s,*_=await account();c,l,asset,shop=await course_setup(a)
    for _ in range(3):
        o,i=await order_setup(a,shop);code=await issue(a,i);key=unique();data={'reason':'并发退款验证','external_refund_id':key}
        results=await asyncio.gather(s.call('POST','/redeem',{'code':code['plaintext']}),a.call('POST','/admin/order-items/'+i['id']+'/refunds',data))
        assert results[0].status_code in (200,409) and results[1].status_code==200
        repeat=await ok(a,'POST','/admin/order-items/'+i['id']+'/refunds',data);assert repeat['id']==results[1].json()['id']
        with SessionLocal() as db:assert db.scalar(select(func.count()).select_from(Entitlement).where(Entitlement.order_item_id==i['id'],Entitlement.status=='active'))==0
@pytest.mark.asyncio
async def test_a16_a18_a19_statistics_audit_immutability_and_redaction():
    a,*_=await account('superadmin');c,l,asset,shop=await course_setup(a);o,i=await order_setup(a,shop);code=await issue(a,i)
    d=await ok(a,'GET','/admin/dashboard')
    with SessionLocal() as db:assert d['courses']==db.scalar(select(func.count()).select_from(Course))
    logs=await ok(a,'GET','/admin/audit-logs');assert logs['total']>0
    assert code['plaintext'] not in str(logs) and 'password_hash' not in str(logs)
    assert 'code_hmac' not in str(await ok(a,'GET','/admin/redeem-codes'))
    assert d['integrations']['tencent_vod']=='not_connected'
    with pytest.raises(DBAPIError):
        with engine.begin() as db:db.execute(text('UPDATE audit_logs SET reason=reason'))
    engine.dispose()
    with SessionLocal() as db:assert db.get(Order,o['id']).external_order_id==o['external_order_id']
@pytest.mark.asyncio
async def test_role_assignment_and_adapter_failure():
    from app.adapters import TencentVodProvider,TaobaoAdapter,NotConfigured
    with pytest.raises(NotConfigured):TencentVodProvider().create_playback_grant('x')
    with pytest.raises(NotConfigured):TaobaoAdapter().fetch_order('x')
    a,*_=await account('superadmin');s,u,*_=await account()
    await ok(a,'PATCH','/admin/users/'+u['id']+'/roles',{'roles':['auditor'],'reason':'授予只读审计权限'})
    assert (await s.call('GET','/admin/audit-logs')).status_code==200
    assert (await s.call('POST','/admin/shops',{'channel':'taobao','external_shop_id':unique()})).status_code==403

@pytest.mark.asyncio
async def test_stream_rechecks_authorization_between_chunks():
    from app.main import media
    from starlette.requests import Request
    a,*_=await account('superadmin');s,u,*_=await account();c,l,asset,shop=await course_setup(a);o,i=await order_setup(a,shop);code=await issue(a,i);await ok(s,'POST','/redeem',{'code':code['plaintext']});g=await ok(s,'POST','/lessons/'+l['id']+'/play-sessions',{})
    with SessionLocal() as db:
        ps=db.get(PlaySession,g['session_id']);user=db.get(User,u['id']);login=db.get(AuthSession,ps.auth_session_id)
        req=Request({'type':'http','method':'GET','path':'/api/v1/media/'+ps.id,'headers':[]});req.state.session=login
        response=media(ps.id,req,user,db)
        first=await anext(response.body_iterator);assert first
        await refund(a,i)
        with pytest.raises(StopAsyncIteration):await anext(response.body_iterator)
