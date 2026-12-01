import importlib.util,json,sys
from pathlib import Path
import pytest
from app.environment import runtime_configuration

@pytest.mark.parametrize('origin',['https://sample.trycloudflare.com','https://test.example.org'])
def test_public_preview_requires_explicit_test_media_mode(origin):
    assert runtime_configuration({'APP_ENV':'preview','APP_ORIGIN':origin,'PREVIEW_TEST_MEDIA_ONLY':'1'})==('preview',origin)
    with pytest.raises(RuntimeError):runtime_configuration({'APP_ENV':'preview','APP_ORIGIN':origin})

@pytest.mark.parametrize('origin',['http://sample.trycloudflare.com','https://localhost','https://127.0.0.1','https://user:pass@example.org','https://example.org/path','https://example.org?x=1','https://example.org#fragment'])
def test_preview_rejects_unsafe_or_ambiguous_origins(origin):
    with pytest.raises(RuntimeError):runtime_configuration({'APP_ENV':'preview','APP_ORIGIN':origin,'PREVIEW_TEST_MEDIA_ONLY':'1'})

def test_formal_deployment_cannot_silently_use_local_video():
    with pytest.raises(RuntimeError):runtime_configuration({'APP_ENV':'production','APP_ORIGIN':'https://test.example.org','PREVIEW_TEST_MEDIA_ONLY':'1'})
    with pytest.raises(RuntimeError):runtime_configuration({'APP_ENV':'local','APP_ORIGIN':'https://test.example.org'})
    assert runtime_configuration({'APP_ENV':'local','APP_ORIGIN':'http://localhost:5173'})==('local','http://localhost:5173')

def launcher():
    path=Path(__file__).resolve().parents[2]/'scripts/public_preview.py'
    spec=importlib.util.spec_from_file_location('public_preview_test',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def test_preview_configuration_round_trip_keeps_password_bytes(tmp_path):
    module=launcher();password=" A$long'quoted\\test-password! "
    config=module.prepare_config({},'qa_admin',password);path=tmp_path/'private.json';module.write_config(path,config)
    assert module.load_config(path)==config and config['PREVIEW_ADMIN_PASSWORD']==password
    assert len(config['PREVIEW_DB_PASSWORD'])>=32 and len(config['PREVIEW_CODE_HMAC_KEY'])>=32
    if sys.platform!='win32':assert path.stat().st_mode&0o077==0
    assert module.prepare_config(config)['PREVIEW_CODE_HMAC_KEY']==config['PREVIEW_CODE_HMAC_KEY']

def test_tunnel_output_does_not_treat_documentation_or_malicious_url_as_success():
    module=launcher()
    assert module.public_url('INF https://small-test-site.trycloudflare.com |')=='https://small-test-site.trycloudflare.com'
    assert module.public_url('https://developers.cloudflare.com/tunnel') is None
    assert module.public_url('https://small-test-site.trycloudflare.com.attacker.invalid') is None

@pytest.mark.asyncio
@pytest.mark.parametrize('mode',['preview','lan'])
async def test_preview_disallows_manual_orders_and_keeps_demo_flow(monkeypatch,mode):
    from app import main
    from tests.test_workflow import account,course_setup,unique
    admin,*_=await account('superadmin');course,lesson,asset,shop=await course_setup(admin)
    body={'shop_id':shop['id'],'external_order_id':'PREVIEW-'+unique(),'source':'manual','items':[{'external_line_id':'1','sku':'SKU1','amount':100}]}
    with monkeypatch.context() as m:
        m.setattr(main,'ENV',mode)
        if mode=='lan':m.setattr(main,'ORIGIN','http://192.168.1.20:8089')
        rejected=await admin.call('POST','/admin/orders',body)
        assert rejected.status_code==422 and rejected.json()['code']=='PREVIEW_ONLY'
        body['source']='demo';created=await admin.call('POST','/admin/orders',body)
        assert created.status_code==201 and created.json()['source']=='demo'

@pytest.mark.asyncio
async def test_https_preview_login_uses_secure_session_cookies(monkeypatch):
    import secrets,httpx
    from app import main
    with monkeypatch.context() as m:
        m.setattr(main,'ENV','preview');m.setattr(main,'ORIGIN','https://preview.example.org')
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app),base_url='https://preview.example.org') as client:
            csrf=await client.get('/api/v1/auth/csrf');token=csrf.json()['csrf_token']
            headers={'x-csrf-token':token,'origin':'https://preview.example.org'}
            credentials={'username':'preview_'+secrets.token_hex(6),'password':secrets.token_urlsafe(18)}
            assert (await client.post('/api/v1/auth/register',json=credentials,headers=headers)).status_code==201
            login=await client.post('/api/v1/auth/login',json=credentials,headers=headers)
            assert login.status_code==200
            session=login.headers['set-cookie'].lower()
            assert 'secure' in session and 'httponly' in session and 'samesite=strict' in session
            assert (await client.get('/api/v1/auth/me')).status_code==200
            assert (await client.get('/api/v1/health')).json()['environment']=='preview'

