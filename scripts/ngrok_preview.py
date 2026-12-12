"""Start an account-backed HTTPS preview using the official ngrok Docker image.

Reuse existing preview secrets, images and volumes. Authtoken is entered locally,
passed through the Docker client's environment, and never written to project files.
"""
import argparse
import getpass
import gzip
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener
import warnings

ROOT = Path(__file__).resolve().parents[1]
NAME = 'hw-learning-preview-ngrok'
IMAGE = 'ngrok/ngrok:latest'
LABEL = 'com.hw-learning.preview'
DEFAULT_DOMAIN = 'capably-speckled-crowbar.ngrok-free.dev'


def origin_for(value):
    value = value.strip().rstrip('/')
    if '://' not in value:
        value = 'https://' + value
    p = urlsplit(value)
    if (p.scheme != 'https' or p.username or p.password or p.path or p.query or p.fragment
            or p.port not in (None, 443) or not p.hostname
            or not re.fullmatch(r'[a-z0-9-]+\.ngrok-free\.(?:dev|app)', p.hostname)):
        raise ValueError('请输入 ngrok 分配的完整开发域名，不带路径或账号密码')
    return 'https://' + p.hostname


def load_configuration():
    config = json.loads((ROOT / '.env.preview.json').read_text())
    keys = ('PREVIEW_DB_PASSWORD', 'PREVIEW_CODE_HMAC_KEY',
            'PREVIEW_ADMIN_USERNAME', 'PREVIEW_ADMIN_PASSWORD')
    if not isinstance(config, dict) or any(not isinstance(config.get(k), str) or not config[k] for k in keys):
        raise RuntimeError('原有预览配置不完整，未生成新密码或修改数据')
    return {k: v for k, v in config.items() if isinstance(v, str)}


def redact(text, secrets):
    for value in sorted((v for v in secrets if v), key=len, reverse=True):
        text = text.replace(value, '[已隐藏]')
    return text


def docker(args, secrets=(), env=None):
    result = subprocess.run(['docker'] + args, env=env, capture_output=True, text=True)
    if result.returncode:
        detail = redact((result.stderr or result.stdout or '')[-4000:], secrets)
        raise RuntimeError('Docker 命令失败：\n' + detail)
    return result.stdout + (result.stderr if args and args[0] == 'logs' else '')


def owned_container():
    result = subprocess.run(['docker', 'inspect', '--format', '{{json .Config.Labels}}', NAME],
                            capture_output=True, text=True)
    if result.returncode:
        return False
    labels = json.loads(result.stdout) or {}
    if labels.get(LABEL) != 'ngrok':
        raise RuntimeError('同名容器不属于本预览脚本，未停止或覆盖')
    return True


def remove_tunnel():
    if owned_container():
        docker(['rm', '-f', NAME])


def compose(args, config, origin):
    override = json.dumps({'services': {'api': {'environment': {
        'APP_ENV': 'preview', 'APP_ORIGIN': origin, 'PREVIEW_TEST_MEDIA_ONLY': '1', 'HW_SEED_DEMO': '0'}}}})
    command = ['docker', 'compose', '--project-name', 'hw-learning-preview',
               '-f', str(ROOT / 'compose.preview.yaml'), '-f', '-']
    result = subprocess.run(command + args, cwd=ROOT, input=override, text=True,
                            capture_output=True, env={**os.environ, **config, 'APP_ORIGIN': origin})
    output = redact((result.stdout or '') + (result.stderr or ''), config.values())
    if output:
        print(output, end='' if output.endswith('\n') else '\n', flush=True)
    if result.returncode:
        raise RuntimeError('网站 Docker 命令失败，未宣称发布成功')


