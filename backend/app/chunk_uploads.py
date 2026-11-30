"""Private, bounded staging for the single-host local video adapter.

No client-supplied filename is used on disk. Database assets remain the authority
for completed uploads; staging is disposable and expires after one hour.
"""
from contextlib import contextmanager
from pathlib import Path
import fcntl
import hashlib
import json
import os
import re
import shutil
import time
import uuid
from fastapi import HTTPException

CHUNK_BYTES=8*1024*1024
MAX_FILE_BYTES=500*1024*1024

def reject(status,code,message):
    raise HTTPException(status,{'code':code,'message':message})

class ChunkUploads:
    def __init__(self,media):
        self.root=Path(media)/'.upload-staging'
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)

    @contextmanager
    def guard(self):
        with (self.root/'.lock').open('a+b') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                reject(503,'UPLOAD_BUSY','其他视频正在保存，请稍后重试')
            try:yield
            finally:fcntl.flock(lock,fcntl.LOCK_UN)

    def directory(self,upload_id):
        if not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',upload_id):
            reject(404,'UPLOAD_NOT_FOUND','上传任务不存在')
        return self.root/upload_id

    def metadata(self,directory,owner):
        try:meta=json.loads((directory/'manifest.json').read_text())
        except FileNotFoundError:reject(404,'UPLOAD_NOT_FOUND','上传任务不存在或已清理')
        if meta['owner']!=owner:reject(404,'UPLOAD_NOT_FOUND','上传任务不存在')
        if meta['expires_at']<=time.time():reject(410,'UPLOAD_EXPIRED','上传任务已过期，请重新选择视频')
        return meta

    def view(self,directory,meta):
        count=(meta['size']+CHUNK_BYTES-1)//CHUNK_BYTES
        return {'id':directory.name,'size':meta['size'],'chunk_size':CHUNK_BYTES,
                'received':[i for i in range(count) if (directory/f'{i}.part').is_file()],
                'digests':{str(i):hashlib.sha256((directory/f'{i}.part').read_bytes()).hexdigest() for i in range(count) if (directory/f'{i}.part').is_file()},
                'expires_at':meta['expires_at']}

    def create(self,owner,size):
        if not isinstance(size,int) or isinstance(size,bool) or not 0<size<=MAX_FILE_BYTES:
            reject(422,'INVALID_UPLOAD_SIZE','视频大小必须在 1 字节至 500 MiB 之间')
        with self.guard():
            active=[]
            for directory in self.root.iterdir():
                if not directory.is_dir():continue
                try:meta=json.loads((directory/'manifest.json').read_text())
                except (FileNotFoundError,ValueError):
                    # An interrupted manifest write must not disable all new uploads.
                    meta={'owner':None,'size':MAX_FILE_BYTES,'expires_at':directory.stat().st_mtime+3600}
                if meta['expires_at']<=time.time():shutil.rmtree(directory)
                else:active.append(meta)
            if len(active)>=8 or sum(x['owner']==owner for x in active)>=2:
                reject(429,'UPLOAD_QUOTA','未完成上传任务较多，请继续或取消已有任务，或等待一小时清理')
            reserved=sum(x['size'] for x in active)
            if reserved+size>2*1024**3 or shutil.disk_usage(self.root).free<reserved+2*size+128*1024**2:
                reject(503,'UPLOAD_STORAGE_FULL','暂存空间不足，请稍后重试或联系管理员')
            directory=self.root/str(uuid.uuid4());directory.mkdir(mode=0o700)
            meta={'owner':owner,'size':size,'expires_at':time.time()+3600}
            try:
                with (directory/'manifest.json').open('x') as f:json.dump(meta,f)
            except Exception:
                shutil.rmtree(directory);raise
            return self.view(directory,meta)

    @contextmanager
    def locked(self,upload_id,owner):
        with self.guard():
            directory=self.directory(upload_id)
            yield directory,self.metadata(directory,owner)

    def status(self,upload_id,owner):
        with self.locked(upload_id,owner) as (directory,meta):return self.view(directory,meta)

    def put(self,upload_id,owner,index,content):
        with self.locked(upload_id,owner) as (directory,meta):
            count=(meta['size']+CHUNK_BYTES-1)//CHUNK_BYTES
            if not 0<=index<count:reject(422,'INVALID_CHUNK','分片编号无效')
            expected=min(CHUNK_BYTES,meta['size']-index*CHUNK_BYTES)
            if len(content)!=expected:reject(422,'INVALID_CHUNK_SIZE','分片大小与声明不符')
            path=directory/f'{index}.part'
            if path.exists():
                if hashlib.sha256(path.read_bytes()).digest()!=hashlib.sha256(content).digest():
                    reject(409,'CHUNK_CONFLICT','同一分片的内容不一致，请重新选择原视频')
            else:
                pending=directory/'pending.part'
                try:
                    with pending.open('wb') as f:f.write(content)
                    os.replace(pending,path)
                finally:pending.unlink(missing_ok=True)
            return {'index':index,'bytes':expected}

    def cancel(self,upload_id,owner):
        with self.locked(upload_id,owner) as (directory,_):shutil.rmtree(directory)

    @contextmanager
    def source(self,directory,meta):
        count=(meta['size']+CHUNK_BYTES-1)//CHUNK_BYTES
        for index in range(count):
            expected=min(CHUNK_BYTES,meta['size']-index*CHUNK_BYTES)
            path=directory/f'{index}.part'
            if not path.is_file() or path.stat().st_size!=expected:
                reject(409,'UPLOAD_INCOMPLETE','视频分片尚未全部上传，请继续上传')
        class Joined:
            def __init__(self):self.index=0;self.file=None
            def read(self,size):
                out=bytearray()
                while len(out)<size and self.index<count:
                    if self.file is None:self.file=(directory/f'{self.index}.part').open('rb')
                    chunk=self.file.read(size-len(out))
                    if chunk:out.extend(chunk)
                    else:self.file.close();self.file=None;self.index+=1
                return bytes(out)
            def close(self):
                if self.file:self.file.close()
        joined=Joined()
        try:yield joined
        finally:joined.close()
