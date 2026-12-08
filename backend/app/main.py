import secrets, hmac, re, time, math, uuid, logging, shutil
from datetime import timedelta
from urllib.parse import urlsplit
from typing import Annotated
from fastapi import FastAPI, Depends, Request, Response, HTTPException, UploadFile, File, Query
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import select, func, or_, update, text
from sqlalchemy.exc import IntegrityError, OperationalError, TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.concurrency import run_in_threadpool
from .protection import RequestProtection,admission
from sqlalchemy.dialects.postgresql import insert
from argon2.exceptions import VerificationError
from .models import *
from .core import *
from .schemas import *
from .adapters import LocalPrivateVideoProvider
from .admin_display import describe_records,code_list_statement
from .content_revision import media_revision
from .chunk_uploads import ChunkUploads,CHUNK_BYTES,MAX_FILE_BYTES
from pydantic import BaseModel,Field
app=FastAPI(title='弘文寰宇 HW Learning',version='0.1.0',docs_url='/api/docs',openapi_url='/api/openapi.json')
P='/api/v1'
Db=Annotated[object,Depends(db_session,scope='function')]
provider=LocalPrivateVideoProvider(MEDIA)
chunk_uploads=ChunkUploads(MEDIA)
DUMMY_PASSWORD_HASH=passwords.hash(secrets.token_urlsafe(32))

def fail(code,message,status=400): raise HTTPException(status,{'code':code,'message':message})
def audit(db,req,action,target='',kind='business',reason='',result='success',actor=None):
    db.add(Audit(actor_id=actor or getattr(req.state,'actor_id',None),action=action,target_type=kind,target_id=str(target),result=result,reason=reason,request_id=req.state.request_id))
def write_denial_audit(request,action,status):
    try:
        with AuditSession() as logdb:
            audit(logdb,request,action,kind='http',reason=str(status),result='denied');logdb.commit()
    except Exception:
        logging.getLogger('hw.security').warning('security_audit_unavailable request_id=%s',request.state.request_id)
async def log_denial(request,action,status):
    key=(getattr(request.state,'client_ip',request.client.host),action,status)
    if admission.audit_allowed(key):await run_in_threadpool(write_denial_audit,request,action,status)

def upload_permission(token):
    if not token or len(token)>256:return (401,'UNAUTHENTICATED','请先登录')
    with SessionLocal() as db:
        s=db.scalar(select(AuthSession).where(AuthSession.token_hash==digest(token),AuthSession.revoked_at.is_(None),AuthSession.expires_at>now()))
        if not s:return (401,'UNAUTHENTICATED','请先登录')
        u=db.get(User,s.user_id)
        if not u or u.status!='active':return (403,'ACCOUNT_DISABLED','账号已停用')
        if not set(roles(db,u)).intersection({'superadmin','asset_manager'}):return (403,'FORBIDDEN','当前角色无上传权限')
    return None

@app.middleware('http')
async def security(request,call_next):
    request.state.request_id=getattr(request.state,'request_id',str(uuid.uuid4()));request.state.actor_id=None
    common={'X-Request-ID':request.state.request_id,'X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin','X-Frame-Options':'DENY','Cache-Control':'no-store'}
    async def deny(status,code,message,action='request.denied'):
        await log_denial(request,action,status)
        return JSONResponse({'code':code,'message':message,'request_id':request.state.request_id},status,headers={**common,**({'Retry-After':'2'} if status==503 else {})})
    if ENV=='lan' and request.url.hostname not in (urlsplit(ORIGIN).hostname,'127.0.0.1','localhost'):
        return await deny(403,'LAN_HOST_REJECTED','请通过当前局域网地址访问','host.denied')
    if request.method not in ('GET','HEAD','OPTIONS'):
        cookie=request.cookies.get('hw_csrf','');header=request.headers.get('x-csrf-token','');origin=request.headers.get('origin')
        if not cookie or len(cookie)>200 or len(header)>200 or not cookie.isascii() or not header.isascii() or not hmac.compare_digest(cookie,header) or not csrf_valid(cookie) or (origin and origin!=ORIGIN):
            return await deny(403,'CSRF_REJECTED','请求校验失败，请刷新后重试','csrf.denied')
    if (request.url.path==P+'/admin/assets' and request.method=='POST') or (request.url.path.startswith(P+'/admin/asset-uploads') and request.method in ('POST','PUT','DELETE')):
        try:rejection=await run_in_threadpool(upload_permission,request.cookies.get('hw_session',''))
        except (OperationalError,PoolTimeoutError):return await deny(503,'SERVICE_BUSY','服务繁忙，请稍后重试')
        if rejection:return await deny(*rejection)
    response=await call_next(request)
    if getattr(request.state,'request_body_timed_out',False):return await deny(408,'REQUEST_TIMEOUT','请求传输超时，请重试')
    if getattr(request.state,'payload_too_large',False):return await deny(413,'PAYLOAD_TOO_LARGE','请求内容过大')
    response.headers.update(common)
    if response.status_code>=400:await log_denial(request,'request.denied',response.status_code)
    return response
@app.exception_handler(StarletteHTTPException)
async def http_error(req,exc):
    detail=exc.detail if isinstance(exc.detail,dict) else {'code':'REQUEST_FAILED','message':str(exc.detail)}
    return JSONResponse({**detail,'request_id':req.state.request_id},exc.status_code,headers=exc.headers)
@app.exception_handler(RequestValidationError)
async def validation_error(req,exc):
    return JSONResponse({'code':'VALIDATION_ERROR','message':'请检查输入字段、格式和长度','request_id':req.state.request_id},422)
@app.exception_handler(IntegrityError)
async def conflict(req,exc): return JSONResponse({'code':'CONFLICT','message':'记录已存在或关联数据不允许此操作','request_id':req.state.request_id},409)

