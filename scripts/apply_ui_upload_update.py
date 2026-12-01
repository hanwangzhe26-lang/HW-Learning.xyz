"""Apply one verified application revision without overwriting local deployment setup."""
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
SPECS=json.loads("[{\"path\": \"README.md\", \"old\": \"4f8f315005c64ceffde920b999c448a162ca94dc\", \"previous\": \"5d238ff8b6ebec87d1f1fe1fbe2d15155e9f9c56\", \"new\": \"5d238ff8b6ebec87d1f1fe1fbe2d15155e9f9c56\"}, {\"path\": \"docs/UI_UPLOAD_UPDATE.md\", \"old\": null, \"previous\": \"4b52712f0f70f1299a21b3a9be50e7b76c31bc45\", \"new\": \"9650d910a309fed28bb25caa310827c63c9ee60a\"}, {\"path\": \"frontend/src/Student.vue\", \"old\": \"2a78ee022be63a4aadd331bb96eec9285ce25595\", \"previous\": \"324f5596c827291e25c0cdf5b149f669102205bc\", \"new\": \"b8075728548a5255adbdbbb6ca47e101dc93b95f\"}, {\"path\": \"frontend/src/refinements.css\", \"old\": \"9caf6c11041942f743361538f3fd54893401317a\", \"previous\": \"40d6c987a08522f4560c61cc9efa3527477552b1\", \"new\": \"87de3da86c1f5efb3a8d6c63bd4c4c991225ad1f\"}, {\"path\": \"frontend/src/main.ts\", \"old\": \"1dd90470c90aac48b41624f77f8152ccc5503a07\", \"previous\": \"91beb3fc2238cad31f6823275df683635765c0db\", \"new\": \"91beb3fc2238cad31f6823275df683635765c0db\"}, {\"path\": \"frontend/src/api.ts\", \"old\": \"c8c02ccdd02a91a11cdc70234c73c973e18e2c79\", \"previous\": \"e31b12f81f965ad03fb25272f83ba165d102ecf4\", \"new\": \"e31b12f81f965ad03fb25272f83ba165d102ecf4\"}, {\"path\": \"frontend/src/Admin.vue\", \"old\": \"7ce04f642c05c1a79e55812e6ea4c3620a42c7a9\", \"previous\": \"d0490b705a0cf9ea23d40eceb583e6bdf5ac9457\", \"new\": \"cf6a3386513c9e060afa7d1a097e3ceca22b18fe\"}, {\"path\": \"frontend/src/upload.ts\", \"old\": null, \"previous\": \"824b3ec5a13401ac8475555ab012c63b24bbcc1f\", \"new\": \"26458f5d589177c604c3dc6b26996fad38d81f8b\"}, {\"path\": \"frontend/tests/upload.test.ts\", \"old\": null, \"previous\": \"4ea59efc4a743acbd3ede70fc5e7e5ef2ba210da\", \"new\": \"8fe096e320bec4ecf18697f36c3c572ee899b0ee\"}, {\"path\": \"infra/nginx.conf\", \"old\": \"e0f35eefef0f8a993e256d443f4cf0287f8aa553\", \"previous\": \"2ec4d0439df9edf9e53036c214d25aec45776158\", \"new\": \"2ec4d0439df9edf9e53036c214d25aec45776158\"}, {\"path\": \"backend/app/main.py\", \"old\": \"fd016bc905d4df753a951553ae77da591ffd62b7\", \"previous\": \"b188dd51d8a6bcc4a54823bfcd479ea485d63d3e\", \"new\": \"b188dd51d8a6bcc4a54823bfcd479ea485d63d3e\"}, {\"path\": \"backend/app/protection.py\", \"old\": \"cf6061dece0724eda93248586ffa4e4e73ad4d5b\", \"previous\": \"cdfa96b9234599405d3517eba6a528960d1a02d8\", \"new\": \"cdfa96b9234599405d3517eba6a528960d1a02d8\"}, {\"path\": \"backend/app/chunk_uploads.py\", \"old\": null, \"previous\": \"a05bffd6c2dc0c4448d6b5d83f19ec6a1b630b79\", \"new\": \"a05bffd6c2dc0c4448d6b5d83f19ec6a1b630b79\"}, {\"path\": \"backend/tests/test_chunk_uploads.py\", \"old\": null, \"previous\": \"554a41cec79e06b8ad68eab04129b2ee45e0f1bc\", \"new\": \"554a41cec79e06b8ad68eab04129b2ee45e0f1bc\"}, {\"path\": \"frontend/src/course-screen.ts\", \"old\": null, \"previous\": null, \"new\": \"6f34d5a5275d70ac659947b340fedf212dda44af\"}, {\"path\": \"frontend/tests/course-screen.test.ts\", \"old\": null, \"previous\": null, \"new\": \"dfae40d8c0ca84534895d5c629aeb5972d3359d1\"}, {\"path\": \"frontend/src/style.css\", \"old\": \"c49bf2bd7e5e032beda7f1470c5f7251f812f94d\", \"previous\": null, \"new\": \"9b9a87b052381d79c3942882275f06c62800712b\"}, {\"path\": \"frontend/tests/admin-dialog.test.ts\", \"old\": null, \"previous\": null, \"new\": \"443ceea391dd9dc998fec154399e4ce29cb1c20a\"}]")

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
    print('请重新构建 api/web，再运行 public_preview.py --reuse-images。')

if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,ValueError) as error:
        print(str(error),file=sys.stderr);sys.exit(1)
