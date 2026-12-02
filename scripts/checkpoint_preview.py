"""Private preview checkpoint, checksum verification and isolated PostgreSQL restore drill.

No in-place restore or source reset is performed. Docker is required only for backup/drill.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
PROJECT = 'hw-learning-preview'
BASELINE = '0aaa4e640377f66c8d883a120c35a29f754299ff'
EXCLUDED = {'.git', 'node_modules', 'dist', '__pycache__', '.pytest_cache', '.venv', 'data'}
ENV_KEYS = {'APP_ENV', 'APP_ORIGIN', 'PREVIEW_TEST_MEDIA_ONLY', 'DATABASE_URL',
            'CODE_HMAC_KEY', 'MEDIA_ROOT', 'HW_ADMIN_USERNAME', 'HW_ADMIN_PASSWORD'}


class CheckpointError(RuntimeError):
    pass


def command(args, *, stdin=None, stdout=None):
    try:
        r = subprocess.run(args, stdin=stdin, stdout=stdout or subprocess.PIPE,
                           stderr=subprocess.PIPE)
    except OSError:
        raise CheckpointError('无法执行命令；请检查 Docker/Git 是否安装。') from None
    if r.returncode:
        # Never echo command arguments or raw Docker diagnostics containing credentials.
        raise CheckpointError('命令执行失败：' + args[0] + ' ' + args[1] +
                              '；原始输出未打印，避免泄露配置。')
    return r.stdout or b''


def docker(*args, **kwargs):
    return command(['docker', *args], **kwargs)


def private_json(path, value):
    with path.open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
    path.chmod(0o600)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def regular_files(root):
    for p in sorted(root.rglob('*')):
        if p.is_symlink():
            raise CheckpointError('发现符号链接，未继续复制或校验。')
        if p.is_file():
            yield p


def safe_child(root, key):
    p = Path(key)
    if not key or p.is_absolute() or '..' in p.parts:
        raise CheckpointError('媒体对象路径不安全，停止检查。')
    target = root / p
    if not target.resolve().is_relative_to(root.resolve()):
        raise CheckpointError('媒体对象路径越界，停止检查。')
    return target


def source_copy(root, destination):
    # Preserve local patches and private configuration, rather than overwriting with GitHub.
    destination.mkdir(mode=0o700)
    for current, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED)
        base = Path(current)
        for name in dirs + files:
            if (base / name).is_symlink():
                raise CheckpointError('源码含符号链接，未继续备份。')
        target = destination / base.relative_to(root)
        target.mkdir(mode=0o700, exist_ok=True)
        for name in files:
            shutil.copyfile(base / name, target / name)
            (target / name).chmod(0o600)


def identify():
    ids = docker('ps', '-aq', '--filter', 'label=com.docker.compose.project=' + PROJECT).decode().split()
    if not ids:
        raise CheckpointError('未找到预览容器。请先启动原有预览，再执行备份；不要创建新密码。')
    records = json.loads(docker('inspect', *ids))
    selected = {}
    for record in records:
        service = record['Config']['Labels'].get('com.docker.compose.service')
        if service in ('db', 'api', 'web'):
            if service in selected:
                raise CheckpointError('发现重复预览服务容器，停止备份。')
            selected[service] = record
    if set(selected) != {'db', 'api', 'web'}:
        raise CheckpointError('预览 db/api/web 容器不完整，请先启动原有预览。')
    if not selected['db']['State']['Running']:
        raise CheckpointError('数据库未运行。请先启动原有预览，再执行备份。')
    return selected


def environment(record):
    return dict(item.split('=', 1) for item in record['Config']['Env'] if '=' in item)


def psql(container, user, database, sql):
    return docker('exec', container, 'psql', '-X', '-v', 'ON_ERROR_STOP=1',
                  '-U', user, '-d', database, '-At', '-c', sql).decode().strip()


def snapshot(container, user, database):
    tables = json.loads(psql(container, user, database,
        "SELECT coalesce(json_agg(tablename ORDER BY tablename),'[]'::json) "
        "FROM pg_tables WHERE schemaname='public'"))
    result = {}
    for name in tables:
        quoted = '"' + name.replace('"', '""') + '"'
        raw = psql(container, user, database,
            "SELECT json_build_array(count(*),md5(coalesce(string_agg("
            "md5(row_to_json(t)::text),'' ORDER BY md5(row_to_json(t)::text)),''))) "
            'FROM public.' + quoted + ' t')
        result[name] = json.loads(raw)
    return result


def media_records(container, user, database):
    return json.loads(psql(container, user, database,
        "SELECT coalesce(json_agg(json_build_object('key',private_object_key,"
        "'sha256',sha256) ORDER BY id),'[]'::json) FROM video_assets WHERE state='ready'"))


def check_media(root, records):
    for record in records:
        path = safe_child(root, record['key'])
        if not path.is_file() or path.is_symlink() or digest(path) != record['sha256']:
            raise CheckpointError('可播放媒体文件缺失或哈希不匹配。')


def verify(folder):
    folder = folder.resolve()
    manifest = json.loads((folder / 'manifest.json').read_text())
    if manifest.get('format') != 1 or manifest.get('status') != 'complete':
        raise CheckpointError('备份清单不是完整格式，不能作为已完成备份。')
    expected = manifest['files']
    actual = {p.relative_to(folder).as_posix() for p in regular_files(folder)
              if p.name != 'manifest.json' or p.parent != folder}
    if set(expected) != actual:
        raise CheckpointError('备份文件集合与清单不一致。')
    for name, record in expected.items():
        path = safe_child(folder, name)
        if path.stat().st_size != record['bytes'] or digest(path) != record['sha256']:
            raise CheckpointError('备份文件校验失败。')
    check_media(folder / 'media', manifest['ready_media'])
    return manifest


def backup(parent):
    parent = parent.expanduser().resolve()
    if parent == ROOT or parent.is_relative_to(ROOT):
        raise CheckpointError('备份必须存放在项目目录外，避免进入 Git 或递归复制。')
    if not (ROOT / '.env.preview.json').is_file():
        raise CheckpointError('缺少原 .env.preview.json，停止备份；不要生成替代密钥。')
    config = json.loads((ROOT / '.env.preview.json').read_text())
    records = identify()
    db, api = records['db'], records['api']
    db_env, api_env = environment(db), environment(api)
    if (db_env.get('POSTGRES_DB') != 'hwpreview' or db_env.get('POSTGRES_USER') != 'hwpreview'
            or api_env.get('MEDIA_ROOT') != '/data/private-media'
            or api_env.get('APP_ENV') not in ('preview', 'lan')):
        raise CheckpointError('运行配置不是支持的预览栈，停止备份。')
    if (config.get('PREVIEW_DB_PASSWORD') != db_env.get('POSTGRES_PASSWORD')
            or config.get('PREVIEW_CODE_HMAC_KEY') != api_env.get('CODE_HMAC_KEY')):
        raise CheckpointError('本地密钥与运行容器不一致，停止备份；不要覆盖配置。')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = parent / ('checkpoint-' + stamp + '-' + uuid.uuid4().hex[:6])
    folder.mkdir(mode=0o700)
    running = [records[k]['Id'] for k in ('web', 'api') if records[k]['State']['Running']]
    resume_errors = []
    try:
        if running:
            print('短暂停止网页与接口写入，完成后恢复原运行状态。', flush=True)
            docker('stop', '--time', '40', *running)
        source_copy(ROOT, folder / 'source')
        private_json(folder / 'runtime-private.json',
                     {k: v for k, v in api_env.items() if k in ENV_KEYS})
        with (folder / 'database.dump').open('xb') as f:
            docker('exec', db['Id'], 'pg_dump', '-U', 'hwpreview', '-d', 'hwpreview',
                   '--format=custom', '--compress=0', '--no-owner', '--no-acl', stdout=f)
        table_state = snapshot(db['Id'], 'hwpreview', 'hwpreview')
        ready = media_records(db['Id'], 'hwpreview', 'hwpreview')
        (folder / 'media').mkdir(mode=0o700)
        docker('cp', api['Id'] + ':/data/private-media/.', str(folder / 'media'))
        check_media(folder / 'media', ready)
        git = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], capture_output=True)
        local_head = git.stdout.decode().strip() if git.returncode == 0 else None
        files = {}
        for path in regular_files(folder):
            path.chmod(0o600)
            files[path.relative_to(folder).as_posix()] = {
                'bytes': path.stat().st_size, 'sha256': digest(path)}
        manifest = {'format': 1, 'status': 'complete', 'created_utc': stamp,
                    'repository_baseline': BASELINE, 'local_git_head': local_head,
                    'source_note': 'Actual local files copied; local overrides retained, not claimed identical to baseline.',
                    'database_image': db['Image'],
                    'images': {k: r['Image'] for k, r in records.items()},
                    'tables': table_state, 'ready_media': ready, 'files': files}
        private_json(folder / 'manifest.json', manifest)
        verify(folder)
    finally:
        for ident in reversed(running):
            try:
                docker('start', ident)
            except CheckpointError:
                resume_errors.append(ident[:12])
        if resume_errors:
            print('注意：部分服务恢复运行失败，请检查 Docker。', file=sys.stderr)
    if resume_errors:
        raise CheckpointError('文件已保存，但服务恢复失败；未宣称网站恢复正常。')
    print('备份及文件校验完成：' + str(folder))
    print('数据库表：%d；可播放媒体：%d。' % (len(manifest['tables']), len(ready)))
    print('此目录含密码及密钥，不要上传 GitHub 或发送聊天；请另存到可信独立磁盘。')
    print('恢复演练命令：python3 scripts/checkpoint_preview.py drill ' + str(folder))


def drill(folder):
    folder = folder.expanduser().resolve()
    manifest = verify(folder)
    image = manifest['database_image']
    docker('image', 'inspect', image)  # No network pull and no unpinned latest image.
    name = 'hw-checkpoint-drill-' + uuid.uuid4().hex[:12]
    made = False
    passed = False
    try:
        made = True
        docker('run', '-d', '--name', name, '--network', 'none',
               '--label', 'com.hw-learning.checkpoint=restore-drill',
               '--env', 'POSTGRES_HOST_AUTH_METHOD=trust',
               image)
        for _ in range(90):
            result = subprocess.run(['docker', 'exec', name, 'pg_isready', '-h', '127.0.0.1', '-U', 'postgres'],
                                    capture_output=True)
            if result.returncode == 0:
                break
            time.sleep(1)
        else:
            raise CheckpointError('隔离恢复数据库启动超时。')
        docker('exec', name, 'createdb', '-U', 'postgres', 'checkpoint')
        with (folder / 'database.dump').open('rb') as f:
            docker('exec', '-i', name, 'pg_restore', '--exit-on-error', '--no-owner',
                   '--no-acl', '-U', 'postgres', '-d', 'checkpoint', stdin=f)
        if snapshot(name, 'postgres', 'checkpoint') != manifest['tables']:
            raise CheckpointError('恢复后数据库行数或行内容摘要不一致。')
        if media_records(name, 'postgres', 'checkpoint') != manifest['ready_media']:
            raise CheckpointError('恢复后媒体记录不一致。')
        check_media(folder / 'media', manifest['ready_media'])
        passed = True
    finally:
        if made:
            docker('rm', '-f', '-v', name)
    if passed:
        print('隔离恢复演练通过；数据库全表行数和内容摘要一致，媒体哈希一致。')
        print('原预览数据库、视频卷及配置均未覆盖；这不是完整网站恢复验收。')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    b = sub.add_parser('backup')
    b.add_argument('--output-parent', type=Path, default=ROOT.parent / 'HW-Learning-backups')
    for action in ('verify', 'drill'):
        sub.add_parser(action).add_argument('folder', type=Path)
    args = parser.parse_args()
    if args.action == 'backup':
        backup(args.output_parent)
    elif args.action == 'verify':
        verify(args.folder.expanduser())
        print('备份文件集合、大小、SHA-256及可播放媒体校验通过；尚未执行数据库恢复。')
    else:
        drill(args.folder)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('操作已中断；请检查服务是否恢复，未宣称备份或恢复完成。', file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        print(str(error) if isinstance(error, CheckpointError) else
              '操作失败：' + type(error).__name__ + '；未宣称完成。', file=sys.stderr)
        sys.exit(1)