@app.exception_handler(OperationalError)
@app.exception_handler(PoolTimeoutError)
async def temporarily_busy(req,exc):
    return JSONResponse({'code':'SERVICE_BUSY','message':'服务繁忙，请稍后重试；已有课程权益不受影响','request_id':req.state.request_id},503,headers={'Retry-After':'2'})

@app.exception_handler(Exception)
async def internal_error(req,exc):
    return JSONResponse({'code':'INTERNAL_ERROR','message':'服务处理失败，请使用请求编号联系管理员','request_id':req.state.request_id},500)

def get(db,model,id,lock=False):
    q=select(model).where(model.id==id)
    obj=db.scalar(q.with_for_update().execution_options(populate_existing=True) if lock else q)
    if obj is None: fail('NOT_FOUND','记录不存在',404)
    return obj

def rate(db,key,limit=10):
    window=int(time.time())//60; key=digest(key)
    stmt=insert(RateBucket).values(key=key,window=window,count=1).on_conflict_do_update(index_elements=['key'],set_={'window':window,'count':text('CASE WHEN rate_buckets.window = EXCLUDED.window THEN rate_buckets.count + 1 ELSE 1 END')}).returning(RateBucket.count)
    count=db.scalar(stmt); db.commit()
    if count>limit:raise HTTPException(429,{'code':'RATE_LIMITED','message':'操作过于频繁，请稍后重试'},headers={'Retry-After':str(60-int(time.time())%60)})

def auth(req:Request,db:Db):
    token=req.cookies.get('hw_session','')
    s=db.scalar(select(AuthSession).where(AuthSession.token_hash==digest(token),AuthSession.revoked_at.is_(None),AuthSession.expires_at>now()))
    if not s: fail('UNAUTHENTICATED','请先登录',401)
    u=get(db,User,s.user_id)
    if u.status!='active': fail('ACCOUNT_DISABLED','账号已停用',403)
    req.state.actor_id=u.id; req.state.session=s; s.last_seen_at=now()
    return u
U=Annotated[User,Depends(auth)]
def lock_user_session(db,req,u):
    get(db,User,u.id,True)
    db.refresh(req.state.session)
    if u.status!='active': fail('ACCOUNT_DISABLED','账号已停用',403)
    if req.state.session.revoked_at or req.state.session.expires_at<=now(): fail('UNAUTHENTICATED','登录已失效，请重新登录',401)

def roles(db,u): return list(db.scalars(select(UserRole.role).where(UserRole.user_id==u.id)))
def permit(db,u,*allowed):
    r=roles(db,u)
    if 'superadmin' not in r and not set(r).intersection(allowed): fail('FORBIDDEN','当前角色无操作权限',403)
def user_data(db,u): return {'id':u.id,'username':u.username,'public_code':u.public_code,'status':u.status,'roles':roles(db,u)}

def serial(obj):
    banned={'password_hash','password_mode','token_hash','code_hmac','private_object_key'}
    data={c.name:getattr(obj,c.name) for c in obj.__table__.columns if c.name not in banned}
    if isinstance(obj,(RedeemCode,Entitlement,PlaySession)) and obj.status in ('active','unused') and obj.expires_at and obj.expires_at<=now(): data['status']='expired'
    return data
def page(db,model,p=1,q='',field=None):
    stmt=select(model)
    if q and field: stmt=stmt.where(field.ilike('%'+q+'%'))
    total=db.scalar(select(func.count()).select_from(stmt.subquery()))
    return {'items':[serial(x) for x in db.scalars(stmt.order_by(model.created_at.desc()).offset((p-1)*20).limit(20))],'total':total,'page':p,'page_size':20}
@app.get(P+'/health')
def health(db:Db): db.execute(text('select 1')); return {'status':'ok','database':'postgresql','video_provider':'local_private','channels':'manual','cloud':'not_connected','environment':ENV,'test_media_only':True}
@app.get(P+'/auth/csrf')
def csrf(req:Request,response:Response):
    existing=req.cookies.get('hw_csrf','')
    t=existing if csrf_valid(existing) else csrf_token(); response.set_cookie('hw_csrf',t,samesite='strict',secure=ORIGIN.startswith('https://'),path='/'); return {'csrf_token':t}
@app.post(P+'/auth/register',status_code=201)
def register(body:Credentials,req:Request,db:Db):
    rate(db,'register:'+getattr(req.state,'client_ip',req.client.host),10)
    hashed=passwords.hash(body.password)
    for attempt in range(3):
        try:
            with db.begin_nested():
                u=User(username=body.username.lower(),public_code='HW'+secrets.token_hex(10).upper(),password_hash=hashed)
                db.add(u);db.flush()
        except IntegrityError as error:
            constraint=getattr(getattr(error.orig,'diag',None),'constraint_name',None)
            if constraint=='users_public_code_key':continue
            if constraint=='users_username_key':fail('USERNAME_TAKEN','该账号已存在，请使用原账号登录或更换用户名',409)
            raise
        audit(db,req,'auth.register',u.id,actor=u.id)
        return user_data(db,u)
    fail('REGISTRATION_BUSY','暂时无法分配学员编号，请稍后重试',503)
def verify_user_password(u,password):
    try:return passwords.verify(u.password_hash,password)
    except VerificationError:
        if u.password_mode=='legacy_trim' and password!=password.strip():return passwords.verify(u.password_hash,password.strip())
        raise

