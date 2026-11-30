import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import select,func
from app.chunk_uploads import ChunkUploads,CHUNK_BYTES,MAX_FILE_BYTES
from app.main import chunk_uploads
from app.core import MEDIA,SessionLocal
from app.models import VideoAsset
from tests.test_workflow import account,ok

def test_staging_quota_owner_and_path_boundaries(tmp_path):
    store=ChunkUploads(tmp_path)
    first=store.create('owner',10)
    with pytest.raises(HTTPException) as error:store.status(first['id'],'other')
    assert error.value.status_code==404
    with pytest.raises(HTTPException):store.status('../outside','owner')
    store.create('owner',10)
    with pytest.raises(HTTPException) as error:store.create('owner',10)
    assert error.value.status_code==429
    store.cancel(first['id'],'owner')
    assert store.create('owner',10)['size']==10
    for size in (0,-1,MAX_FILE_BYTES+1,True):
        with pytest.raises(HTTPException):store.create('another',size)

def test_ordered_join_resumes_identical_chunks_and_rejects_conflicts(tmp_path,monkeypatch):
    monkeypatch.setattr('app.chunk_uploads.CHUNK_BYTES',8)
    store=ChunkUploads(tmp_path);task=store.create('owner',19);ident=task['id']
    store.put(ident,'owner',2,b'xyz');store.put(ident,'owner',0,b'12345678')
    assert store.status(ident,'owner')['received']==[0,2]
    assert store.status(ident,'owner')['digests']['0']==hashlib.sha256(b'12345678').hexdigest()
    store.put(ident,'owner',0,b'12345678')
    with pytest.raises(HTTPException) as error:store.put(ident,'owner',0,b'87654321')
    assert error.value.status_code==409
    with store.locked(ident,'owner') as (directory,meta):
        with pytest.raises(HTTPException):
            with store.source(directory,meta):pass
    store.put(ident,'owner',1,b'abcdefgh')
    with store.locked(ident,'owner') as (directory,meta):
        with store.source(directory,meta) as stream:
            assert stream.read(3)+stream.read(12)+stream.read(99)==b'12345678abcdefghxyz'
            assert stream.read(1)==b''

def test_expired_staging_is_rejected_and_reclaimed(tmp_path):
    store=ChunkUploads(tmp_path);task=store.create('owner',10)
    path=store.directory(task['id'])/'manifest.json';meta=json.loads(path.read_text());meta['expires_at']=time.time()-1;path.write_text(json.dumps(meta))
    with pytest.raises(HTTPException) as error:store.status(task['id'],'owner')
    assert error.value.status_code==410
    store.create('owner',10);assert not path.parent.exists()

def test_staging_lock_does_not_wait_unboundedly(tmp_path):
    store=ChunkUploads(tmp_path)
    with store.guard():
        with ThreadPoolExecutor(1) as pool:
            future=pool.submit(store.create,'owner',10)
            with pytest.raises(HTTPException) as error:future.result(timeout=2)
    assert error.value.status_code==503
    assert store.create('owner',10)['size']==10

@pytest.mark.asyncio
async def test_chunk_upload_real_asset_idempotency_owner_and_integrity():
    admin,user,*_=await account('superadmin');other,*_=await account('superadmin')
    raw=(Path(__file__).resolve().parents[2]/'data/demo.mp4').read_bytes()
    task=await ok(admin,'POST','/admin/asset-uploads',{'size':len(raw)},201);ident=task['id']
    assert task['chunk_size']==CHUNK_BYTES
    assert (await other.call('GET','/admin/asset-uploads/'+ident)).status_code==404
    assert (await admin.call('POST','/admin/asset-uploads/'+ident+'/complete')).status_code==409
    response=await admin.call('PUT','/admin/asset-uploads/'+ident+'/chunks/0',content=raw)
    assert response.status_code==200,response.text
    assert (await admin.call('PUT','/admin/asset-uploads/'+ident+'/chunks/0',content=raw)).status_code==200
    conflict=bytes([raw[0]^1])+raw[1:]
    assert (await admin.call('PUT','/admin/asset-uploads/'+ident+'/chunks/0',content=conflict)).status_code==409
    asset=await ok(admin,'POST','/admin/asset-uploads/'+ident+'/complete')
    assert asset['id']==ident and asset['sha256']==hashlib.sha256(raw).hexdigest()
    assert (await ok(admin,'POST','/admin/asset-uploads/'+ident+'/complete'))['id']==ident
    assert (await ok(admin,'GET','/admin/asset-uploads/'+ident))['completed'] is True
    assert (await other.call('POST','/admin/asset-uploads/'+ident+'/complete')).status_code==404
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(VideoAsset).where(VideoAsset.id==ident))==1
        stored=db.get(VideoAsset,ident)
        assert (MEDIA/stored.private_object_key).read_bytes()==raw
    assert not chunk_uploads.directory(ident).exists()

