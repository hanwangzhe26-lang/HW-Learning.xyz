"""Start a temporary HTTPS preview on a personal computer. Python stdlib + Docker Desktop.
Local secrets are kept in ignored .env.preview.json; all data uses separate named Docker volumes.
"""
import argparse,getpass,json,os,re,secrets,shutil,subprocess,sys,time,threading,queue
from pathlib import Path
from urllib.request import urlopen,build_opener,ProxyHandler
from http.client import HTTPException
from urllib.error import URLError,HTTPError
root=Path(__file__).resolve().parents[1]
config_path=root/'.env.preview.json'


def write_config(path,config):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(config,f,ensure_ascii=False,indent=2)
    try:path.chmod(0o600)
    except OSError:pass  # Windows uses the user directory ACL.


def load_config(path):
    if not path.exists():return {}
    config=json.loads(path.read_text())
    if not isinstance(config,dict) or any(not isinstance(k,str) or not isinstance(v,str) or '\x00' in v for k,v in config.items()):raise ValueError('Invalid preview configuration')
    return config


def prepare_config(config,username=None,password=None):
    result=dict(config)
    if not result:
        if not username or not re.fullmatch(r'[A-Za-z0-9_@.\-]{3,160}',username):raise ValueError('用户名需3—160位英文、数字或_@.-')
        if not password or len(password)<12 or len(password)>128:raise ValueError('密码需12—128位，不能使用正式平台密码')
        result={'PREVIEW_DB_PASSWORD':secrets.token_hex(24),'PREVIEW_CODE_HMAC_KEY':secrets.token_hex(32),'PREVIEW_ADMIN_USERNAME':username,'PREVIEW_ADMIN_PASSWORD':password}
    required=('PREVIEW_DB_PASSWORD','PREVIEW_CODE_HMAC_KEY','PREVIEW_ADMIN_USERNAME','PREVIEW_ADMIN_PASSWORD')
    if any(not result.get(k) for k in required):raise ValueError('Incomplete preview configuration; preserve the original file with its database volumes')
    result['APP_ORIGIN']='https://pending.invalid'
    return result


