import os,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
for line in (root/'.env').read_text().splitlines():
    if line and not line.startswith('#'):
        k,v=line.split('=',1); os.environ.setdefault(k,v)
os.chdir(root/'backend'); sys.path.insert(0,str(root/'backend'))
if len(sys.argv)>1:
    import runpy
    target=sys.argv[1]; sys.argv=sys.argv[1:]; runpy.run_path(str(root/target),run_name='__main__')
else:
    import uvicorn
    uvicorn.run('app.main:app',host='127.0.0.1',port=8000,proxy_headers=False,timeout_keep_alive=5,limit_concurrency=256)