@pytest.mark.parametrize('origin',[
    'http://192.168.1.20:8089','http://10.0.0.20:8089',
    'http://172.16.2.20:8089','http://172.31.2.20:8089',
])
def test_lan_mode_is_explicit_and_uses_only_rfc1918_addresses(origin):
    assert runtime_configuration({'APP_ENV':'lan','APP_ORIGIN':origin,'PREVIEW_TEST_MEDIA_ONLY':'1'})==('lan',origin)
    with pytest.raises(RuntimeError):runtime_configuration({'APP_ENV':'lan','APP_ORIGIN':origin})

@pytest.mark.parametrize('origin',[
    'http://8.8.8.8:8089','http://127.0.0.1:8089','http://localhost:8089',
    'http://169.254.1.20:8089','http://100.64.1.20:8089','http://172.32.1.20:8089',
    'http://192.168.1.20','http://192.168.1.20:80','https://192.168.1.20:8089',
    'http://user:pass@192.168.1.20:8089','http://192.168.1.20:8089/path',
    'http://192.168.1.20:8089?query','http://192.168.1.20:8089#fragment',
])
def test_lan_mode_does_not_open_public_or_ambiguous_origins(origin):
    with pytest.raises(RuntimeError):runtime_configuration({'APP_ENV':'lan','APP_ORIGIN':origin,'PREVIEW_TEST_MEDIA_ONLY':'1'})

@pytest.mark.asyncio
async def test_lan_login_keeps_http_only_cookie_and_rejects_other_origins(monkeypatch):
    import secrets,httpx
    from app import main
    origin='http://192.168.1.20:8089'
    with monkeypatch.context() as m:
        m.setattr(main,'ENV','lan');m.setattr(main,'ORIGIN',origin)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app),base_url=origin) as client:
            token=(await client.get('/api/v1/auth/csrf')).json()['csrf_token']
            headers={'x-csrf-token':token,'origin':origin}
            credentials={'username':'lan_'+secrets.token_hex(6),'password':secrets.token_urlsafe(18)}
            assert (await client.post('/api/v1/auth/register',json=credentials,headers=headers)).status_code==201
            login=await client.post('/api/v1/auth/login',json=credentials,headers=headers)
            assert login.status_code==200
            cookie=login.headers['set-cookie'].lower()
            assert 'httponly' in cookie and 'samesite=strict' in cookie and 'secure' not in cookie
            assert (await client.get('/api/v1/auth/me')).status_code==200
            assert (await client.get('/api/v1/health',headers={'host':'old-tunnel.trycloudflare.com'})).status_code==403
            denied=await client.post('/api/v1/auth/logout',headers={**headers,'origin':'http://192.168.1.21:8089'})
            assert denied.status_code==403 and denied.json()['code']=='CSRF_REJECTED'
            assert (await client.get('/api/v1/auth/me')).status_code==200
            assert (await client.post('/api/v1/auth/logout',headers=headers)).status_code==200

@pytest.mark.asyncio
async def test_real_lan_bootstrap_initializes_admin_then_allows_login(monkeypatch):
    import os,secrets,subprocess,httpx
    from app import main
    root=Path(__file__).resolve().parents[2]
    origin='http://192.168.1.20:8089'
    credentials={'username':'lan_boot_'+secrets.token_hex(6),'password':secrets.token_urlsafe(18)}
    env={**os.environ,'PYTHONPATH':str(root/'backend'),'APP_ENV':'lan',
         'APP_ORIGIN':origin,'PREVIEW_TEST_MEDIA_ONLY':'1',
         'HW_ADMIN_USERNAME':credentials['username'],
         'HW_ADMIN_PASSWORD':credentials['password'],'HW_SEED_DEMO':'0'}
    # Execute the same script called by container_start.py; importing app.main alone
    # does not exercise this startup gate.
    result=subprocess.run([sys.executable,str(root/'scripts/bootstrap.py')],
                          cwd=root/'backend',env=env,capture_output=True,text=True,timeout=30)
    assert result.returncode==0,result.stdout+result.stderr
    assert credentials['password'] not in result.stdout+result.stderr
    with monkeypatch.context() as m:
        m.setattr(main,'ENV','lan');m.setattr(main,'ORIGIN',origin)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app),base_url=origin) as client:
            token=(await client.get('/api/v1/auth/csrf')).json()['csrf_token']
            login=await client.post('/api/v1/auth/login',json=credentials,
                                    headers={'x-csrf-token':token,'origin':origin})
            assert login.status_code==200 and 'superadmin' in login.json()['roles']
