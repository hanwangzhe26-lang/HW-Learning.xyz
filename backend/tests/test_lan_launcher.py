import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest


def launcher():
    path=Path(__file__).resolve().parents[2]/'scripts/lan_preview.py'
    spec=importlib.util.spec_from_file_location('lan_preview_test',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_windows_address_detection_filters_public_and_virtual_addresses(monkeypatch):
    module=launcher()
    monkeypatch.setattr(module.shutil,'which',lambda _: 'powershell.exe')
    monkeypatch.setattr(module.subprocess,'run',lambda *a,**k:SimpleNamespace(returncode=0,stdout=json.dumps(['192.168.1.20','8.8.8.8','169.254.1.3','127.0.0.1'])))
    assert module.windows_hosts()==['192.168.1.20']


@pytest.mark.parametrize('host,port',[("192.168.1.20';exit 0;#",8089),('8.8.8.8',8089),('192.168.1.20',80)])
def test_windows_script_rejects_untrusted_endpoint_interpolation(host,port):
    with pytest.raises(ValueError):launcher().windows_script(host,port)


def test_compose_override_preserves_secrets_and_does_not_expose_container_ports(monkeypatch):
    module=launcher();calls=[]
    monkeypatch.setattr(module.subprocess,'run',lambda *a,**k:calls.append((a,k)) or SimpleNamespace(returncode=0))
    config={'PREVIEW_ADMIN_PASSWORD':" A$long'password\\ "}
    module.compose_run(['up','--no-build','--pull','never','-d','db','api','web'],config,'http://192.168.1.20:8089')
    args,kwargs=calls[0]
    override=json.loads(kwargs['input'])
    assert kwargs['env']['PREVIEW_ADMIN_PASSWORD']==config['PREVIEW_ADMIN_PASSWORD']
    assert config=={'PREVIEW_ADMIN_PASSWORD':" A$long'password\\ "}
    assert override['services']['api']['environment']['APP_ENV']=='lan'
    assert 'ports' not in override['services']['api']
    assert '--no-build' in args[0] and '--pull' in args[0]


def test_failed_windows_endpoint_check_keeps_cleanup_state_without_claiming_phone_success(monkeypatch,tmp_path,capsys):
    module=launcher();state=tmp_path/'state.json'
    monkeypatch.setattr(module,'STATE',state)
    monkeypatch.setattr(module,'load_configuration',lambda:{})
    monkeypatch.setattr(module,'windows_hosts',lambda:['192.168.1.20'])
    monkeypatch.setattr(module,'compose_run',lambda *a:None)
    monkeypatch.setattr(module,'healthy',lambda *a:True)
    monkeypatch.setattr(module,'configure_windows',lambda *a,**k:None)
    monkeypatch.setattr(module.subprocess,'run',lambda *a,**k:SimpleNamespace(returncode=1))
    monkeypatch.setattr(module.sys,'argv',['lan_preview.py'])
    with pytest.raises(RuntimeError,match='Windows 局域网入口检查失败'):module.main()
    assert json.loads(state.read_text())=={'host':'192.168.1.20','port':8089}
    assert '入口检查通过' not in capsys.readouterr().out
