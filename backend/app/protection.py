"""Bounded, local-process admission controls. PostgreSQL still owns business invariants."""
import os,time,threading,ipaddress,hashlib,uuid,asyncio
from collections import OrderedDict,Counter
from contextlib import contextmanager
from http.cookies import SimpleCookie,CookieError
from argon2 import PasswordHasher
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

def number(name,default,minimum=1):return max(minimum,int(os.environ.get(name,default)))
MAX_JSON_BYTES=number('MAX_JSON_BYTES',65536)
MAX_UPLOAD_BYTES=number('MAX_UPLOAD_BYTES',500*1024*1024)
if os.environ.get('APP_ENV') in ('preview','lan'):MAX_UPLOAD_BYTES=min(MAX_UPLOAD_BYTES,50*1024*1024)
MAX_BODY_SECONDS=number('MAX_BODY_SECONDS',20)
MAX_UPLOAD_BODY_SECONDS=number('MAX_UPLOAD_BODY_SECONDS',180)
TRUSTED_PROXY_CIDRS=tuple(ipaddress.ip_network(x.strip()) for x in os.environ.get('TRUSTED_PROXY_CIDRS','127.0.0.0/8,::1/128').split(',') if x.strip())
def client_address(scope):
    peer=(scope.get('client') or ('unknown',0))[0]
    try:
        peer_ip=ipaddress.ip_address(peer)
        if not any(peer_ip in network for network in TRUSTED_PROXY_CIDRS):return str(peer_ip)
        headers=dict(scope.get('headers',[]));raw=headers.get(b'x-forwarded-for',b'')
        if not raw or len(raw)>512:return str(peer_ip)
        entries=raw.decode('ascii').split(',')
        if len(entries)>8:return str(peer_ip)
        chain=[ipaddress.ip_address(x.strip()) for x in entries]
        for address in reversed(chain):
            if not any(address in network for network in TRUSTED_PROXY_CIDRS):return str(address)
        return str(chain[0])
    except (ValueError,UnicodeError):return peer

class Admission:
    def __init__(self):
        self.lock=threading.Lock();self.buckets=OrderedDict();self.audit_windows=OrderedDict();self.counts=Counter()
        self.per_ip=number('MAX_ACTIVE_PER_IP',16)
        self.burst=number('REQUEST_BURST',80);self.refill=float(os.environ.get('REQUEST_RATE_PER_SECOND','3'))
        self.limits={'request':number('MAX_ACTIVE_REQUESTS',96),'media':number('MAX_ACTIVE_MEDIA',128),'upload':number('MAX_ACTIVE_UPLOADS',2)}
    def admit(self,key,category,stream_key=None):
        stream_key=stream_key or key
        t=time.monotonic()
        with self.lock:
            available,last=self.buckets.pop(key,(float(self.burst),t));available=min(self.burst,available+(t-last)*self.refill)
            allowed=available>=1
            self.buckets[key]=(available-1 if allowed else available,t)
            while len(self.buckets)>4096:self.buckets.popitem(last=False)
            if not allowed:return 429
            if category!='media' and self.counts['ip:'+key]>=self.per_ip:return 429
            if self.counts[category]>=self.limits[category]:return 503
            if category=='media' and self.counts['stream:'+stream_key]>=4:return 429
            self.counts[category]+=1
            if category!='media':self.counts['ip:'+key]+=1
            if category=='media':self.counts['stream:'+stream_key]+=1
        return 0
    def leave(self,key,category,stream_key=None):
        stream_key=stream_key or key
        with self.lock:
            self.counts[category]-=1
            if not self.counts[category]:del self.counts[category]
            if category!='media':
                self.counts['ip:'+key]-=1
                if not self.counts['ip:'+key]:del self.counts['ip:'+key]
            if category=='media':
                self.counts['stream:'+stream_key]-=1
                if not self.counts['stream:'+stream_key]:del self.counts['stream:'+stream_key]
    def audit_allowed(self,key):
        t=time.monotonic()
        with self.lock:
            last=self.audit_windows.pop(key,None);allowed=last is None or t-last>=60
            self.audit_windows[key]=t if allowed else last
            while len(self.audit_windows)>2048:self.audit_windows.popitem(last=False)
            return allowed
    def reset(self):
        with self.lock:self.buckets.clear();self.audit_windows.clear();self.counts.clear()