@app.post(P+'/auth/login')
def login(body:Credentials,req:Request,response:Response,db:Db):
    rate(db,'login-ip:'+getattr(req.state,'client_ip',req.client.host),60)
    rate(db,'login:'+getattr(req.state,'client_ip',req.client.host)+':'+body.username.lower(),8)
    u=db.scalar(select(User).where(User.username==body.username.lower()).with_for_update().execution_options(populate_existing=True))
    try:
        if not u: passwords.verify(DUMMY_PASSWORD_HASH,body.password)
        else: verify_user_password(u,body.password)
    except VerificationError: fail('INVALID_CREDENTIALS','账号或密码不正确',401)
    if not u or u.status!='active': fail('INVALID_CREDENTIALS','账号或密码不正确',401)
    token=secrets.token_urlsafe(32); s=AuthSession(user_id=u.id,token_hash=digest(token),expires_at=now()+timedelta(days=7)); db.add(s)
    response.set_cookie('hw_session',token,httponly=True,samesite='strict',secure=ORIGIN.startswith('https://'),max_age=604800,path='/')
    audit(db,req,'auth.login',u.id,actor=u.id); return user_data(db,u)
@app.get(P+'/auth/me')
def me(u:U,db:Db): return user_data(db,u)
@app.post(P+'/auth/logout')
def logout(req:Request,response:Response,u:U,db:Db):
    lock_user_session(db,req,u)
    req.state.session.revoked_at=now(); db.execute(update(PlaySession).where(PlaySession.auth_session_id==req.state.session.id).values(status='revoked',revoked_at=now())); response.delete_cookie('hw_session',path='/'); audit(db,req,'auth.logout',u.id); return {'ok':True}
@app.get(P+'/auth/sessions')
def sessions(req:Request,u:U,db:Db):
    return [{'id':s.id,'current':s.id==req.state.session.id,'expires_at':s.expires_at,'last_seen_at':s.last_seen_at} for s in db.scalars(select(AuthSession).where(AuthSession.user_id==u.id,AuthSession.revoked_at.is_(None),AuthSession.expires_at>now()))]
@app.post(P+'/auth/sessions/revoke-others')
def revoke_others(req:Request,u:U,db:Db):
    lock_user_session(db,req,u)
    db.execute(update(AuthSession).where(AuthSession.user_id==u.id,AuthSession.id!=req.state.session.id).values(revoked_at=now())); db.execute(update(PlaySession).where(PlaySession.user_id==u.id,PlaySession.auth_session_id!=req.state.session.id).values(status='revoked',revoked_at=now())); audit(db,req,'auth.revoke_others',u.id); return {'ok':True}
@app.post(P+'/auth/password/change')
def change_password(body:PasswordChange,req:Request,response:Response,u:U,db:Db):
    rate(db,'password:'+u.id,5)
    lock_user_session(db,req,u)
    try: verify_user_password(u,body.old_password)
    except VerificationError: fail('INVALID_PASSWORD','当前密码不正确',403)
    u.password_hash=passwords.hash(body.new_password);u.password_mode='exact'
    db.execute(update(AuthSession).where(AuthSession.user_id==u.id).values(revoked_at=now())); db.execute(update(PlaySession).where(PlaySession.user_id==u.id).values(status='revoked',revoked_at=now())); response.delete_cookie('hw_session',path='/'); audit(db,req,'auth.password_changed',u.id); return {'ok':True}

def valid_ent(db,uid,cid):
    return db.scalar(select(Entitlement).join(OrderItem,OrderItem.id==Entitlement.order_item_id).where(Entitlement.user_id==uid,Entitlement.course_id==cid,Entitlement.status=='active',or_(Entitlement.expires_at.is_(None),Entitlement.expires_at>now()),OrderItem.status=='paid_verified').order_by(Entitlement.granted_at.desc()).limit(1))
def lesson_access(db,u,lid):
    l=get(db,Lesson,lid); c=get(db,Course,l.course_id)
    if c.status!='published' or l.status!='active': fail('UNAVAILABLE','课程或课时不可用',403)
    ent=valid_ent(db,u.id,c.id)
    if not ent: fail('NO_ENTITLEMENT','无有效课程权益，请兑换课程或联系运营人员',403)
    a=get(db,VideoAsset,l.asset_id) if l.asset_id else None
    if not a or a.state!='ready': fail('ASSET_UNAVAILABLE','课时视频尚未就绪',409)
    return l,c,ent,a

def course_data(db,c):
    return {**serial(c),'lessons':[{'id':x.id,'title':x.title,'sort_order':x.sort_order,'duration':x.duration,'media_revision':media_revision(x.id,x.asset_id)} for x in db.scalars(select(Lesson).where(Lesson.course_id==c.id,Lesson.status=='active').order_by(Lesson.sort_order))]}
@app.get(P+'/courses')
def courses(db:Db,p:int=Query(1,ge=1,le=10000),q:str=Query('',max_length=160)):
    stmt=select(Course).where(Course.status=='published',Course.title.ilike('%'+q+'%'))
    return {'items':[course_data(db,c) for c in db.scalars(stmt.order_by(Course.created_at).offset((p-1)*12).limit(12))],'total':db.scalar(select(func.count()).select_from(stmt.subquery()))}
@app.get(P+'/courses/{cid}')
def course(cid:str,db:Db):
    c=get(db,Course,cid)
    if c.status!='published': fail('NOT_FOUND','课程不存在',404)
    return course_data(db,c)
@app.get(P+'/me/courses')
def my_courses(u:U,db:Db):
    out=[]
    for c in db.scalars(select(Course).where(Course.status=='published')):
        e=valid_ent(db,u.id,c.id)
        if e:
            data=course_data(db,c); data['entitlement_id']=e.id
            data['progress']=[{'lesson_id':x.lesson_id,'position_seconds':x.position_seconds,'completed':x.completed} for x in db.scalars(select(Progress).join(Lesson,Lesson.id==Progress.lesson_id).where(Progress.user_id==u.id,Lesson.course_id==c.id))]; out.append(data)
    return {'items':out,'total':len(out)}
