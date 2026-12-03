"""Read-only source readiness report. Never reads .env, databases or credentials."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FILES = ('backend/app/main.py', 'backend/app/adapters.py',
         'backend/app/environment.py', 'infra/nginx.conf', 'scripts/container_start.py')


def report(root):
    sources, identities, checks = {}, {}, []
    for name in FILES:
        try:
            data = (root / name).read_bytes()
            sources[name] = data.decode('utf-8')
            identities[name] = hashlib.sha256(data).hexdigest()
        except (OSError, UnicodeError):
            checks.append({'id': 'source:' + name, 'status': 'blocked',
                           'detail': '源码不可读；不能据此判断能力已完成。'})
    def add(ident, status, detail, source=None):
        checks.append({'id': ident, 'status': status, 'detail': detail, 'source': source})
    def nodes(name):
        try:
            return list(ast.walk(ast.parse(sources.get(name, ''))))
        except SyntaxError:
            add('syntax:' + name, 'blocked', '源码解析失败。', name)
            return []
    main = nodes('backend/app/main.py')
    local = any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                and n.func.id == 'LocalPrivateVideoProvider' for n in main)
    add('video-provider', 'blocked' if local else 'needs_validation',
        'API仍实例化本地明文媒体服务。' if local else '未发现本地实例化；仍需核对工厂、配置及真实云调用。',
        'backend/app/main.py')
    adapters = nodes('backend/app/adapters.py')
    tencent = next((n for n in adapters if isinstance(n, ast.ClassDef)
                    and n.name == 'TencentVodProvider'), None)
    pending = tencent is None or any(isinstance(n, ast.Raise)
        and isinstance(n.exc, ast.Call) and isinstance(n.exc.func, ast.Name)
        and n.exc.func.id == 'NotConfigured' for n in ast.walk(tencent))
    add('tencent-adapter', 'blocked' if pending else 'needs_validation',
        '腾讯云适配器缺失或仍为未配置占位。' if pending else '源码不再是原占位；需要真实上传、转码和DRM验证。',
        'backend/app/adapters.py')
    env_nodes = nodes('backend/app/environment.py')
    guarded = any(isinstance(n, ast.Constant) and isinstance(n.value, str)
        and 'Formal deployment is disabled' in n.value for n in env_nodes)
    add('production-mode', 'blocked' if guarded else 'needs_validation',
        '正式部署模式仍被应用拒绝；保留该门槛直到云视频验证完成。' if guarded else
        '未发现原部署门槛；必须审查正式模式的实际配置和失败策略。', 'backend/app/environment.py')
    csp = sources.get('infra/nginx.conf', '')
    restricted = "media-src 'self';" in csp or "connect-src 'self';" in csp
    add('cloud-player-csp', 'blocked' if restricted else 'needs_validation',
        '播放器跨域媒体或许可证请求仍受同源策略限制。' if restricted else
        '需按实际媒体、许可证和证书域名验证CSP/CORS；不可放开任意域名。', 'infra/nginx.conf')
    startup = sources.get('scripts/container_start.py', '')
    add('database-migration-account', 'needs_validation',
        '当前启动器包含启动时迁移；上线前分离迁移步骤及运行账号权限。' if 'command.upgrade' in startup else
        '核验迁移执行与运行账号权限。', 'scripts/container_start.py')
    for ident, detail in (
        ('cloud-account', '需确认云点播开通、商业DRM资格及FairPlay证书条件；不在报告中收集密钥。'),
        ('cloud-access', '需验证直传、处理完成状态、授权播放和退款后授权失效窗口，失败不得回退明文。'),
        ('device-matrix', '需实测电脑、安卓浏览器和iPhone Safari的DRM播放、跳播及弱网。'),
        ('host-and-domain', '需确定正式主体、域名与服务器；部署、HTTPS及适用备案事项尚待完成。'),
        ('restore-and-alerts', '需在隔离网站栈验证恢复后登录/订单/播放，并落实异机备份与告警。'),
        ('production-data', '需确认正式数据库不混入测试账号、订单和素材；不自动清除现有数据。'),
        ('release-artifact', '需确认实际部署代码、镜像和配置与候选版本相符；GitHub更新不代表WSL已更新。'),
    ):
        add(ident, 'needs_validation', detail)
    return {'scope': 'source-only', 'ready_for_production': False,
            'note': '静态报告不连接云服务或部署主机，不代替正式上线验收。',
            'source_sha256': identities, 'checks': checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    result = report(ROOT)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print('正式上线：尚未就绪（仅源码检查）')
        for check in result['checks']:
            print('[%s] %s：%s' % (check['status'], check['id'], check['detail']))
        print(result['note'])
    return 2  # Documented: pending release readiness, not an unexpected program failure.


if __name__ == '__main__':
    sys.exit(main())
