from typing import Protocol
from pathlib import Path
import hashlib, uuid, subprocess, json
class NotConfigured(Exception): pass
class VideoProvider(Protocol):
    supports_revocation: bool
    def ingest_asset(self, source): ...
    def get_asset_status(self, key): ...
    def create_playback_grant(self, session_id): ...
    def revoke_session(self, session_id): ...
    def delete_asset(self, key): ...
class LocalPrivateVideoProvider:
    supports_revocation=True
    def __init__(self,root): self.root=root
    def ingest_asset(self,source):
        key=uuid.uuid4().hex+'.mp4'; path=self.root/key; h=hashlib.sha256(); size=0
        try:
            head=source.read(32)
            if len(head)<12 or head[4:8]!=b'ftyp' or head[8:12] not in (b'isom',b'iso2',b'avc1',b'mp41',b'mp42',b'M4V ',b'qt  '): raise ValueError('Only MP4 container supported')
            with path.open('xb') as out:
                chunk=head
                while chunk:
                    size+=len(chunk)
                    if size>500*1024*1024: raise ValueError('File exceeds 500 MiB')
                    h.update(chunk); out.write(chunk); chunk=source.read(256*1024)
            try:
                probe=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file,pipe','-show_entries','stream=codec_type,codec_name','-of','json',str(path)],capture_output=True,timeout=20)
            except subprocess.TimeoutExpired:
                raise ValueError('Video validation timed out; upload a smaller supported file') from None
            if probe.returncode or not any(x.get('codec_type')=='video' and x.get('codec_name')=='h264' for x in json.loads(probe.stdout).get('streams',[])):
                raise ValueError('A valid MP4 with H.264 video is required')
            return key,h.hexdigest(),size
        except Exception:
            path.unlink(missing_ok=True); raise
    def get_asset_status(self,key): return 'ready' if (self.root/key).is_file() else 'failed'
    def create_playback_grant(self,session_id): return '/api/v1/media/'+session_id
    def revoke_session(self,session_id): return {'checked_on_each_request':True}
    def delete_asset(self,key): (self.root/key).unlink(missing_ok=True)
class TencentVodProvider:
    supports_revocation=False
    def _pending(self,*args,**kwargs): raise NotConfigured('NOT_CONFIGURED: Tencent VOD not connected')
    ingest_asset=get_asset_status=create_playback_grant=revoke_session=delete_asset=_pending
class ChannelAdapter(Protocol):
    def verify_event(self,payload): ...
    def fetch_order(self,order_id): ...
    def normalize_order(self,record): ...
    def fetch_refund(self,refund_id): ...
    def fulfill_code(self,code): ...
class ManualChannelAdapter:
    mode='manual'
    def verify_event(self,payload): return False
    def fetch_order(self,order_id): raise NotConfigured('Manual entry required')
    def normalize_order(self,record): return {**record,'source':'manual'}
    def fetch_refund(self,refund_id): raise NotConfigured('Manual refund confirmation required')
    def fulfill_code(self,code): return {'mode':'manual','automatic_delivery':False}
class ExternalChannelAdapter:
    mode='not_connected'
    def _pending(self,*args,**kwargs): raise NotConfigured('NOT_CONFIGURED: official channel adapter pending')
    verify_event=fetch_order=normalize_order=fetch_refund=fulfill_code=_pending
class TaobaoAdapter(ExternalChannelAdapter): pass
class DouyinAdapter(ExternalChannelAdapter): pass
class XiaohongshuAdapter(ExternalChannelAdapter): pass