@app.post(P+'/redeem')
def redeem(body:RedeemIn,req:Request,u:U,db:Db):
    rate(db,'redeem:'+u.id,10)
    lock_user_session(db,req,u)
    code=db.scalar(select(RedeemCode).where(RedeemCode.code_hmac==code_hash(body.code)))
    if not code: fail('INVALID_CODE','兑换码无效',400)
    item=get(db,OrderItem,code.order_item_id,True)
    code=db.scalar(select(RedeemCode).where(RedeemCode.id==code.id).with_for_update().execution_options(populate_existing=True))
    if item.status=='paid_verified' and code.status=='redeemed' and code.redeemed_by==u.id:
        previous=db.scalar(select(Entitlement).where(Entitlement.redeem_code_id==code.id,Entitlement.user_id==u.id,Entitlement.status=='active',or_(Entitlement.expires_at.is_(None),Entitlement.expires_at>now())))
        if previous:fail('ALREADY_REDEEMED_BY_YOU','该兑换码已开通到当前账号，请到我的课程继续学习',409)
    if item.status!='paid_verified' or code.status!='unused' or code.expires_at<=now(): fail('CODE_UNAVAILABLE','兑换码已使用、已作废、过期或订单不可用',409)
    if get(db,Course,code.course_id).status!='published': fail('COURSE_UNAVAILABLE','课程尚未开放',409)
    code.status='redeemed'; code.redeemed_by=u.id; code.redeemed_at=now()
    e=Entitlement(user_id=u.id,course_id=code.course_id,order_item_id=item.id,redeem_code_id=code.id); db.add(e); db.flush(); audit(db,req,'code.redeem',code.id); return {'course_id':e.course_id,'entitlement_id':e.id}
@app.post(P+'/lessons/{lid}/play-sessions')
def play(lid:str,body:PlayIn,req:Request,u:U,db:Db):
    lock_user_session(db,req,u); get(db,Lesson,lid,True); l,c,e,a=lesson_access(db,u,lid)
    old=list(db.scalars(select(PlaySession).where(PlaySession.user_id==u.id,PlaySession.status=='active',PlaySession.expires_at>now())))
    if old and not body.replace_existing: fail('PLAY_CONFLICT','已有播放会话，请确认结束旧会话后继续',409)
    # Lock the entitlement: a refund either precedes this check or revokes the newly committed session.
    db.refresh(e,with_for_update=True)
    if e.status!='active': fail('NO_ENTITLEMENT','课程权益已失效',403)
    for s in old: s.status='revoked'; s.revoked_at=now()
    s=PlaySession(user_id=u.id,auth_session_id=req.state.session.id,entitlement_id=e.id,lesson_id=l.id,token_hash=digest(secrets.token_urlsafe(32)),expires_at=now()+timedelta(seconds=120)); db.add(s); db.flush(); audit(db,req,'play.create',s.id)
    return {'session_id':s.id,'media_url':provider.create_playback_grant(s.id),'expires_at':s.expires_at,'watermark':u.public_code+' · '+s.id[:8],'media_revision':media_revision(l.id,l.asset_id)}
def check_play(db,u,auth_id,sid):
    s=get(db,PlaySession,sid)
    if s.user_id!=u.id or s.auth_session_id!=auth_id: fail('FORBIDDEN','播放会话不属于当前登录账号',403)
    if s.status!='active' or s.expires_at<=now(): fail('PLAY_EXPIRED','播放会话已失效，请重新进入课程',403)
    l,c,_,a=lesson_access(db,u,s.lesson_id)
    e=get(db,Entitlement,s.entitlement_id)
    if e.status!='active' or (e.expires_at and e.expires_at<=now()): fail('NO_ENTITLEMENT','本次播放关联权益已撤销，请重新申请有效权益',403)
    return s,a
@app.post(P+'/play-sessions/{sid}/heartbeat')
def heartbeat(sid:str,req:Request,u:U,db:Db):
    s,a=check_play(db,u,req.state.session.id,sid)
    # Lock entitlement before session, matching refund lock order.
    db.refresh(get(db,Entitlement,s.entitlement_id),with_for_update=True)
    db.refresh(s,with_for_update=True)
    check_play(db,u,req.state.session.id,sid); s.expires_at=now()+timedelta(seconds=120); s.last_heartbeat_at=now(); return {'expires_at':s.expires_at}
@app.post(P+'/play-sessions/{sid}/end')
def end(sid:str,req:Request,u:U,db:Db):
    s=get(db,PlaySession,sid)
    if s.user_id!=u.id or s.auth_session_id!=req.state.session.id: fail('FORBIDDEN','无权结束此会话',403)
    s.status='revoked'; s.revoked_at=now(); return {'ok':True}
@app.get(P+'/media/{sid}')
def media(sid:str,req:Request,u:U,db:Db):
    s,a=check_play(db,u,req.state.session.id,sid); path=MEDIA/a.private_object_key
    if not path.is_file(): fail('MEDIA_UNAVAILABLE','视频文件暂不可用',404)
    size=path.stat().st_size; start=0; finish=size-1; ranged=req.headers.get('range')
    if ranged:
        if len(ranged)>256: raise HTTPException(416,{'code':'INVALID_RANGE','message':'无效 Range'},headers={'Content-Range':f'bytes */{size}'})
        m=re.fullmatch(r'bytes=(\d*)-(\d*)',ranged)
        if not m or not any(m.groups()): raise HTTPException(416,{'code':'INVALID_RANGE','message':'无效 Range'},headers={'Content-Range':f'bytes */{size}'})
        if m[1]: start=int(m[1]); finish=min(int(m[2]),size-1) if m[2] else size-1
        else: start=max(0,size-int(m[2]))
        if start>finish or start>=size: raise HTTPException(416,{'code':'INVALID_RANGE','message':'范围超出文件'},headers={'Content-Range':f'bytes */{size}'})
    user_id=u.id; auth_id=req.state.session.id
    db.commit()
    def chunks():
        remaining=finish-start+1
        with path.open('rb') as f:
            f.seek(start)
            while remaining>0:
                with SessionLocal() as check:
                    current=get(check,User,user_id); login=get(check,AuthSession,auth_id)
                    if current.status!='active' or login.revoked_at or login.expires_at<=now(): return
                    try: check_play(check,current,auth_id,sid)
                    except HTTPException: return
                chunk=f.read(min(65536,remaining))
                if not chunk: return
                remaining-=len(chunk); yield chunk
    headers={'Accept-Ranges':'bytes','Content-Length':str(finish-start+1),'Content-Disposition':'inline'}
    if ranged: headers['Content-Range']=f'bytes {start}-{finish}/{size}'
    return StreamingResponse(chunks(),status_code=206 if ranged else 200,media_type=a.mime,headers=headers)
