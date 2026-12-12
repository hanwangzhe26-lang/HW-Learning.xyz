"""Stage a separate reviewed preview checkout, back up, build and launch ngrok.
Run from the original WSL checkout. Never reset it or replace its application files.
"""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

DEFAULT_REF = 'origin/main'
PROJECT = 'hw-learning-preview'
ROOT = Path(__file__).resolve().parents[1]


def run(args, cwd=ROOT):
    r = subprocess.run([str(x) for x in args], cwd=cwd, capture_output=True)
    if r.returncode:
        raise RuntimeError('命令失败：' + str(args[0]) + ' ' + str(args[1]) + '；后续操作已停止，原始输出未打印以避免泄露配置。')
    return r.stdout


def find_stack(allow_incomplete=False):
    ids = run(['docker', 'ps', '-aq', '--filter', 'label=com.docker.compose.project=' + PROJECT]).decode().split()
    if not ids:
        if allow_incomplete:
            return {}
        raise RuntimeError('原预览容器不存在，请先用原ngrok启动器恢复原预览。')
    found = {}
    for item in json.loads(run(['docker', 'inspect', *ids])):
        name = item['Config']['Labels'].get('com.docker.compose.service')
        if name in ('db', 'api', 'web'):
            if name in found:
                raise RuntimeError('发现重复服务，未继续。')
            found[name] = item
    if set(found) != {'db', 'api', 'web'} and not allow_incomplete:
        raise RuntimeError('原db/api/web容器不完整，请先启动原有预览。')
    return found


def ensure_backup_stack(target, domain):
    stack = find_stack(allow_incomplete=True)
    if set(stack) == {'db', 'api', 'web'}:
        return stack
    names = [PROJECT + '_preview_pgdata', PROJECT + '_preview_media']
    inspected = subprocess.run(['docker', 'volume', 'inspect', *names], capture_output=True, text=True)
    if inspected.returncode:
        raise RuntimeError('无法确认原数据库和视频数据卷，停止恢复；未创建空数据库。')
    volumes = json.loads(inspected.stdout)
    if {v.get('Name') for v in volumes} != set(names) or any(
            (v.get('Labels') or {}).get('com.docker.compose.project') != PROJECT for v in volumes):
        raise RuntimeError('数据卷与原预览项目不匹配，未继续。')
    source = run(['git', 'show', target + ':scripts/ngrok_preview.py'])
    ast.parse(source)
    fd, name = tempfile.mkstemp(prefix='restore-preview-', suffix='.py', dir=ROOT / 'scripts')
    os.close(fd)
    helper_path = Path(name)
    try:
        helper_path.write_bytes(source)
        helper = runpy.run_path(str(helper_path))
        config = helper['load_configuration']()
        origin = helper['origin_for'](domain)
        print('原容器缺失，已确认原数据卷；仅创建备份所需容器，不启动旧网页和 API。', flush=True)
        helper['compose'](['create', '--no-recreate', '--no-build', '--pull', 'never', 'db', 'api', 'web'], config, origin)
    finally:
        helper_path.unlink(missing_ok=True)
    return find_stack()


def copy_deployment(source, destination):
    # Intentionally preserve deployment-only overrides, not unreviewed application changes.
    for name in ('compose.preview.yaml', '.env.preview.json', '.env'):
        p = source / name
        if not p.exists():
            if name != '.env':
                raise RuntimeError('缺少原部署文件：' + name)
            continue
        if p.is_symlink() or not p.is_file():
            raise RuntimeError('部署文件类型异常：' + name)
        shutil.copyfile(p, destination / name)
        if name.startswith('.env'):
            (destination / name).chmod(0o600)
    for p in (source / 'infra').rglob('*'):
        if p.is_symlink():
            raise RuntimeError('部署目录含符号链接，未继续。')
        if p.is_file():
            relative = p.relative_to(source / 'infra')
            if relative.as_posix() in ('Dockerfile.web', 'nginx.conf'):
                continue
            target = destination / 'infra' / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, target)


def resolve_target(ref):
    value = run(['git', 'rev-parse', '--verify', '--end-of-options', ref + '^{commit}']).decode().strip()
    if not re.fullmatch(r'[0-9a-f]{40}', value):
        raise RuntimeError('无法确定唯一提交版本，未继续。')
    return value


def prepare_public_assets(release):
    roots = [release / 'frontend' / app / 'public' for app in ('user-web', 'admin-web')]
    if not all(p.is_dir() for p in roots):
        raise RuntimeError('缺少新版双前端公开资源目录，未构建。')
    paths = [p for root in roots for p in [root, *root.rglob('*')]]
    if any(p.is_symlink() for p in paths):
        raise RuntimeError('公开资源含符号链接，未修改权限。')
    for p in paths:
        p.chmod(0o755 if p.is_dir() else 0o644)