@pytest.mark.asyncio
async def test_chunk_permissions_csrf_body_limits_and_cancel():
    admin,*_=await account('superadmin');student,*_=await account();operator,*_=await account('operator')
    for client in (student,operator):
        assert (await client.call('POST','/admin/asset-uploads',{'size':10})).status_code==403
    task=await ok(admin,'POST','/admin/asset-uploads',{'size':10},201);ident=task['id']
    url='/admin/asset-uploads/'+ident+'/chunks/0'
    assert (await student.call('PUT',url,content=b'1234567890')).status_code==403
    assert (await admin.http.put('/api/v1'+url,content=b'1234567890')).status_code==403
    assert (await admin.call('PUT',url,content=b'123')).status_code==422
    assert (await admin.call('PUT',url,content=b'x'*(CHUNK_BYTES+1))).status_code==413
    await ok(admin,'DELETE','/admin/asset-uploads/'+ident)
    assert (await admin.call('GET','/admin/asset-uploads/'+ident)).status_code==404
    assert (await admin.call('POST','/admin/asset-uploads',{'size':MAX_FILE_BYTES+1})).status_code==422

@pytest.mark.asyncio
async def test_invalid_chunked_video_never_becomes_a_ready_asset():
    admin,*_=await account('superadmin');raw=b'not a video'
    task=await ok(admin,'POST','/admin/asset-uploads',{'size':len(raw)},201);ident=task['id']
    assert (await admin.call('PUT','/admin/asset-uploads/'+ident+'/chunks/0',content=raw)).status_code==200
    assert (await admin.call('POST','/admin/asset-uploads/'+ident+'/complete')).status_code==422
    with SessionLocal() as db:assert db.get(VideoAsset,ident) is None
    await ok(admin,'DELETE','/admin/asset-uploads/'+ident)

@pytest.mark.asyncio
async def test_actual_500_mib_video_is_received_in_bounded_requests_and_hashed():
    admin,*_=await account('superadmin')
    sample=(Path(__file__).resolve().parents[2]/'data/demo.mp4').read_bytes()
    # Preserve the real fast-start H.264 MP4; add an ISO-BMFF free-space box.
    import struct
    padding_size=MAX_FILE_BYTES-len(sample)
    prefix=sample+struct.pack('>I4s',padding_size,b'free')
    task=await ok(admin,'POST','/admin/asset-uploads',{'size':MAX_FILE_BYTES},201);ident=task['id']
    digest=hashlib.sha256()
    for index,start in enumerate(range(0,MAX_FILE_BYTES,CHUNK_BYTES)):
        length=min(CHUNK_BYTES,MAX_FILE_BYTES-start)
        content=(prefix+b'\0'*(length-len(prefix))) if index==0 else b'\0'*length
        digest.update(content)
        response=await admin.call('PUT','/admin/asset-uploads/'+ident+'/chunks/'+str(index),content=content)
        assert response.status_code==200,response.text
    asset=await ok(admin,'POST','/admin/asset-uploads/'+ident+'/complete')
    assert asset['size_bytes']==MAX_FILE_BYTES and asset['sha256']==digest.hexdigest()
    with SessionLocal() as db:
        stored=db.get(VideoAsset,ident)
        assert (MEDIA/stored.private_object_key).stat().st_size==MAX_FILE_BYTES
    await ok(admin,'DELETE','/admin/assets/'+ident,{'reason':'清理本轮生成的500MiB测试视频'})