@app.get(P+'/lessons/{lid}/progress')
def read_progress(lid:str,u:U,db:Db):
    lesson_access(db,u,lid); p=db.get(Progress,(u.id,lid)); return {'position_seconds':p.position_seconds if p else 0,'completed':p.completed if p else False}
@app.put(P+'/lessons/{lid}/progress')
def save_progress(lid:str,body:ProgressIn,u:U,db:Db):
    l,c,e,a=lesson_access(db,u,lid); db.refresh(e,with_for_update=True)
    if e.status!='active': fail('NO_ENTITLEMENT','权益已失效',403)
    position=min(body.position_seconds,l.duration) if l.duration else body.position_seconds
    values={'user_id':u.id,'lesson_id':lid,'position_seconds':position,'completed':bool(l.duration and position>=l.duration*.95),'updated_at':now()}
    db.execute(insert(Progress).values(**values).on_conflict_do_update(index_elements=['user_id','lesson_id'],set_={k:v for k,v in values.items() if k not in ('user_id','lesson_id')})); return {'ok':True,**values}
@app.get(P+'/admin/dashboard')
def dashboard(u:U,db:Db):
    permit(db,u,'operator','asset_manager','auditor')
    def count(model,*conditions): return db.scalar(select(func.count()).select_from(model).where(*conditions))
    return {'courses':count(Course),'active_entitlements':count(Entitlement,Entitlement.status=='active',or_(Entitlement.expires_at.is_(None),Entitlement.expires_at>now())),'unused_codes':count(RedeemCode,RedeemCode.status=='unused',RedeemCode.expires_at>now()),'revoked_entitlements':count(Entitlement,Entitlement.status=='revoked'),'orders':count(Order),'channel_orders':[{'channel':channel,'count':n} for channel,n in db.execute(select(Shop.channel,func.count(Order.id)).join(Order,Order.shop_id==Shop.id).group_by(Shop.channel))],'integrations':{'taobao':'manual','douyin':'manual','xiaohongshu':'manual','tencent_vod':'not_connected'}}
@app.get(P+'/admin/courses')
def admin_courses(u:U,db:Db,p:int=Query(1,ge=1,le=10000),q:str=Query('',max_length=160)):
    permit(db,u,'operator','asset_manager','auditor'); return page(db,Course,p,q,Course.title)
@app.post(P+'/admin/courses',status_code=201)
def create_course(body:CourseIn,req:Request,u:U,db:Db):
    permit(db,u,'asset_manager'); c=Course(**body.model_dump()); db.add(c); db.flush(); audit(db,req,'course.create',c.id); return serial(c)
@app.patch(P+'/admin/courses/{cid}')
def patch_course(cid:str,body:CoursePatch,req:Request,u:U,db:Db):
    permit(db,u,'asset_manager'); c=get(db,Course,cid,True); data=body.model_dump(exclude_unset=True,exclude_none=True)
    if 'status' in data and data['status']!=c.status:
        allowed={'draft':{'published'},'published':{'archived'},'archived':{'published'}}
        if data['status'] not in allowed[c.status]: fail('INVALID_STATE','不允许此课程状态变更',409)
        if data['status']=='published':
            ls=list(db.scalars(select(Lesson).where(Lesson.course_id==c.id,Lesson.status=='active')))
            if not ls or any(not x.asset_id or get(db,VideoAsset,x.asset_id).state!='ready' for x in ls): fail('INCOMPLETE_COURSE','请先关联至少一个就绪视频课时',409)
    for k,v in data.items(): setattr(c,k,v)
    audit(db,req,'course.update',c.id); return serial(c)
@app.get(P+'/admin/courses/{cid}/lessons')
def admin_lessons(cid:str,u:U,db:Db):
    permit(db,u,'asset_manager','operator','auditor'); return {'items':[serial(x) for x in db.scalars(select(Lesson).where(Lesson.course_id==cid).order_by(Lesson.sort_order))]}
@app.post(P+'/admin/courses/{cid}/lessons',status_code=201)
def create_lesson(cid:str,body:LessonIn,req:Request,u:U,db:Db):
    permit(db,u,'asset_manager'); get(db,Course,cid,True)
    if body.asset_id: get(db,VideoAsset,body.asset_id)
    l=Lesson(course_id=cid,**body.model_dump()); db.add(l); db.flush(); audit(db,req,'lesson.create',l.id); return serial(l)
@app.patch(P+'/admin/lessons/{lid}')
def patch_lesson(lid:str,body:LessonPatch,req:Request,u:U,db:Db):
    permit(db,u,'asset_manager'); l=get(db,Lesson,lid,True); data=body.model_dump(exclude_unset=True,exclude_none=True)
    if data.get('asset_id'): get(db,VideoAsset,data['asset_id'])
    if ('asset_id' in data and data['asset_id']!=l.asset_id) or data.get('status')=='archived':
        db.execute(update(PlaySession).where(PlaySession.lesson_id==lid,PlaySession.status=='active').values(status='revoked',revoked_at=now()))
    for k,v in data.items(): setattr(l,k,v)
    audit(db,req,'lesson.update',l.id); return serial(l)
