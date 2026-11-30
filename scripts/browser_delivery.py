"""Opt-in local QA: prepare one DEMO delivery via real API, then accept one private refund signal.
No public test endpoint, no role bypass, no credentials printed or included in deliverables.
"""
import os,json,secrets,time,subprocess
from pathlib import Path
import httpx
if os.environ.get('APP_ENV')!='local':raise SystemExit('Local QA only')
root=Path(__file__).resolve().parents[1];folder=Path('/workspace/shared/hw-learning-mobile');folder.mkdir(parents=True,exist_ok=True);folder.chmod(0o700)
signal=folder/'refund.request';signal.unlink(missing_ok=True);receipt=folder/'delivery.json';receipt.unlink(missing_ok=True)
client=httpx.Client(base_url='http://127.0.0.1:8000/api/v1',timeout=30,trust_env=False,headers={'origin':os.environ['APP_ORIGIN']})
for _ in range(100):
    try:
        if client.get('/health').status_code==200:break
    except httpx.HTTPError:pass
    time.sleep(.1)
else:raise SystemExit('QA API not ready')
token=client.get('/auth/csrf').json()['csrf_token'];client.headers['x-csrf-token']=token

def call(method,path,data=None,**kwargs):
    r=client.request(method,path,json=data,**kwargs)
    if not r.is_success:raise RuntimeError(f'Local QA request failed: {method} {path}: {r.status_code}')
    return r.json()
call('POST','/auth/login',{'username':os.environ['HW_ADMIN_USERNAME'],'password':os.environ['HW_ADMIN_PASSWORD']})
tag=secrets.token_hex(5);video=root/'data/mobile-test.mp4'
if not video.exists():
    r=subprocess.run(['ffmpeg','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=24:duration=20','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(video)],capture_output=True)
    if r.returncode:raise SystemExit('QA video generation failed')
with video.open('rb') as f:a=call('POST','/admin/assets',files={'file':('mobile-demo.mp4',f,'video/mp4')})
c=call('POST','/admin/courses',{'code':'MOBILE-QA-'+tag,'title':'手机验收 · 授权播放演示','description':'自动验收专用测试素材，不代表正式课程'})
l=call('POST','/admin/courses/'+c['id']+'/lessons',{'title':'手机视频播放与退款撤权测试','sort_order':1,'duration':20,'asset_id':a['id']})
call('PATCH','/admin/courses/'+c['id'],{'status':'published'})
shop=call('POST','/admin/shops',{'channel':'manual','external_shop_id':'DEMO-MOBILE-'+tag})
call('POST','/admin/product-mappings',{'shop_id':shop['id'],'external_sku':'MOBILE-TEST','course_id':c['id']})
o=call('POST','/admin/orders',{'shop_id':shop['id'],'external_order_id':'DEMO-MOBILE-'+tag,'source':'demo','items':[{'external_line_id':'1','sku':'MOBILE-TEST','amount':100}]});i=o['items'][0]
call('POST','/admin/order-items/'+i['id']+'/verify-payment',{'reason':'独立手机尺寸验收演示订单，无真实交易'})
code=call('POST','/admin/order-items/'+i['id']+'/redeem-codes',{'days':1})
state={'course_id':c['id'],'lesson_id':l['id'],'order_item_id':i['id'],'code':code['plaintext'],'refund_complete':False}
def save():
    fd=os.open(receipt,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f:json.dump(state,f)
save();print('Local mobile DEMO delivery prepared; private receipt written',flush=True)
for _ in range(6000):
    if signal.exists():
        signal.unlink();call('POST','/admin/order-items/'+i['id']+'/refunds',{'external_refund_id':'DEMO-MOBILE-'+tag,'reason':'手机播放验收后整行退款，验证实际撤权'})
        state.pop('code',None);state['refund_complete']=True;save();print('Local mobile DEMO refund confirmed',flush=True);break
    time.sleep(.2)
else:print('Local mobile QA timed out; no refund signal was submitted',flush=True)
