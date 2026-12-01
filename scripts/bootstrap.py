"""Explicit administrator initialization and optional local demo seed."""
import os,secrets,subprocess,shutil
from pathlib import Path
from sqlalchemy import select
from app.core import SessionLocal,passwords,MEDIA,ENV
from app.models import *
if ENV not in ('local','preview','lan'):raise SystemExit('Demo seed requires local or explicit test preview mode')
username=os.environ.get('HW_ADMIN_USERNAME','').lower()
password=os.environ.get('HW_ADMIN_PASSWORD','')
if not username or not 6<=len(password)<=128:raise SystemExit('Set HW_ADMIN_USERNAME and HW_ADMIN_PASSWORD (6-128 chars); never use fixed defaults')
with SessionLocal.begin() as db:
    u=db.scalar(select(User).where(User.username==username))
    if not u:
        u=User(username=username,public_code='HW'+secrets.token_hex(5).upper(),password_hash=passwords.hash(password));db.add(u);db.flush();db.add(UserRole(user_id=u.id,role='superadmin'))
    elif not db.get(UserRole,(u.id,'superadmin')):raise SystemExit('Refusing to promote existing non-admin account')
print('Administrator initialized (credentials are not logged)')
if os.environ.get('HW_SEED_DEMO')!='1':raise SystemExit(0)
# All demo records are persisted. The sample video is generated locally, not downloaded.
from app.adapters import LocalPrivateVideoProvider
root=Path(__file__).resolve().parents[1]
video=root/'data/demo.mp4'
video.parent.mkdir(parents=True,exist_ok=True)
if not video.exists():
    if not shutil.which('ffmpeg'):raise SystemExit('ffmpeg required for optional demo video')
    r=subprocess.run(['ffmpeg','-y','-f','lavfi','-i','color=c=0x20584A:s=960x540:r=25:d=30','-f','lavfi','-i','sine=frequency=440:duration=30','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(video)],capture_output=True)
    if r.returncode:raise SystemExit('ffmpeg failed to generate demo video')
with SessionLocal.begin() as db:
    if not db.scalar(select(Course).where(Course.code=='PPT-001')):
        with video.open('rb') as f:key,sha,size=LocalPrivateVideoProvider(MEDIA).ingest_asset(f)
        a=VideoAsset(private_object_key=key,sha256=sha,size_bytes=size,mime='video/mp4',uploaded_by=u.id);db.add(a);db.flush()
        for code,title,desc,lessons in [
          ('PPT-001','竞赛 PPT 实战课','把想法讲清楚，把作品呈现好。从叙事逻辑到视觉表达，完成一份能上场的竞赛演示。',['竞赛 PPT 的逻辑设计','从评审标准到故事结构','让一页图表说清楚']),
          ('XC-001','学创杯经营实战课','在模拟经营中理解运营、营销与财务，让每一次经营决策都有依据。',['认识企业经营的全局','经营指标与策略复盘']),
          ('CAREER-001','第一份 Offer 准备课','整理你的经历与成果，构建真实可信的简历表达，准备第一次正式面试。',['从经历中提炼岗位能力','讲清楚你的项目成果'])]:
            c=Course(code=code,title=title,description=desc,status='published');db.add(c);db.flush()
            for idx,title in enumerate(lessons):db.add(Lesson(course_id=c.id,title=title,sort_order=idx+1,asset_id=a.id,duration=30))
        xc=db.scalar(select(Course).where(Course.code=='XC-001'))
        for channel,sku in [('taobao','TB-XC-001'),('douyin','DY-XC-001'),('xiaohongshu','XHS-XC-001')]:
            shop=Shop(channel=channel,external_shop_id='DEMO-'+channel,mode='manual');db.add(shop);db.flush();db.add(Mapping(shop_id=shop.id,external_sku=sku,course_id=xc.id))
print('Optional demo courses and manual SKU mappings saved; no fake purchases or entitlements')
