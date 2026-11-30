"""Real HTTP acceptance through the Vite same-origin reverse proxy; no browser or mock DB."""
import os,sys,secrets,uuid,json,time
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
port=os.environ.get('HW_WEB_PORT','5173');base='http://127.0.0.1:'+port
marker=root/'data/http-smoke-marker.json'
def client():
    c=httpx.Client(base_url=base,timeout=40,trust_env=False);t=c.get('/api/v1/auth/csrf').json()['csrf_token'];c.headers.update({'x-csrf-token':t,'origin':os.environ['APP_ORIGIN']});return c
steps=[]
def call(c,method,path,status=200,**kw):
    r=c.request(method,'/api/v1'+path,**kw)
    if r.status_code!=status:raise AssertionError(f'{method} {path} expected {status}; got {r.status_code}: {r.text[:300]}')
    steps.append({'method':method,'path':path,'status':r.status_code})
    return r
admin=client();call(admin,'POST','/auth/login',json={'username':os.environ['HW_ADMIN_USERNAME'],'password':os.environ['HW_ADMIN_PASSWORD']})
assert '<div id="app">' in admin.get('/').text
if '--verify-only' in sys.argv:
    m=json.loads(marker.read_text());c=call(admin,'GET','/courses/'+m['course_id']).json();assert c['title']==m['title']
    orders=call(admin,'GET','/admin/orders?q='+m['order_name']).json();assert orders['total']==1 and orders['items'][0]['status']=='refunded'
    # Query original asset via paginated API to prove file metadata survived.
    page=1;found=False
    while not found:
        assets=call(admin,'GET','/admin/assets?p='+str(page)).json()
        for a in assets['items']:
            if a['id']==m['asset_id']:
                assert a['sha256']==m['sha256'];found=True
                r=admin.get('/api/v1/admin/assets/'+a['id']+'/source');assert r.status_code==200
                import hashlib
                assert hashlib.sha256(r.content).hexdigest()==m['sha256']
        if page*20>=assets['total']:break
        page+=1
    assert found
    # Archive only this test harness's clearly identified courses; keep all records for evidence.
    page=1
    while True:
        listing=call(admin,'GET','/admin/courses?p='+str(page)).json()
        for item in listing['items']:
            if item['code'].startswith('HTTP-') and item['title'].startswith('真实HTTP闭环测试-') and item['description']=='本地演示课程，仅测试素材' and item['status']=='published':
                call(admin,'PATCH','/admin/courses/'+item['id'],json={'status':'archived'})
        if page*20>=listing['total']:break
        page+=1
    print(json.dumps({'restart_persistence':'passed','checks':len(steps),'database':'PostgreSQL','course_and_refunded_order_and_private_video':'persisted'},ensure_ascii=False));raise SystemExit(0)
tag=uuid.uuid4().hex[:12]
with (root/'data/demo.mp4').open('rb') as f:a=call(admin,'POST','/admin/assets',201,files={'file':('demo.mp4',f,'video/mp4')}).json()
c=call(admin,'POST','/admin/courses',201,json={'code':'HTTP-'+tag,'title':'真实HTTP闭环测试-'+tag,'description':'本地演示课程，仅测试素材'}).json()
l=call(admin,'POST','/admin/courses/'+c['id']+'/lessons',201,json={'title':'授权播放验证','sort_order':1,'asset_id':a['id'],'duration':30}).json()
call(admin,'PATCH','/admin/courses/'+c['id'],json={'status':'published'})
shop=call(admin,'POST','/admin/shops',201,json={'channel':'manual','external_shop_id':'DEMO-HTTP-'+tag}).json()
call(admin,'POST','/admin/product-mappings',201,json={'shop_id':shop['id'],'external_sku':'HTTP-SKU','course_id':c['id']})
order_name='DEMO-HTTP-'+tag
o=call(admin,'POST','/admin/orders',201,json={'shop_id':shop['id'],'external_order_id':order_name,'source':'demo','items':[{'external_line_id':'1','sku':'HTTP-SKU','quantity':1,'amount':19900}]}).json();i=o['items'][0]
call(admin,'POST','/admin/order-items/'+i['id']+'/verify-payment',json={'reason':'本地HTTP演示核单'})
code=call(admin,'POST','/admin/order-items/'+i['id']+'/redeem-codes',201,json={'days':30}).json()
s=client();creds={'username':'httpstudent_'+tag,'password':secrets.token_urlsafe(20)}
call(s,'POST','/auth/register',201,json=creds);call(s,'POST','/auth/login',json=creds)
assert call(s,'GET','/auth/me').json()['username']==creds['username']
call(s,'POST','/redeem',json={'code':code['plaintext']})
assert call(s,'GET','/me/courses').json()['total']==1
play=call(s,'POST','/lessons/'+l['id']+'/play-sessions',json={}).json()
r=call(s,'GET','/media/'+play['session_id'],206,headers={'range':'bytes=0-1023'});assert len(r.content)==1024
call(s,'PUT','/lessons/'+l['id']+'/progress',json={'position_seconds':17});assert call(s,'GET','/lessons/'+l['id']+'/progress').json()['position_seconds']==17
start=time.monotonic();call(admin,'POST','/admin/order-items/'+i['id']+'/refunds',json={'external_refund_id':'HTTP-'+tag,'reason':'HTTP闭环整行退款'})
call(s,'GET','/media/'+play['session_id'],403,headers={'range':'bytes=0-1023'});elapsed=time.monotonic()-start
call(s,'POST','/lessons/'+l['id']+'/play-sessions',403,json={});assert call(s,'GET','/me/courses').json()['total']==0
marker.write_text(json.dumps({'course_id':c['id'],'title':c['title'],'order_name':order_name,'asset_id':a['id'],'sha256':a['sha256']}))
print(json.dumps({'real_http_workflow':'passed','checks':len(steps),'refund_to_next_media_denial_seconds':round(elapsed,4),'video_range':'206 / 1024 bytes','progress':'17 seconds persisted','refund':'media and new playback denied'},ensure_ascii=False))
