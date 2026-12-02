"""Native Nginx -> FastAPI -> isolated PostgreSQL acceptance and backup/restore drill.
Requires a system/vendor-packaged NGINX_BIN; does not install software or touch preview DB.
"""
import os,sys,subprocess,time,json,uuid,hashlib,shutil
from pathlib import Path
import httpx,psycopg
from pgserver.postgres_server import POSTGRES_BIN_PATH
root=Path(__file__).resolve().parents[1]
for line in (root/'.env').read_text().splitlines():
    if line and not line.startswith('#'):
        k,v=line.split('=',1);os.environ.setdefault(k,v)
assert os.environ.get('APP_ENV')=='local','Local QA only'
nginx=Path(os.environ['NGINX_BIN']).resolve();assert nginx.is_file()
work=root/'data/proxy-qa';work.mkdir(parents=True,exist_ok=True);work.chmod(0o700)
pg=work/'postgres';media=work/'private-media';media.mkdir(exist_ok=True)
os.environ.update(DATABASE_URL='postgresql+psycopg://postgres@127.0.0.1:55432/postgres',MEDIA_ROOT=str(media),APP_ORIGIN='http://127.0.0.1:8080',TRUSTED_PROXY_CIDRS='127.0.0.1/32',HW_WEB_PORT='8080',HW_SEED_DEMO='1')
children=[]
def run(args,**kwargs):
    r=subprocess.run([str(x) for x in args],capture_output=True,**kwargs)
    if r.returncode:raise RuntimeError(f'QA command failed: {Path(str(args[0])).name}: {r.stderr.decode(errors="replace")[:1000]}')
    return r

def wait_db():
    for _ in range(100):
        try:
            with psycopg.connect('postgresql://postgres@127.0.0.1:55432/postgres'):return
        except psycopg.OperationalError:time.sleep(.1)
    raise RuntimeError('Isolated PostgreSQL did not start')
def wait_api():
    for _ in range(150):
        try:
            if httpx.get('http://127.0.0.1:8080/api/v1/health',trust_env=False,timeout=1).status_code==200:return
        except httpx.HTTPError:pass
        time.sleep(.1)
    raise RuntimeError('Nginx/API did not start')
try:
    if not (pg/'PG_VERSION').exists():run([POSTGRES_BIN_PATH/'initdb','-D',pg,'-U','postgres','--auth=trust','--encoding=UTF8'])
    log=(work/'services.log').open('ab')
    children.append(subprocess.Popen([str(POSTGRES_BIN_PATH/'postgres'),'-D',str(pg),'-h','127.0.0.1','-p','55432','-k',''],stdout=log,stderr=log));wait_db()
    run([sys.executable,root/'scripts/run_backend.py','scripts/migrate.py'])
    run([sys.executable,root/'scripts/run_backend.py','scripts/bootstrap.py'])
    children.append(subprocess.Popen([sys.executable,str(root/'scripts/run_backend.py')],stdout=log,stderr=log))
    config=(root/'infra/nginx.conf').read_text().replace('listen 80;','listen 8080;').replace('http://api:8000','http://127.0.0.1:8000').replace('/usr/share/nginx/html',str(root/'frontend/dist'))
    temporary=''.join(name+'_temp_path '+str(work/name)+';\n' for name in ('client_body','proxy','fastcgi','uwsgi','scgi'))
    config='pid '+str(work/'nginx.pid')+';\nerror_log stderr warn;\nevents {worker_connections 256;}\nhttp {access_log off;\n'+temporary+config+'\n}\n'
    (work/'nginx.conf').write_text(config)
    run([nginx,'-t','-p',str(work)+'/', '-c',str(work/'nginx.conf')])
    children.append(subprocess.Popen([str(nginx),'-p',str(work)+'/', '-c',str(work/'nginx.conf'),'-g','daemon off;'],stdout=log,stderr=log));wait_api()
    check=run([sys.executable,root/'scripts/http_smoke.py']);print(check.stdout.decode(),end='')
    # Static production app, CSP, spoofed proxy IP handling and upstream size denial.
    with httpx.Client(base_url='http://127.0.0.1:8080',trust_env=False,timeout=10) as c:
        page=c.get('/');assert page.status_code==200 and '<div id="app">' in page.text
        assert "frame-ancestors 'none'" in page.headers['content-security-policy']
        assert page.headers['x-frame-options']=='DENY'
        denied=c.post('/api/v1/auth/register',content=b'x'*70000)
        assert denied.status_code==413 and denied.json()['code']=='PAYLOAD_TOO_LARGE'
        results=[c.get('/api/v1/health',headers={'x-forwarded-for':f'203.0.113.{n}'}) for n in range(80)]
        assert any(r.status_code==429 for r in results),'Spoofed client header bypassed proxy rate limit'
        assert all(r.status_code in (200,429) for r in results)
    print(json.dumps({'native_nginx':'passed','production_static_app':True,'CSP':True,'oversized_body':413,'spoofed_forwarded_ip_burst':'limited','listen':'8080 instead of container 80','upstream':'loopback instead of container DNS'}),flush=True)
    # Restore a custom-format snapshot into a newly-created disposable DB on this isolated server.
    dump=work/'database.dump';run([POSTGRES_BIN_PATH/'pg_dump','-h','127.0.0.1','-p','55432','-U','postgres','-d','postgres','-Fc','-f',dump]);dump.chmod(0o600)
    restore_name='qa_restore_'+uuid.uuid4().hex[:12]
    from psycopg import sql
    with psycopg.connect('postgresql://postgres@127.0.0.1:55432/postgres',autocommit=True) as db:db.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(restore_name)))
    try:
        run([POSTGRES_BIN_PATH/'pg_restore','-h','127.0.0.1','-p','55432','-U','postgres','-d',restore_name,'--no-owner','--exit-on-error',dump])
        def snapshot(name):
            with psycopg.connect('host=127.0.0.1 port=55432 user=postgres dbname='+name) as db:
                tables=[r[0] for r in db.execute("select tablename from pg_tables where schemaname='public' order by tablename")]
                # Independent full-row multiset checksum; never output private rows or hashes of passwords.
                return {t:sorted(json.dumps(row,sort_keys=True,default=str) for row in db.execute(sql.SQL('select to_jsonb(t) from {} t').format(sql.Identifier(t))).fetchall()) for t in tables}
        original=snapshot('postgres');restored=snapshot(restore_name);assert original==restored
        restored_media=work/'restored-media';shutil.copytree(media,restored_media,dirs_exist_ok=True)
        with psycopg.connect('postgresql://postgres@127.0.0.1:55432/'+restore_name) as db:
            videos=list(db.execute("select private_object_key,sha256 from video_assets where state='ready'"))
            for key,digest in videos:assert hashlib.sha256((restored_media/key).read_bytes()).hexdigest()==digest
            assert db.execute('select version_num from alembic_version').fetchone()[0]=='0002'
        print(json.dumps({'backup_restore':'passed','tables_compared':len(original),'rows_compared':sum(map(len,original.values())),'private_videos_sha256_checked':len(videos),'migration':'0002','isolated_from_preview':True}),flush=True)
    finally:
        with psycopg.connect('postgresql://postgres@127.0.0.1:55432/postgres',autocommit=True) as db:db.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(restore_name)))
finally:
    for child in reversed(children):
        if child.poll() is None:child.terminate()
    for child in reversed(children):
        try:child.wait(timeout=10)
        except subprocess.TimeoutExpired:child.kill();child.wait()