@app.get(P+'/admin/assets')
def assets(u:U,db:Db,p:int=Query(1,ge=1,le=10000)):
    permit(db,u,'asset_manager'); result=page(db,VideoAsset,p)
    for x in result['items']: x['lesson_count']=db.scalar(select(func.count()).select_from(Lesson).where(Lesson.asset_id==x['id']))
    return result
@app.post(P+'/admin/assets',status_code=201)
def upload(req:Request,u:U,db:Db,file:UploadFile=File(...)):
    permit(db,u,'asset_manager')
    try: key,sha,size=provider.ingest_asset(file.file)
    except ValueError as e: fail('INVALID_ASSET',str(e),422)
    a=VideoAsset(private_object_key=key,sha256=sha,size_bytes=size,mime='video/mp4',uploaded_by=u.id); db.add(a)
    try: db.flush(); audit(db,req,'asset.upload',a.id); db.commit()
    except Exception: provider.delete_asset(key); raise
    return serial(a)
class UploadStart(BaseModel):
    size:int=Field(gt=0,le=MAX_FILE_BYTES,strict=True)

def completed_upload(db,upload_id,owner):
    chunk_uploads.directory(upload_id)
    asset=db.get(VideoAsset,upload_id)
    if asset and asset.uploaded_by!=owner:fail('UPLOAD_NOT_FOUND','上传任务不存在',404)
    return asset

@app.post(P+'/admin/asset-uploads',status_code=201)
def start_asset_upload(body:UploadStart,req:Request,u:U,db:Db):
    permit(db,u,'asset_manager')
    result=chunk_uploads.create(u.id,body.size)
    audit(db,req,'asset.upload.start',result['id'])
    return result

@app.get(P+'/admin/asset-uploads/{upload_id}')
def asset_upload_status(upload_id:str,u:U,db:Db):
    permit(db,u,'asset_manager')
    asset=completed_upload(db,upload_id,u.id)
    if asset:return {'id':upload_id,'completed':True,'asset':serial(asset)}
    return chunk_uploads.status(upload_id,u.id)

@app.put(P+'/admin/asset-uploads/{upload_id}/chunks/{index}')
async def put_asset_chunk(upload_id:str,index:int,req:Request,u:U,db:Db):
    await run_in_threadpool(permit,db,u,'asset_manager')
    content=await req.body()
    return await run_in_threadpool(chunk_uploads.put,upload_id,u.id,index,content)

@app.post(P+'/admin/asset-uploads/{upload_id}/complete')
def complete_asset_upload(upload_id:str,req:Request,u:U,db:Db):
    permit(db,u,'asset_manager')
    with chunk_uploads.guard():
        asset=completed_upload(db,upload_id,u.id)
        if asset:return serial(asset)
        directory=chunk_uploads.directory(upload_id)
        meta=chunk_uploads.metadata(directory,u.id)
        with chunk_uploads.source(directory,meta) as source:
            try:key,sha,size=provider.ingest_asset(source)
            except ValueError as error:fail('INVALID_ASSET',str(error),422)
        asset=VideoAsset(id=upload_id,private_object_key=key,sha256=sha,size_bytes=size,mime='video/mp4',uploaded_by=u.id)
        db.add(asset)
        try:db.flush();audit(db,req,'asset.upload',asset.id);db.commit()
        except Exception:provider.delete_asset(key);raise
        try:shutil.rmtree(directory)
        except OSError:logging.getLogger('hw.upload').warning('staging_cleanup_pending upload=%s',upload_id)
        return serial(asset)

@app.delete(P+'/admin/asset-uploads/{upload_id}')
def cancel_asset_upload(upload_id:str,req:Request,u:U,db:Db):
    permit(db,u,'asset_manager')
    if completed_upload(db,upload_id,u.id):fail('UPLOAD_COMPLETED','视频已入库，请在资产库管理',409)
    chunk_uploads.cancel(upload_id,u.id);audit(db,req,'asset.upload.cancel',upload_id)
    return {'ok':True}

@app.get(P+'/admin/assets/{aid}/source')
def export_asset(aid:str,req:Request,u:U,db:Db):
    permit(db,u,'asset_manager'); a=get(db,VideoAsset,aid)
    if a.state!='ready' or not (MEDIA/a.private_object_key).is_file(): fail('ASSET_UNAVAILABLE','视频资产不可用',404)
    audit(db,req,'asset.export',aid); db.commit()
    from fastapi.responses import FileResponse
    return FileResponse(MEDIA/a.private_object_key,media_type=a.mime,filename='asset-'+a.id+'.mp4')
@app.delete(P+'/admin/assets/{aid}')
def delete_asset(aid:str,body:Reason,req:Request,u:U,db:Db):
    permit(db,u,'asset_manager'); a=get(db,VideoAsset,aid,True)
    if db.scalar(select(Lesson.id).where(Lesson.asset_id==aid).limit(1)): fail('ASSET_REFERENCED','视频已关联课时，无法删除',409)
    a.state='failed'; audit(db,req,'asset.delete',aid,reason=body.reason); db.commit(); provider.delete_asset(a.private_object_key); return {'ok':True}
@app.get(P+'/admin/users')
def users(u:U,db:Db,p:int=Query(1,ge=1,le=10000),q:str=Query('',max_length=160)):
    permit(db,u,'operator','auditor'); result=page(db,User,p,q,User.username)
    for row in result['items']: row['roles']=roles(db,get(db,User,row['id']))
    return result
@app.get(P+'/admin/users/{uid}/entitlements')
def user_entitlements(uid:str,u:U,db:Db):
    permit(db,u,'operator','auditor'); return {'items':describe_records(db,[serial(e) for e in db.scalars(select(Entitlement).where(Entitlement.user_id==uid))])}
