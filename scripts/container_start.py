import subprocess,sys,os
from pathlib import Path
sys.path.insert(0,'/app/backend')
from alembic.config import Config
from alembic import command
command.upgrade(Config('alembic.ini'),'head')
if os.environ.get('HW_ADMIN_USERNAME'):
    os.environ['PYTHONPATH']='/app/backend'
    r=subprocess.run([sys.executable,'/app/scripts/bootstrap.py'])
    if r.returncode: sys.exit(r.returncode)
import uvicorn
uvicorn.run('app.main:app',host='0.0.0.0',port=8000,proxy_headers=False,timeout_keep_alive=5,limit_concurrency=256)
