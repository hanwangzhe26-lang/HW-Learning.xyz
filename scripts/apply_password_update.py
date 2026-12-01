"""Apply the six-character password policy while preserving local launcher changes."""
import ast
import argparse
import importlib.util
import json
import hashlib
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
SPECS=[{'path': 'backend/app/schemas.py', 'old': 'fe90f3fdeb267e748f41f4dc81472eeaeb1edeb3', 'new': '007ebfddbcf41fbe7d1cffec14e8b7c0eabaadb5', 'changes': [('password: str=Field(min_length=10,max_length=128)', 'password: str=Field(min_length=6,max_length=128)', 2)]}, {'path': 'frontend/src/Student.vue', 'old': 'b8075728548a5255adbdbbb6ca47e101dc93b95f', 'new': 'b932de0d84dbcc5f746ff0afabc667e8100eec83', 'changes': [('type="password" minlength="10"', 'type="password" minlength="6"', 2), ('至少 10 位字符', '至少 6 位字符', 2)]}, {'path': 'scripts/bootstrap.py', 'old': '0d14f2f40f40c62926e25df5f929ea52571983c7', 'new': '7df3484ab384bd6a5309b70653eae4ea71451a32', 'changes': [('len(password)<12', 'not 6<=len(password)<=128', 1), ('(>=12 chars)', '(6-128 chars)', 1)]}]

def digest(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def plan(root):
    updates=[]
    for item in SPECS:
        path=root/item['path'];data=path.read_bytes();actual=digest(data)
        if actual==item['new']:continue
        if actual!=item['old']:raise RuntimeError('发现其他本地改动，未覆盖：'+item['path'])
        source=data.decode()
        for old,new,count in item['changes']:
            if source.count(old)!=count:raise RuntimeError('替换边界不匹配，未写入：'+item['path'])
            source=source.replace(old,new)
        candidate=source.encode()
        if digest(candidate)!=item['new']:raise RuntimeError('更新校验失败，未写入：'+item['path'])
        if path.suffix=='.py':ast.parse(candidate,filename=str(path))
        updates.append((path,candidate))
    # This launcher has user-specific health/proxy/reuse-image edits. Patch only
    # the three password policy fragments; do not replace the entire file.
    path=root/'scripts/public_preview.py';source=path.read_text()
    for old,new in [('len(password)<12','len(password)<6'),('密码需12—128位','密码需6—128位'),('至少12位','至少6位')]:
        if source.count(old)==1 and source.count(new)==0:source=source.replace(old,new)
        elif source.count(old)==0 and source.count(new)==1:pass
        else:raise RuntimeError('公网启动器密码规则与预期不符，未写入任何文件')
    ast.parse(source,filename=str(path))
    if source.encode()!=path.read_bytes():updates.append((path,source.encode()))
    return updates

def restart_lan():
    spec=importlib.util.spec_from_file_location('password_lan_restart',ROOT/'scripts/lan_preview.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    state=json.loads((ROOT/'.env.lan-preview.json').read_text())
    host,port=state['host'],state['port']
    if not module.lan_address(host) or not isinstance(port,int) or not 1024<=port<=65535:
        raise RuntimeError('保存的局域网地址无效，未修改 Windows 转发')
    origin=f'http://{host}:{port}'
    config=module.load_configuration()
    module.compose_run(['build','api','web'],config,origin)
    module.compose_run(['up','--no-build','--pull','never','-d','db','api','web'],config,origin)
    if not module.healthy('http://127.0.0.1:8088',180):
        raise RuntimeError('文件已更新，但本机服务健康检查未通过，请发送输出')
    print('本机服务健康检查通过，继续使用原局域网地址：'+origin)
    print('后台：'+origin+'/admin；手机请刷新页面。')
    print('原有 Windows 转发规则未修改。')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--restart-lan',action='store_true')
    args=parser.parse_args()
    if args.restart_lan and not (ROOT/'.env.lan-preview.json').exists():
        raise RuntimeError('未找到正在使用的局域网预览配置，请先启动局域网预览')
    updates=plan(ROOT)
    # Validate every file before writing any file.
    for path,data in updates:path.write_bytes(data)
    print('密码长度已统一为6—128位；已有账号、密码和数据未修改。')
    print('公网启动器仅修改密码长度规则，保留其他本地修订。')
    if args.restart_lan:restart_lan()
    else:print('如已启动局域网预览，可加 --restart-lan 更新运行中的网站。')

if __name__=='__main__':
    try:main()
    except Exception as error:print(str(error),file=sys.stderr);sys.exit(1)