@app.patch(P+'/admin/users/{uid}/status')
def user_status(uid:str,body:StatusIn,req:Request,u:U,db:Db):
    permit(db,u,'operator')
    if uid==u.id: fail('SELF_DISABLE','不能停用自己',409)
    target=get(db,User,uid,True)
    if roles(db,target) and 'superadmin' not in roles(db,u): fail('FORBIDDEN','运营员不能修改管理员账号',403)
    target.status=body.status
    if body.status=='disabled':
        db.execute(update(AuthSession).where(AuthSession.user_id==uid).values(revoked_at=now())); db.execute(update(PlaySession).where(PlaySession.user_id==uid).values(status='revoked',revoked_at=now()))
    audit(db,req,'user.status',uid,reason=body.reason); return user_data(db,target)
@app.patch(P+'/admin/users/{uid}/roles')
def assign_roles(uid:str,body:RolesIn,req:Request,u:U,db:Db):
    permit(db,u)
    if uid==u.id: fail('SELF_ROLE','不能修改自己的角色',409)
    get(db,User,uid,True)
    from sqlalchemy import delete
    db.execute(delete(UserRole).where(UserRole.user_id==uid))
    for role in set(body.roles): db.add(UserRole(user_id=uid,role=role))
    audit(db,req,'user.roles',uid,reason=body.reason); return {'ok':True}
@app.get(P+'/admin/shops')
def shops(u:U,db:Db,p:int=Query(1,ge=1,le=10000)):
    permit(db,u,'operator','auditor'); return page(db,Shop,p)
@app.post(P+'/admin/shops',status_code=201)
def create_shop(body:ShopIn,req:Request,u:U,db:Db):
    permit(db,u,'operator'); shop=Shop(**body.model_dump(),mode='manual'); db.add(shop); db.flush(); audit(db,req,'shop.create',shop.id); return serial(shop)
@app.get(P+'/admin/product-mappings')
def mappings(u:U,db:Db,p:int=Query(1,ge=1,le=10000)):
    permit(db,u,'operator','auditor'); result=page(db,Mapping,p); describe_records(db,result['items']); return result
@app.post(P+'/admin/product-mappings',status_code=201)
def create_mapping(body:MappingIn,req:Request,u:U,db:Db):
    permit(db,u,'operator'); get(db,Course,body.course_id); shop=get(db,Shop,body.shop_id)
    if shop.status!='active': fail('SHOP_DISABLED','店铺不可用',409)
    m=Mapping(**body.model_dump()); db.add(m); db.flush(); audit(db,req,'mapping.create',m.id); return serial(m)
@app.patch(P+'/admin/product-mappings/{mid}')
def patch_mapping(mid:str,body:MappingPatch,req:Request,u:U,db:Db):
    permit(db,u,'operator'); m=get(db,Mapping,mid,True)
    if body.course_id: get(db,Course,body.course_id)
    for k,v in body.model_dump(exclude_none=True,exclude_unset=True).items(): setattr(m,k,v)
    audit(db,req,'mapping.update',m.id); return serial(m)
@app.get(P+'/admin/orders')
def orders(u:U,db:Db,p:int=Query(1,ge=1,le=10000),q:str=Query('',max_length=160)):
    permit(db,u,'operator','auditor'); result=page(db,Order,p,q,Order.external_order_id)
    order_ids=[x['id'] for x in result['items']]
    items=describe_records(db,[serial(y) for y in db.scalars(select(OrderItem).where(OrderItem.order_id.in_(order_ids)))]) if order_ids else []
    grouped={}
    for item in items: grouped.setdefault(item['order_id'],[]).append(item)
    describe_records(db,result['items'])
    for row in result['items']: row['items']=grouped.get(row['id'],[])
    return result
@app.post(P+'/admin/orders',status_code=201)
def create_order(body:OrderIn,req:Request,u:U,db:Db):
    permit(db,u,'operator')
    if ENV in ('preview','lan') and body.source!='demo':fail('PREVIEW_ONLY','订单来源与当前服务配置不一致，请刷新页面后重试',422)
    shop=get(db,Shop,body.shop_id)
    if shop.status!='active': fail('SHOP_DISABLED','店铺不可用',409)
    o=Order(shop_id=shop.id,external_order_id=body.external_order_id,source=body.source,amount=sum(i.amount for i in body.items)); db.add(o); db.flush()
    for item in body.items:
        m=db.scalar(select(Mapping).where(Mapping.shop_id==shop.id,Mapping.external_sku==item.sku,Mapping.status=='active'))
        if not m: fail('SKU_UNMAPPED','商品尚未映射有效课程',409)
        db.add(OrderItem(order_id=o.id,course_id=m.course_id,**item.model_dump()))
    db.flush(); audit(db,req,'order.create',o.id,reason=body.source); return {**serial(o),'items':[serial(x) for x in db.scalars(select(OrderItem).where(OrderItem.order_id==o.id))]}
def refresh_order_status(db,o):
    states=list(db.scalars(select(OrderItem.status).where(OrderItem.order_id==o.id)))
    if states and all(x=='refunded' for x in states): o.status='refunded'
    elif 'refunded' in states: o.status='partially_refunded'
    elif states and all(x=='paid_verified' for x in states): o.status='paid_verified'
    elif states and all(x=='cancelled' for x in states): o.status='cancelled'
    else: o.status='pending'

@app.post(P+'/admin/order-items/{iid}/verify-payment')
def verify(iid:str,body:Reason,req:Request,u:U,db:Db):
    permit(db,u,'operator'); i=get(db,OrderItem,iid,True)
    if i.status not in ('pending','paid_verified'): fail('INVALID_STATE','订单行已退款或取消',409)
    i.status='paid_verified'; db.flush(); o=get(db,Order,i.order_id,True)
    refresh_order_status(db,o)
    o.verified_by=u.id; o.paid_at=now(); audit(db,req,'order.verify',i.id,reason=body.reason); return serial(i)