def private_json(path, value):
    with path.open('x') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
    path.chmod(0o600)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--domain', default='capably-speckled-crowbar.ngrok-free.dev')
    parser.add_argument('--ref', default=DEFAULT_REF, help='要部署的提交或分支；默认获取最新 origin/main')
    args = parser.parse_args()
    if (ROOT / '.env.lan-preview.json').exists():
        raise RuntimeError('仍有局域网入口，请先用原lan_preview.py --stop清理，再恢复原预览。')
    if not (ROOT / '.env.preview.json').is_file():
        raise RuntimeError('缺少原密码配置，未生成新密码。')
    print('1/5 获取指定的界面更新版本……', flush=True)
    run(['git', 'fetch', 'origin', 'main'])
    target = resolve_target(args.ref)
    print('本次部署提交：' + target, flush=True)
    stack = ensure_backup_stack(target, args.domain)
    if not stack['db']['State']['Running']:
        run(['docker', 'start', stack['db']['Id']])
    for _ in range(90):
        r = subprocess.run(['docker', 'exec', stack['db']['Id'], 'pg_isready',
                            '-h', '127.0.0.1', '-U', 'hwpreview', '-d', 'hwpreview'], capture_output=True)
        if r.returncode == 0:
            break
        time.sleep(1)
    else:
        raise RuntimeError('原数据库未就绪，未执行同步。')
    print('2/5 备份原代码、配置、数据库和媒体……', flush=True)
    backup = ROOT / 'scripts/checkpoint_preview.py'
    expected = run(['git', 'show', target + ':scripts/checkpoint_preview.py'])
    if not backup.is_file() or backup.read_bytes() != expected:
        raise RuntimeError('本地备份工具与已验证版本不同，未执行或覆盖。')
    result = subprocess.run([sys.executable, str(backup), 'backup'], cwd=ROOT)
    if result.returncode:
        raise RuntimeError('备份未完成，未同步应用源码或重建镜像。')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:6]
    release = ROOT.parent / ('HW-Learning-release-' + stamp)
    print('3/5 在独立目录准备新版本，原目录保持原样……', flush=True)
    run(['git', 'worktree', 'add', '--detach', str(release), target])
    release.chmod(0o700)
    print('新版本目录：' + str(release), flush=True)
    copy_deployment(ROOT, release)
    prepare_public_assets(release)
    # Retain the current updater in the release so rerunning it cannot select an older bundled target.
    shutil.copyfile(Path(__file__), release / 'scripts/sync_preview_release.py')
    rollback = {}
    for service in ('api', 'web'):
        tag = 'hw-learning-preview-' + service + ':rollback-' + stamp.lower()
        run(['docker', 'tag', stack[service]['Image'], tag])
        rollback[service] = {'image_id': stack[service]['Image'], 'tag': tag}
    private_json(release / '.env.sync-release.json', {'commit': target, 'original_root': str(ROOT), 'rollback_images': rollback})
    helper = runpy.run_path(str(release / 'scripts/ngrok_preview.py'))
    config = helper['load_configuration']()
    origin = helper['origin_for'](args.domain)
    print('4/5 重建api/web；构建完成前原容器继续保留……', flush=True)
    helper['compose'](['build', '--build-arg', 'HW_RELEASE=' + target, '--build-arg', 'VITE_ORDER_SOURCE=demo', 'api', 'web'], config, origin)
    # Query the resolved image names without printing the interpolated secret environment.
    override = json.dumps({'services': {'api': {'environment': {'APP_ORIGIN': origin}}}})
    r = subprocess.run(['docker', 'compose', '--project-name', PROJECT, '-f', str(release / 'compose.preview.yaml'), '-f', '-', 'config', '--format', 'json'],
                       input=override, text=True, capture_output=True, cwd=release,
                       env={**os.environ, **config, 'APP_ORIGIN': origin})
    if r.returncode:
        raise RuntimeError('无法核验构建镜像配置，未启动新版本。')
    services = json.loads(r.stdout)['services']
    api_image = services['api'].get('image') or PROJECT + '-api'
    web_image = services['web'].get('image') or PROJECT + '-web'
    expected_hash = hashlib.sha256((release / 'backend/app/main.py').read_bytes()).hexdigest()
    check = "import hashlib; print(hashlib.sha256(open('/app/backend/app/main.py','rb').read()).hexdigest())"
    actual = run(['docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'python', api_image, '-c', check]).decode().strip()
    if actual != expected_hash:
        raise RuntimeError('API镜像内容不匹配，未启动新版本。')
    manifest = json.loads(run(['docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'cat', web_image, '/usr/share/nginx/html/release.json']))
    if manifest.get('commit') != target or manifest.get('apps') != {'student': '/', 'admin': '/admin/'}:
        raise RuntimeError('前端镜像版本或应用入口不匹配，未启动新版本。')
    run(['docker', 'run', '--rm', '--network', 'none', '--user', 'nginx', '--entrypoint', 'sh', web_image, '-c',
         'test -r /usr/share/nginx/html/index.html && test -r /usr/share/nginx/html/admin/index.html && test -r /usr/share/nginx/html/hongwen-mark.png && test -r /usr/share/nginx/html/admin/hongwen-mark.png'])
    print('镜像内容核验通过。5/5 启动公网预览；请输入原ngrok Authtoken。', flush=True)
    r = subprocess.run([sys.executable, str(release / 'scripts/ngrok_preview.py'), '--domain', args.domain], cwd=release)
    if r.returncode:
        raise RuntimeError('新版本公网检查未成功；目录与回退镜像已保留，未宣称部署成功。')
    print('当前预览使用提交：' + target, flush=True)
    print('停止命令：python3 ' + str(release / 'scripts/ngrok_preview.py') + ' --stop')
    print('原工作目录、本地改动、数据库和媒体卷均保留。')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('同步已中断；未宣称公网更新成功。', file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        print(str(error) if isinstance(error, RuntimeError) else '同步失败：' + type(error).__name__, file=sys.stderr)
        sys.exit(1)
