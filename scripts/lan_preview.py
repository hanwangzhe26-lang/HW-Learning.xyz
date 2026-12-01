"""WSL LAN preview through a narrowly scoped Windows loopback port proxy.

Reuse the existing preview secrets, images and volumes. No public tunnel is used.
Windows UAC is required only for the port proxy and LocalSubnet firewall rule.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from app.environment import lan_address
STATE = ROOT / '.env.lan-preview.json'
CONFIG = ROOT / '.env.preview.json'


def windows_hosts():
    if not shutil.which('powershell.exe'):
        return []
    command = """[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;
Get-NetIPConfiguration | Where-Object { $_.NetAdapter.Status -eq 'Up' -and $_.NetAdapter.HardwareInterface } |
ForEach-Object { $_.IPv4Address.IPAddress } | ConvertTo-Json -Compress"""
    result = subprocess.run(['powershell.exe', '-NoProfile', '-Command', command],
                            capture_output=True, text=True, timeout=30)
    if result.returncode or not result.stdout.strip():
        return []
    values = json.loads(result.stdout.lstrip('\ufeff'))
    if isinstance(values, str):
        values = [values]
    return sorted({value for value in values if lan_address(value)})


def windows_script(host, port, stop=False):
    # Inputs are validated before interpolation; never interpolate credentials.
    if not lan_address(host) or not 1024 <= port <= 65535:
        raise ValueError('Invalid LAN endpoint')
    name = 'HWLearning-LAN-' + str(port)
    owner = f'HW Learning LAN preview {host}:{port} -> 127.0.0.1:8088'
    prefix = f"""$hostIP='{host}'; $port={port}; $name='{name}'; $owner='{owner}';
$registry='HKLM:\\SYSTEM\\CurrentControlSet\\Services\\PortProxy\\v4tov4\\tcp';
$entry="$hostIP/$port";
$rule=Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue;
$value=Get-ItemPropertyValue -Path $registry -Name $entry -ErrorAction SilentlyContinue;
if ($rule -and $rule.Description -ne $owner) {{ Write-Host 'Existing rule belongs to another endpoint. Stop the previous LAN preview first.'; exit 1 }};
"""
    if stop:
        return prefix + """
if ($value -and (-not $rule -or $value -ne '127.0.0.1/8088')) { Write-Host 'Unmanaged proxy found; nothing removed.'; exit 1 };
if ($value) { netsh interface portproxy delete v4tov4 listenaddress=$hostIP listenport=$port; if ($LASTEXITCODE -ne 0) { exit 1 } };
if ($rule) { try { Remove-NetFirewallRule -Name $name -ErrorAction Stop } catch { Write-Host $_.Exception.Message; exit 1 } };
exit 0;
"""
    return prefix + """
if ($value -and (-not $rule -or $value -ne '127.0.0.1/8088')) { Write-Host 'Port proxy already exists and is not managed by this preview.'; exit 1 };
try {
    $request=[System.Net.HttpWebRequest]::Create('http://127.0.0.1:8088/api/v1/health');
    $request.Proxy=$null; $request.Timeout=5000;
    $response=$request.GetResponse(); $response.Close();
} catch { Write-Host 'Windows cannot reach WSL at localhost:8088. No firewall change made.'; exit 1 };
$listener=Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue;
if ($listener -and -not ($rule -and $value)) { Write-Host 'Requested port is already in use.'; exit 1 };
try { Start-Service iphlpsvc -ErrorAction Stop } catch { Write-Host $_.Exception.Message; exit 1 };
netsh interface portproxy add v4tov4 listenaddress=$hostIP listenport=$port connectaddress=127.0.0.1 connectport=8088;
if ($LASTEXITCODE -ne 0) { exit 1 };
if (-not $rule) {
    try {
        New-NetFirewallRule -Name $name -DisplayName $name -Description $owner -Direction Inbound -Action Allow -Protocol TCP -LocalAddress $hostIP -LocalPort $port -RemoteAddress LocalSubnet -Profile Any -ErrorAction Stop | Out-Null;
    } catch {
        netsh interface portproxy delete v4tov4 listenaddress=$hostIP listenport=$port;
        Write-Host $_.Exception.Message; exit 1;
    }
};
exit 0;
"""


def configure_windows(host, port, stop=False):
    if not shutil.which('powershell.exe'):
        raise RuntimeError('WSL cannot invoke powershell.exe; no Windows configuration was changed')
    payload = base64.b64encode(windows_script(host, port, stop).encode('utf-16-le')).decode()
    outer = ("try { $p=Start-Process powershell.exe -Verb RunAs -Wait -PassThru -ErrorAction Stop "
             "-ArgumentList @('-NoProfile','-EncodedCommand','" + payload + "'); exit $p.ExitCode "
             "} catch { Write-Host 'Windows administrator elevation failed or was cancelled.'; exit 1 }")
    result = subprocess.run(['powershell.exe', '-NoProfile', '-Command', outer])
    if result.returncode:
        raise RuntimeError('Windows port forwarding was not completed; keep the output for diagnosis')


def load_configuration():
    value = json.loads(CONFIG.read_text())
    required = ('PREVIEW_DB_PASSWORD', 'PREVIEW_CODE_HMAC_KEY',
                'PREVIEW_ADMIN_USERNAME', 'PREVIEW_ADMIN_PASSWORD')
    if not isinstance(value, dict) or any(not isinstance(value.get(key), str) or not value[key] for key in required):
        raise ValueError('Existing preview configuration is incomplete; no passwords were changed')
    return value


def compose_command():
    return ['docker', 'compose', '--project-name', 'hw-learning-preview',
            '-f', str(ROOT / 'compose.preview.yaml'), '-f', '-']


def compose_run(arguments, config, origin):
    override = json.dumps({'services': {'api': {'environment': {
        'APP_ENV': 'lan', 'APP_ORIGIN': origin, 'PREVIEW_TEST_MEDIA_ONLY': '1'}}}})
    result = subprocess.run(compose_command() + arguments, cwd=ROOT,
                            input=override, text=True,
                            env={**os.environ, **config, 'APP_ORIGIN': origin})
    if result.returncode:
        raise RuntimeError('Docker command failed; no successful launch is claimed')


def healthy(url, seconds):
    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with opener.open(url + '/api/v1/health', timeout=3) as response:
                health = json.load(response)
            if health.get('environment') == 'lan' and health.get('database') == 'postgresql' and health.get('status') == 'ok':
                return True
        except Exception:
            pass
        time.sleep(1)
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', help='Windows Wi-Fi/Ethernet RFC1918 IPv4 address')
    parser.add_argument('--port', type=int, default=8089)
    parser.add_argument('--build', action='store_true', help='Rebuild API and web before starting')
    parser.add_argument('--stop', action='store_true', help='Remove this LAN forwarding and stop containers; retain data')
    args = parser.parse_args()
    config = load_configuration()
    previous = json.loads(STATE.read_text()) if STATE.exists() else None
    if args.stop:
        if not previous:
            raise RuntimeError('No saved LAN preview endpoint; nothing changed')
        host, port = previous['host'], previous['port']
        configure_windows(host, port, stop=True)
        compose_run(['--profile', 'tunnel', 'down'], config, f'http://{host}:{port}')
        STATE.unlink()
        print('局域网入口已删除，容器已停止，数据库和视频卷保留。')
        return
    hosts = windows_hosts()
    host = args.host
    if not host:
        if len(hosts) == 1:
            host = hosts[0]
        else:
            print('检测到的 Windows 局域网地址：' + (', '.join(hosts) or '未能自动检测'))
            host = input('输入电脑 Wi-Fi/以太网的 IPv4 地址：').strip()
    if not lan_address(host) or not 1024 <= args.port <= 65535:
        raise ValueError('需要 RFC1918 私有 IPv4 地址和 1024—65535 端口')
    if hosts and host not in hosts:
        raise ValueError('所选地址不属于检测到的 Windows 实体网卡')
    endpoint = {'host': host, 'port': args.port}
    if previous and previous != endpoint:
        raise RuntimeError('已有其他局域网入口，请先运行 --stop 删除旧入口')
    origin = f'http://{host}:{args.port}'
    print('局域网测试地址：' + origin, flush=True)
    if args.build:
        compose_run(['build', 'api', 'web'], config, origin)
    compose_run(['--profile', 'tunnel', 'stop', 'tunnel'], config, origin)
    compose_run(['up', '--no-build', '--pull', 'never', '-d', 'db', 'api', 'web'], config, origin)
    if not healthy('http://127.0.0.1:8088', 180):
        raise RuntimeError('WSL 服务健康检查未通过；容器保留，请发送输出')
    print('即将弹出 Windows 管理员提示，用于添加仅允许本地子网访问的转发规则。', flush=True)
    STATE.write_text(json.dumps(endpoint))
    STATE.chmod(0o600)
    configure_windows(host, args.port)
    # Verify from Windows; this still does not prove phone/Wi-Fi client reachability.
    check = ("for ($i=0; $i -lt 10; $i++) { try { $r=[System.Net.HttpWebRequest]::Create('" + origin + "/api/v1/health'); "
             "$r.Proxy=$null; $r.Timeout=2000; $s=$r.GetResponse(); $s.Close(); exit 0 "
             "} catch { Start-Sleep -Seconds 1 } }; Write-Host 'Windows LAN endpoint check failed.'; exit 1")
    result = subprocess.run(['powershell.exe', '-NoProfile', '-Command', check])
    if result.returncode:
        raise RuntimeError('本机服务正常，但 Windows 局域网入口检查失败；请发送输出，可用 --stop 撤销规则')
    print('\nWindows 局域网入口检查通过：' + origin)
    print('后台：' + origin + '/admin')
    print('手机和电脑连接同一 Wi-Fi，再用手机打开此地址。沿用原测试管理员。')
    print('无需 SSH 隧道；可以关闭此终端，电脑和 Docker 需要保持运行。')
    print('这不是手机端验收通过；访客 Wi-Fi/客户端隔离仍可能阻止手机访问。')
    print('停止并删除转发规则：python3 scripts/lan_preview.py --stop')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\n已中断；可运行 python3 scripts/lan_preview.py --stop 撤销已保存的入口。')
        sys.exit(1)
    except Exception as error:
        # Do not echo configuration values or arbitrary subprocess output containing secrets.
        print(str(error) if isinstance(error, (RuntimeError, ValueError)) else type(error).__name__, file=sys.stderr)
        sys.exit(1)