def public_url(line):
    match=re.search(r'https://[a-z0-9]+(?:-[a-z0-9]+)*\.trycloudflare\.com(?=[\s|"\']|$)',line)
    return match.group(0) if match else None


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--stop',action='store_true',help='Stop preview containers; retain database and video volumes');args=parser.parse_args()
    if not shutil.which('docker'):raise RuntimeError('请先安装并启动Docker Desktop（Linux可用Docker Engine + Compose v2）')
    check=subprocess.run(['docker','compose','version'],capture_output=True)
    if check.returncode:raise RuntimeError('Docker Compose v2不可用，请先启动Docker Desktop')
    compose=['docker','compose','--project-name','hw-learning-preview','-f',str(root/'compose.preview.yaml')]
    config=load_config(config_path)
    def child_env():
        # Environment substitution passes arbitrary password characters without dotenv quoting/interpolation.
        return {**os.environ,**config}
    def run(arguments,**kwargs):
        result=subprocess.run(compose+arguments,cwd=root,env=child_env(),**kwargs)
        if result.returncode:raise RuntimeError('Docker命令失败；请查看上方错误，未宣称预览发布成功')
        return result
    if args.stop:
        if not config_path.exists():raise RuntimeError('没有找到本机预览配置，无需停止')
        run(['--profile','tunnel','down']);print('预览已停止，测试数据库与视频卷保留。');return
    if not config:
        print('仅为公网演示设置独立管理员。请勿使用正式账号、客户信息或商业原片。')
        username=input('测试管理员用户名：').strip();password=getpass.getpass('测试管理员密码（至少12位，输入不显示）：')
        if password!=getpass.getpass('再次输入密码：'):raise RuntimeError('两次密码不一致')
        config=prepare_config({},username,password)
    else:config=prepare_config(config)
    write_config(config_path,config)
    local_opener=build_opener(ProxyHandler({}))
    tunnel=None;started=False
    try:
        started=True;run(['up','--build','-d','db','api','web'])
        local_ready=False;ready_deadline=time.monotonic()+180
        while time.monotonic()<ready_deadline:
            try:
                with local_opener.open('http://127.0.0.1:8088/api/v1/health',timeout=3) as response:health=json.load(response)
                if health.get('environment')=='preview' and health.get('database')=='postgresql':local_ready=True;break
            except (URLError,HTTPError,OSError,HTTPException,ValueError):pass
            time.sleep(1)
        if not local_ready:
            print('本机健康检查超时；以下为清理前的服务日志（已隐藏配置密钥）：',flush=True)
            for arguments in (['ps','--all'],['logs','--no-color','--tail','80','api','web','db']):
                diagnostic=subprocess.run(compose+arguments,cwd=root,env=child_env(),capture_output=True,text=True,errors='replace',timeout=20)
                detail=diagnostic.stdout+'\n'+diagnostic.stderr
                for name in ('PREVIEW_DB_PASSWORD','PREVIEW_CODE_HMAC_KEY','PREVIEW_ADMIN_PASSWORD'):
                    value=config.get(name)
                    if value:detail=detail.replace(value,'[REDACTED]')
                print(detail,flush=True)
            raise RuntimeError('本机服务未就绪，未启动公网隧道；请检查上方服务日志')
        tunnel=subprocess.Popen(compose+['--profile','tunnel','up','--no-deps','tunnel'],cwd=root,env=child_env(),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
        output=queue.Queue(maxsize=100)
        def relay():
            for line in tunnel.stdout:output.put(line)
            output.put(None)
        threading.Thread(target=relay,daemon=True).start()
        print('正在申请临时HTTPS地址；地址验证通过前不算发布成功。',flush=True)
        deadline=time.monotonic()+120;url=None
        while time.monotonic()<deadline:
            try:line=output.get(timeout=.5)
            except queue.Empty:continue
            if line is None:break
            candidate=public_url(line)
            if candidate:url=candidate;break
            if any(x in line.lower() for x in ('error','failed','denied','blocked')):print('隧道服务报告连接错误，正在等待最终结果。',flush=True)
        if not url:raise RuntimeError('未获得临时公网地址；可能是隧道或网络不可用。没有发布成功。')
        config['APP_ORIGIN']=url;write_config(config_path,config)
        run(['up','-d','--no-deps','api'])
        verified=False;deadline=time.monotonic()+90
        while time.monotonic()<deadline and tunnel.poll() is None:
            try:
                with urlopen(url+'/api/v1/health',timeout=5) as response:health=json.load(response)
                if health.get('environment')=='preview' and health.get('database')=='postgresql':verified=True;break
            except (URLError,HTTPError,OSError,HTTPException,ValueError):pass
            time.sleep(1)
        if not verified:raise RuntimeError('公网健康检查未通过，不把生成地址当作发布成功。')
        print('\n临时公网预览已通过健康检查：'+url,flush=True)
        print('后台：'+url+'/admin\n请使用刚才设置的测试管理员。保持电脑和此窗口运行；Ctrl+C停止，数据库/视频卷保留。',flush=True)
        print('此检查不代表完整浏览器验收，请按docs/USER_VERIFICATION.md测试。',flush=True)
        while tunnel.poll() is None:
            try:output.get(timeout=.5)
            except queue.Empty:pass
        raise RuntimeError('隧道已停止；公网地址不再可用')
    finally:
        if tunnel is not None and tunnel.poll() is None:
            tunnel.terminate()
            try:tunnel.wait(timeout=8)
            except subprocess.TimeoutExpired:tunnel.kill();tunnel.wait()
        if started:
            result=subprocess.run(compose+['--profile','tunnel','down'],cwd=root,env=child_env())
            if result.returncode:print('自动停止失败，请运行：python scripts/public_preview.py --stop',file=sys.stderr)

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('\n临时预览已停止。')
    except Exception as error:print(str(error),file=sys.stderr);sys.exit(1)
