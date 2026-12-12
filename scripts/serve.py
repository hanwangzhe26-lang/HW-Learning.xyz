"""One supervisor keeps PostgreSQL, FastAPI and Vite in one execution namespace."""
import os,sys,subprocess,signal,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
children=[]
qa_helper=None
def cleanup(*_):
    if qa_helper is not None and qa_helper.poll() is None:qa_helper.terminate()
    for c in reversed(children):
        if c.poll() is None: c.terminate()
    for c in reversed(children):
        try:c.wait(timeout=5)
        except subprocess.TimeoutExpired:c.kill()
signal.signal(signal.SIGTERM,lambda *_:(cleanup(),sys.exit(0)))
signal.signal(signal.SIGINT,lambda *_:(cleanup(),sys.exit(0)))
# PostgreSQL can instead be supplied through .env (Docker uses its db service).
if os.environ.get('HW_EMBEDDED_PG','1')=='1':
    from pgserver.postgres_server import POSTGRES_BIN_PATH
    data=root/'data';data.mkdir(exist_ok=True);pg=data/(os.environ.get('HW_TEST_PG_DIR','test-postgres') if '--test' in sys.argv else 'postgres')
    if not (pg/'PG_VERSION').exists():
        r=subprocess.run([str(POSTGRES_BIN_PATH/'initdb'),'-D',str(pg),'-U','postgres','--auth=trust','--encoding=UTF8'],capture_output=True)
        if r.returncode: print(r.stderr.decode());sys.exit(r.returncode)
    children.append(subprocess.Popen([str(POSTGRES_BIN_PATH/'postgres'),'-D',str(pg),'-h','127.0.0.1','-p','55432','-k',''],stdout=open(data/'postgres.log','a'),stderr=subprocess.STDOUT))
    import psycopg
    for _ in range(50):
        try:
            c=psycopg.connect('postgresql://postgres@127.0.0.1:55432/postgres');c.close();break
        except psycopg.OperationalError:time.sleep(.1)
    else: cleanup();sys.exit('PostgreSQL failed to start; see data/postgres.log')
for line in (root/'.env').read_text().splitlines():
    if line and not line.startswith('#'):
        k,v=line.split('=',1);os.environ.setdefault(k,v)
if '--test' in sys.argv:
    os.environ['MEDIA_ROOT']=str(root/'data/test-private-media')
if '--port' in sys.argv:
    os.environ['APP_ORIGIN']='http://127.0.0.1:'+sys.argv[sys.argv.index('--port')+1]
r=subprocess.run([sys.executable,str(root/'scripts/run_backend.py'),'scripts/migrate.py'])
if r.returncode:cleanup();sys.exit(r.returncode)
if '--test' not in sys.argv and os.environ.get('HW_ADMIN_USERNAME'):
    r=subprocess.run([sys.executable,str(root/'scripts/run_backend.py'),'scripts/bootstrap.py'])
    if r.returncode:cleanup();sys.exit(r.returncode)
if '--test' in sys.argv:
    # Real TCP database, ASGI HTTP integration tests, no mocked DB.
    args=sys.argv[sys.argv.index('--test')+1:]
    r=subprocess.run([sys.executable,'-m','pytest',*args],cwd=root/'backend');cleanup();sys.exit(r.returncode)
api_process=subprocess.Popen([sys.executable,str(root/'scripts/run_backend.py')]);children.append(api_process)
port=os.environ.get('PORT','5173')
if '--port' in sys.argv: port=sys.argv[sys.argv.index('--port')+1]
children.append(subprocess.Popen(['npm','run','dev','--','--host','127.0.0.1','--port',port,'--strictPort'],cwd=root/'frontend'/'user-web'))
if os.environ.get('HW_BROWSER_DELIVERY')=='1' and '--http-check' not in sys.argv:
    qa_helper=subprocess.Popen([sys.executable,str(root/'scripts/browser_delivery.py')])
if '--http-check' in sys.argv:
    os.environ['HW_WEB_PORT']=port
    import httpx
    for _ in range(100):
        try:
            r=httpx.get('http://127.0.0.1:'+port+'/api/v1/health',timeout=1,trust_env=False)
            if r.status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.1)
    else:cleanup();sys.exit('HTTP services did not become ready')
    r=subprocess.run([sys.executable,str(root/'scripts/http_smoke.py')])
    if r.returncode:cleanup();sys.exit(r.returncode)
    api_process.terminate();api_process.wait(timeout=10)
    pg_process=children[0];pg_process.terminate();pg_process.wait(timeout=10)
    children[0]=subprocess.Popen([str(POSTGRES_BIN_PATH/'postgres'),'-D',str(pg),'-h','127.0.0.1','-p','55432','-k',''],stdout=open(data/'postgres.log','a'),stderr=subprocess.STDOUT)
    for _ in range(50):
        try:
            c=psycopg.connect('postgresql://postgres@127.0.0.1:55432/postgres');c.close();break
        except psycopg.OperationalError:time.sleep(.1)
    api_process=subprocess.Popen([sys.executable,str(root/'scripts/run_backend.py')]);children.append(api_process)
    for _ in range(50):
        try:
            r=httpx.get('http://127.0.0.1:'+port+'/api/v1/health',timeout=1,trust_env=False)
            if r.status_code==200:break
        except httpx.HTTPError:pass
        time.sleep(.1)
    r=subprocess.run([sys.executable,str(root/'scripts/http_smoke.py'),'--verify-only']);cleanup();sys.exit(r.returncode)
try:
    while all(c.poll() is None for c in children):time.sleep(1)
finally:cleanup()
