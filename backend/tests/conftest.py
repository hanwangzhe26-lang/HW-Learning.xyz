import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import pytest
from app.core import SessionLocal
from app.models import RateBucket
from sqlalchemy import delete
@pytest.fixture(autouse=True)
def isolate_rate_buckets():
    from app.protection import admission
    admission.reset()
    with SessionLocal.begin() as db: db.execute(delete(RateBucket))

@pytest.fixture(scope='session',autouse=True)
def valid_video_fixture():
    import subprocess
    path=Path(__file__).resolve().parents[2]/'data/demo.mp4'
    if not path.exists():
        result=subprocess.run(['ffmpeg','-y','-f','lavfi','-i','color=c=0x20584A:s=320x180:r=25:d=3','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(path)],capture_output=True)
        assert result.returncode==0, result.stderr.decode()
