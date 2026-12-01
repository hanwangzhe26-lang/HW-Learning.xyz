"""Apply verified mobile loading and LAN preview changes without overwriting deployment secrets."""
import argparse
import ast
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
SPECS = [{'path': 'frontend/index.html', 'old': '4b2f1966635fe3fa69f86461cf2c7822668be0af', 'new': '0193ea5ddace0a0213680f117c719462a8225028'}, {'path': 'frontend/src/App.vue', 'old': '862e44979979e045e66aed2117776a5778a00a9a', 'new': '1eb744dbe3f22a0df132b1d7f6e0c59fd8aabd0a'}, {'path': 'frontend/src/main.ts', 'old': '91beb3fc2238cad31f6823275df683635765c0db', 'new': 'eb9328c4b58bbeb463e03c8d7a4eed531052bfa2'}, {'path': 'backend/app/environment.py', 'old': 'bfdc63780a06cf8919aa0d1fa31b2b7c2a876156', 'new': 'cafe2d22a0cfc9afff191595abeee29e55b1a251'}, {'path': 'backend/app/main.py', 'old': 'b188dd51d8a6bcc4a54823bfcd479ea485d63d3e', 'new': 'f35d634ea8d81c07512cd48724a65ccb8fbcf9b7'}, {'path': 'backend/app/protection.py', 'old': 'cdfa96b9234599405d3517eba6a528960d1a02d8', 'new': '6c82757b2653937a6826955b754e274ee5f9849e'}, {'path': 'backend/tests/test_public_preview.py', 'old': '8eaa3f7fc59b685e447d4529c6479ddc5398d825', 'new': 'eae952989ce8ebf7180181fca881326d8ab95c05', 'previous': '381b739e9657c7194bf95207222701fc1ba2dd6e'}, {'path': 'frontend/src/route-feedback.ts', 'old': None, 'new': 'f809d96a432b0fe10a7306a051388697c88d3d7e'}, {'path': 'frontend/public/boot-status.js', 'old': None, 'new': '1790454d492bd2a70e2a77c388b42b80db6217ad'}, {'path': 'frontend/tests/route-feedback.test.ts', 'old': None, 'new': 'bfba3e21a6dfbe020d1a73d93a452575cd0fec75'}, {'path': 'backend/tests/test_lan_launcher.py', 'old': None, 'new': 'a0425dbcde711857b06f76bf0559791004bc33b1'}, {'path': 'scripts/lan_preview.py', 'old': None, 'new': '532b5ed771669c67665a6ae6a45f04bd83782aa2'}, {'path': 'docs/MOBILE_LAN_UPDATE.md', 'old': None, 'new': '12f7c047263229b20c7555fd61efc1e495af1028', 'previous': 'f5eb3a2f9fa66327e710cb2e11ab0f17a771459c'}, {'path': 'scripts/bootstrap.py', 'old': '3df3598cc2e34f9cfc7e95b4a0ad9500aa655ef5', 'new': '0d14f2f40f40c62926e25df5f929ea52571983c7'}]

def digest(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def inspect_local():
    for item in SPECS:
        path=ROOT/item['path']
        actual=digest(path.read_bytes()) if path.exists() else None
        if actual not in (item['old'],item['new'],item.get('previous')):
            raise RuntimeError('发现其他本地改动，未覆盖：'+item['path'])

def download(item,ref):
    endpoint='repos/hanwangzhe26-lang/HW-Learning.xyz/contents/'+item['path']+'?ref='+ref
    for attempt in range(3):
        try:
            result=subprocess.run(['gh','api',endpoint],capture_output=True,text=True,timeout=60)
            if result.returncode==0:
                record=json.loads(result.stdout)
                if record.get('encoding')!='base64':raise RuntimeError('Unexpected download encoding')
                data=base64.b64decode(record['content'])
                if digest(data)!=item['new']:raise RuntimeError('Downloaded content checksum mismatch')
                if item['path'].endswith('.py'):ast.parse(data,filename=item['path'])
                return item,data
        except subprocess.TimeoutExpired:
            pass
        if attempt<2:time.sleep(2*(attempt+1))
    raise RuntimeError('下载失败，本次尚未写入应用文件：'+item['path'])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ref',required=True)
    parser.add_argument('--check-only',action='store_true')
    args=parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}',args.ref):raise RuntimeError('需要完整的40位提交编号')
    inspect_local()
    if args.check_only:
        print('所有应用文件均符合本次更新允许的基线；未修改文件。')
        return
    print('正在获取并核验应用文件；全部下载成功后才开始写入。',flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        fetched=list(pool.map(lambda item:download(item,args.ref),SPECS))
    inspect_local()
    for item,data in fetched:
        path=ROOT/item['path'];path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    print('应用文件已更新并核验，共'+str(len(fetched))+'个。')
    print('此前的启动器、隧道配置、Dockerfile、密码和数据卷均未修改。')
    print('请关闭旧 SSH 隧道，再运行 python3 scripts/lan_preview.py --build。')

if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,ValueError) as error:
        print(str(error),file=sys.stderr);sys.exit(1)