def fetch(opener, url):
    # Officially supported header skips ngrok's free-tier browser interstitial
    # for machine checks. Browsers may still show the initial Visit Site page.
    request = Request(url, headers={'ngrok-skip-browser-warning': '1', 'Accept-Encoding': 'gzip',
                                    'User-Agent': 'HW-Learning-preview-check/1'})
    with opener.open(request, timeout=10) as response:
        limit = 4 * 1024 * 1024
        data = response.read(limit + 1)
        if response.status != 200 or len(data) > limit:
            raise RuntimeError('响应状态或资源大小不符合预期')
        if response.headers.get('Content-Encoding', '').lower() == 'gzip':
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as decoded:
                data = decoded.read(limit + 1)
            if len(data) > limit:
                raise RuntimeError('解压后的资源大小不符合预期')
        return response.headers.get('Content-Type', ''), data


def verify_health(opener, origin):
    _, data = fetch(opener, origin + '/api/v1/health')
    value = json.loads(data)
    if not (value.get('status') == 'ok' and value.get('environment') == 'preview'
            and value.get('database') == 'postgresql'):
        raise RuntimeError('健康响应不是预期的公网测试模式')


def verify_public(opener, origin):
    verify_health(opener, origin)
    mime, data = fetch(opener, origin + '/release.json')
    if 'application/json' not in mime:
        raise RuntimeError('没有返回新版发布清单，可能仍在运行旧镜像')
    release = json.loads(data)
    if release.get('apps') != {'student': '/', 'admin': '/admin/'}:
        raise RuntimeError('发布清单不包含双前端入口')
    metadata = ROOT / '.env.sync-release.json'
    if metadata.exists() and release.get('commit') != json.loads(metadata.read_text()).get('commit'):
        raise RuntimeError('公网返回的版本与本次部署不一致')
    for prefix, name in (('/', '学员端'), ('/admin/', '管理端')):
        mime, html = fetch(opener, origin + prefix)
        if 'text/html' not in mime:
            raise RuntimeError(name + '页面类型不正确')
        scripts = re.findall(r'<script\b[^>]*\bsrc=["\']([^"\']+)["\']', html.decode(errors='replace'), re.I)
        entry = next((path for path in scripts if re.fullmatch(re.escape(prefix) + r'assets/[a-zA-Z0-9_-]+\.js', path)), None)
        if not entry:
            raise RuntimeError(name + '没有返回构建后的应用入口')
        mime, data = fetch(opener, origin + entry)
        if not data or not any(kind in mime for kind in ('application/javascript', 'text/javascript')):
            raise RuntimeError(name + '应用脚本没有正常返回')