@app.post(P+'/admin/order-items/{iid}/redeem-codes',status_code=201)
def issue(iid:str,body:CodeIn,req:Request,u:U,db:Db):
    permit(db,u,'operator'); i=get(db,OrderItem,iid,True)
    if i.status!='paid_verified': fail('UNPAID_ORDER','仅已核验付款订单行可以发码',409)
    codes=list(db.scalars(select(RedeemCode).where(RedeemCode.order_item_id==iid).with_for_update()))
    for c in codes:
        if c.status=='unused' and c.expires_at<=now(): c.status='expired'
        elif c.status in ('unused','redeemed'): fail('CODE_ALREADY_ISSUED','该订单行已有可用或已使用兑换码',409)
    db.flush(); raw=secrets.token_hex(20).upper(); code='HW-'+'-'.join(raw[i:i+5] for i in range(0,len(raw),5))
    c=RedeemCode(order_item_id=i.id,course_id=i.course_id,code_hmac=code_hash(code),expires_at=now()+timedelta(days=body.days)); db.add(c); db.flush(); audit(db,req,'code.issue',c.id); return {**serial(c),'plaintext':code,'notice':'仅本次展示，请安全交付；人工模式不会自动发送'}
@app.get(P+'/admin/redeem-codes')
def codes(u:U,db:Db,p:int=Query(1,ge=1,le=10000),q:str=Query('',max_length=160)):
    permit(db,u,'operator','auditor'); stmt=code_list_statement(q,now())
    total=db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows=db.scalars(stmt.order_by(RedeemCode.created_at.desc()).offset((p-1)*20).limit(20))
    return {'items':describe_records(db,[serial(x) for x in rows]),'total':total,'page':p,'page_size':20}
@app.post(P+'/admin/redeem-codes/{cid}/void')
def void(cid:str,body:Reason,req:Request,u:U,db:Db):
    permit(db,u,'operator'); c=get(db,RedeemCode,cid); get(db,OrderItem,c.order_item_id,True); c=db.scalar(select(RedeemCode).where(RedeemCode.id==cid).with_for_update().execution_options(populate_existing=True))
    if c.status!='unused': fail('INVALID_STATE','只能作废尚未使用的兑换码',409)
    c.status='void'; audit(db,req,'code.void',cid,reason=body.reason); return {'ok':True}
@app.get(P+'/admin/entitlements')
def entitlements(u:U,db:Db,p:int=Query(1,ge=1,le=10000),q:str=Query('',max_length=160)):
    permit(db,u,'operator','auditor')
    stmt=select(Entitlement).join(User,User.id==Entitlement.user_id).join(Course,Course.id==Entitlement.course_id).join(OrderItem,OrderItem.id==Entitlement.order_item_id).join(Order,Order.id==OrderItem.order_id)
    if q: stmt=stmt.where(or_(User.username.ilike('%'+q+'%'),User.public_code.ilike('%'+q+'%'),Course.title.ilike('%'+q+'%'),Order.external_order_id.ilike('%'+q+'%')))
    total=db.scalar(select(func.count()).select_from(stmt.subquery())); rows=list(db.scalars(stmt.order_by(Entitlement.created_at.desc()).offset((p-1)*20).limit(20)))
    return {'items':describe_records(db,[{**serial(e),'public_code':get(db,User,e.user_id).public_code} for e in rows]),'total':total,'page':p,'page_size':20}
def revoke_ent(db,e,reason):
    e.status='revoked'; e.revoked_at=now(); e.reason=reason; db.execute(update(PlaySession).where(PlaySession.entitlement_id==e.id,PlaySession.status=='active').values(status='revoked',revoked_at=now()))
@app.post(P+'/admin/entitlements/{eid}/revoke')
def revoke(eid:str,body:Reason,req:Request,u:U,db:Db):
    permit(db,u,'operator'); e=get(db,Entitlement,eid); get(db,OrderItem,e.order_item_id,True); e=get(db,Entitlement,eid,True); revoke_ent(db,e,body.reason); audit(db,req,'entitlement.revoke',eid,reason=body.reason); return {'ok':True}
@app.post(P+'/admin/order-items/{iid}/refunds')
def refund(iid:str,body:RefundIn,req:Request,u:U,db:Db):
    permit(db,u,'operator'); i=get(db,OrderItem,iid,True)
    prior=db.scalar(select(Refund).where(Refund.external_refund_id==body.external_refund_id))
    if prior:
        if prior.order_item_id!=iid: fail('IDEMPOTENCY_CONFLICT','退款编号已用于其他订单行',409)
        return serial(prior)
    if i.status!='paid_verified': fail('INVALID_STATE','只支持已付款订单行整行退款',409)
    codes=list(db.scalars(select(RedeemCode).where(RedeemCode.order_item_id==iid).order_by(RedeemCode.id).with_for_update()))
    for c in codes:
        if c.status=='unused': c.status='void'
    for e in db.scalars(select(Entitlement).where(Entitlement.order_item_id==iid).order_by(Entitlement.id).with_for_update()): revoke_ent(db,e,body.reason)
    i.status='refunded'; db.flush(); o=get(db,Order,i.order_id,True)
    refresh_order_status(db,o)
    r=Refund(order_item_id=iid,external_refund_id=body.external_refund_id,amount=i.amount,operator_id=u.id); db.add(r); db.flush(); audit(db,req,'order.refund',iid,reason=body.reason); return serial(r)
@app.get(P+'/admin/audit-logs')
def logs(u:U,db:Db,p:int=Query(1,ge=1,le=10000),q:str=Query('',max_length=160)):
    permit(db,u,'auditor'); return page(db,Audit,p,q,Audit.action)

# Outer ASGI guard rejects excess requests and oversized bodies before route parsing.
app.add_middleware(RequestProtection)
