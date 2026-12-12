"""Use a fresh GitHub-hosted runner to test stopped-container recovery only."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile

if os.environ.get('GITHUB_ACTIONS') != 'true':
    raise SystemExit('This check is restricted to the isolated GitHub Actions runner.')
repo=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('preview_sync_check',repo/'scripts/sync_preview_release.py')
sync=importlib.util.module_from_spec(spec);spec.loader.exec_module(sync)

def docker(*args):
    result=subprocess.run(['docker',*args],capture_output=True,text=True)
    if result.returncode:raise RuntimeError('Isolated Docker check failed: '+args[0])
    return result.stdout

assert not sync.find_stack(allow_incomplete=True),'Runner already contains an unrelated preview stack'
volumes=[sync.PROJECT+'_preview_pgdata',sync.PROJECT+'_preview_media']
for volume in volumes:
    assert subprocess.run(['docker','volume','inspect',volume],capture_output=True).returncode!=0,'Runner already contains a preview data volume'
created=[]
with tempfile.TemporaryDirectory(prefix='preview-recovery-ci-') as folder:
    root=Path(folder);(root/'scripts').mkdir()
    sync.ROOT=root
    (root/'.env.preview.json').write_text(json.dumps({'PREVIEW_DB_PASSWORD':'ci-db-password','PREVIEW_CODE_HMAC_KEY':'ci-only-key-not-for-real-data-12345','PREVIEW_ADMIN_USERNAME':'ci-admin','PREVIEW_ADMIN_PASSWORD':'ci-password'}))
    config={'services':{
        'db':{'image':'hw-web-check:latest','volumes':['preview_pgdata:/var/lib/postgresql/data']},
        'api':{'image':'hw-web-check:latest','volumes':['preview_media:/data/private-media']},
        'web':{'image':'hw-web-check:latest'}},
        'volumes':{'preview_pgdata':{},'preview_media':{}}}
    compose_file=root/'compose.preview.yaml';compose_file.write_text(json.dumps(config))
    try:
        try:sync.ensure_backup_stack(os.environ['GITHUB_SHA'],'ci.ngrok-free.dev')
        except RuntimeError as error:assert '未创建空数据库' in str(error)
        else:raise AssertionError('Missing data volumes must stop recovery')
        for index,volume in enumerate(volumes):
            docker('volume','create','--label','com.docker.compose.project='+sync.PROJECT,'--label','com.docker.compose.volume='+('preview_pgdata' if index==0 else 'preview_media'),volume)
            created.append(volume)
            docker('run','--rm','--entrypoint','sh','-v',volume+':/saved','hw-web-check:latest','-c','printf preserved-canary > /saved/canary')
        first=sync.ensure_backup_stack(os.environ['GITHUB_SHA'],'ci.ngrok-free.dev')
        assert set(first)=={'db','api','web'}
        assert all(not item['State']['Running'] for item in first.values()),'Recovery must not start applications before backup'
        docker('rm',first['web']['Id'])
        second=sync.ensure_backup_stack(os.environ['GITHUB_SHA'],'ci.ngrok-free.dev')
        assert first['db']['Id']==second['db']['Id'] and first['api']['Id']==second['api']['Id'],'Existing containers must remain intact'
        assert all(not item['State']['Running'] for item in second.values())
        for volume in volumes:
            assert docker('run','--rm','--entrypoint','cat','-v',volume+':/saved:ro','hw-web-check:latest','/saved/canary')=='preserved-canary'
        assert not list((root/'scripts').iterdir()),'Temporary recovery helper was not removed'
        print('Missing/partial containers recovered stopped; existing volume data preserved; missing-volume guard passed.')
    finally:
        if created:
            docker('compose','--project-name',sync.PROJECT,'-f',str(compose_file),'down','--volumes')
            for volume in created:
                if subprocess.run(['docker','volume','inspect',volume],capture_output=True).returncode==0:docker('volume','rm',volume)