def prepare_agent_config():
    # Contains no token. Explicitly disable the unauthenticated local agent API
    # when using host networking, regardless of defaults in the Docker image.
    path = ROOT / '.env.ngrok-agent.json'
    value = {'version': '3', 'agent': {'web_addr': False}}
    if path.exists():
        if json.loads(path.read_text()) != value:
            raise RuntimeError('已有其他 ngrok agent 配置，未覆盖')
    else:
        path.write_text(json.dumps(value) + '\n')
        path.chmod(0o644)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--domain', default=DEFAULT_DOMAIN)
    parser.add_argument('--stop', action='store_true')
    args = parser.parse_args()
    origin = origin_for(args.domain)
    docker(['info', '--format', '{{.ServerVersion}}'])
    config = load_configuration()
    if args.stop:
        remove_tunnel()
        compose(['--profile', 'tunnel', 'down'], config, origin)
        print('ngrok 与网站容器已停止，数据库和视频卷保留。')
        return
    if (ROOT / '.env.lan-preview.json').exists():
        raise RuntimeError('请先运行 python3 scripts/lan_preview.py --stop 删除旧局域网入口')
    # Refuse an unrelated name collision before changing the running stack.
    owned_container()
    inspected = subprocess.run(['docker', 'image', 'inspect', IMAGE], capture_output=True)
    if inspected.returncode:
        print('首次使用，正在下载 ngrok 官方镜像……', flush=True)
        docker(['pull', IMAGE])
    print('请粘贴 ngrok 的 Authtoken；输入不会显示，不是 API Key。', flush=True)
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        token = getpass.getpass('ngrok Authtoken：')
    if not token or len(token) > 4096 or any(c.isspace() for c in token):
        raise RuntimeError('Authtoken 为空或含空白字符，请重新输入')
    agent_config = prepare_agent_config()
    private = [token] + list(config.values())
    compose(['--profile', 'tunnel', 'stop', 'tunnel'], config, origin)
    # An existing managed ngrok endpoint is stopped before the API origin changes.
    remove_tunnel()
    compose(['up', '--no-build', '--pull', 'never', '-d', 'db', 'api', 'web'], config, origin)
    direct = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + 180
    last = '服务尚未就绪'
    print('正在检查本机网站……', flush=True)
    while time.monotonic() < deadline:
        try:
            verify_health(direct, 'http://127.0.0.1:8088')
            break
        except Exception as error:
            last = type(error).__name__
        time.sleep(1)
    else:
        raise RuntimeError('本机健康检查失败：' + last + '；容器保留，请发送输出')
    print('正在连接 ngrok 并检查公网首页、接口及入口脚本……', flush=True)
    env = {**os.environ, 'NGROK_AUTHTOKEN': token}
    created = False
    try:
        # Do not put the token into command-line arguments or print docker inspect.
        created = True
        docker(['run', '-d', '--name', NAME, '--label', LABEL + '=ngrok',
                '--network', 'host', '--env', 'NGROK_AUTHTOKEN',
                '--env', 'HTTP_PROXY=', '--env', 'HTTPS_PROXY=',
                '--env', 'ALL_PROXY=', '--env', 'http_proxy=',
                '--env', 'https_proxy=', '--env', 'all_proxy=',
                '--env', 'http_proxy_env=', '--env', 'HTTP_PROXY_ENV=',
                '--mount', f'type=bind,src={agent_config},dst=/etc/hw-ngrok.json,readonly',
                '--env', 'NO_PROXY=localhost,127.0.0.1,::1',
                '--env', 'no_proxy=localhost,127.0.0.1,::1',
                IMAGE, 'http', 'http://127.0.0.1:8088', '--url', origin,
                '--config', '/etc/hw-ngrok.json', '--inspect=false',
                '--log', 'stdout', '--log-format', 'json'], private, env)
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            state = docker(['inspect', '--format', '{{.State.Running}}', NAME], private).strip()
            if state != 'true':
                raise RuntimeError('ngrok 进程已退出')
            for opener in (build_opener(), direct):
                try:
                    verify_public(opener, origin)
                    print('\n公网首页、接口和入口脚本检查通过：' + origin, flush=True)
                    print('后台：' + origin + '/admin')
                    print('沿用原管理员；学员使用各自注册的账号。')
                    print('首次浏览器访问可能需要点击 ngrok 的 Visit Site。')
                    print('可以关闭此终端，电脑和 Docker 仍需保持运行。')
                    print('停止：python3 scripts/ngrok_preview.py --stop')
                    print('这不代表已完成手机浏览器验收或视频保护验收。')
                    return
                except Exception as error:
                    last = type(error).__name__ + ': ' + str(error)
            time.sleep(2)
        raise RuntimeError('公网检查未通过：' + last)
    except BaseException:
        if created:
            try:
                print('ngrok 日志（认证信息已隐藏）：', flush=True)
                print(redact(docker(['logs', '--tail', '35', NAME], private), private), flush=True)
            except Exception:
                print('未能读取 ngrok 日志。', flush=True)
            try:
                remove_tunnel()
            except Exception:
                print('自动清理失败，请运行 python3 scripts/ngrok_preview.py --stop', flush=True)
        raise


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\n启动已中断；如需停止本地网站，运行 python3 scripts/ngrok_preview.py --stop')
        sys.exit(1)
    except Exception as error:
        print(str(error) if isinstance(error, (RuntimeError, ValueError)) else type(error).__name__, file=sys.stderr)
        sys.exit(1)