admission=Admission()

class RequestProtection:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        state=scope.setdefault('state',{});state.setdefault('request_id',str(uuid.uuid4()))
        ip=client_address(scope);state['client_ip']=ip;path=scope.get('path','');method=scope.get('method','GET')
        chunk_upload=path.startswith('/api/v1/admin/asset-uploads') and method in ('POST','PUT','DELETE')
        category='media' if path.startswith('/api/v1/media/') else 'upload' if (path=='/api/v1/admin/assets' and method=='POST') or chunk_upload else 'request'
        # Stream caps are per authenticated session token, not per campus/NAT IP.
        cookie=dict(scope.get('headers',[])).get(b'cookie',b'')
        token=''
        if category=='media' and cookie and len(cookie)<=4096:
            try:
                parsed=SimpleCookie();parsed.load(cookie.decode('latin1'));token=parsed['hw_session'].value if 'hw_session' in parsed else ''
            except (CookieError,ValueError):pass
        stream_key=hashlib.sha256(token.encode()).hexdigest() if token else ip
        key=ip
        outcome=admission.admit(key,category,stream_key)
        async def rejected(status,code,message):
            await JSONResponse({'code':code,'message':message,'request_id':state['request_id']},status,headers={'Retry-After':'2','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})(scope,receive,send)
        if outcome:return await rejected(outcome,'RATE_LIMITED' if outcome==429 else 'SERVICE_BUSY','请求较多，请稍后重试；已有课程权益不受影响')
        maximum=(8*1024*1024 if method=='PUT' else MAX_JSON_BYTES) if chunk_upload else MAX_UPLOAD_BYTES+1024*1024 if category=='upload' else MAX_JSON_BYTES
        length=dict(scope.get('headers',[])).get(b'content-length')
        try:
            if length is not None:
                try:n=int(length)
                except ValueError:return await rejected(400,'INVALID_LENGTH','请求长度无效')
                if n<0:return await rejected(400,'INVALID_LENGTH','请求长度无效')
                if n>maximum:return await rejected(413,'PAYLOAD_TOO_LARGE','请求内容过大')
            consumed=0;body_complete=False
            deadline=time.monotonic()+(MAX_UPLOAD_BODY_SECONDS if category=='upload' else MAX_BODY_SECONDS)
            async def limited_receive():
                nonlocal consumed,body_complete
                if body_complete:return await receive()
                try:
                    remaining=deadline-time.monotonic()
                    if remaining<=0:raise asyncio.TimeoutError
                    message=await asyncio.wait_for(receive(),remaining)
                except asyncio.TimeoutError:
                    state['request_body_timed_out']=True
                    raise HTTPException(408,{'code':'REQUEST_TIMEOUT','message':'请求传输超时，请重试'}) from None
                if message['type']=='http.request':
                    consumed+=len(message.get('body',b''))
                    body_complete=not message.get('more_body',False)
                    if consumed>maximum:
                        state['payload_too_large']=True
                        raise HTTPException(413,{'code':'PAYLOAD_TOO_LARGE','message':'请求内容过大'})
                return message
            await self.app(scope,limited_receive,send)
        finally:admission.leave(key,category,stream_key)

class BoundedPasswordHasher:
    def __init__(self):
        self._hasher=PasswordHasher(time_cost=3,memory_cost=65536,parallelism=2)
        self._slots=threading.BoundedSemaphore(number('MAX_PASSWORD_JOBS',2))
    @contextmanager
    def slot(self):
        if not self._slots.acquire(False):raise HTTPException(503,{'code':'SERVICE_BUSY','message':'登录验证繁忙，请稍后重试'},headers={'Retry-After':'2'})
        try:yield
        finally:self._slots.release()
    def hash(self,*args,**kwargs):
        with self.slot():return self._hasher.hash(*args,**kwargs)
    def verify(self,*args,**kwargs):
        with self.slot():return self._hasher.verify(*args,**kwargs)
