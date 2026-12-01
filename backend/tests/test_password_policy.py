import importlib.util
from pathlib import Path
import pytest
from pydantic import ValidationError
from app.schemas import Credentials, PasswordChange


@pytest.mark.parametrize('length,allowed',[(5,False),(6,True),(128,True),(129,False)])
@pytest.mark.parametrize('model',[Credentials,PasswordChange])
def test_password_length_boundaries(model,length,allowed):
    payload=({'username':'student','password':'x'*length} if model is Credentials
             else {'old_password':'existing','new_password':'x'*length})
    if allowed:assert model(**payload)
    else:
        with pytest.raises(ValidationError):model(**payload)


def test_preview_admin_password_uses_same_length_boundaries():
    path=Path(__file__).resolve().parents[2]/'scripts/public_preview.py'
    spec=importlib.util.spec_from_file_location('password_preview_test',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    for length in (6,128):
        assert module.prepare_config({},'student','x'*length)['PREVIEW_ADMIN_PASSWORD']=='x'*length
    for length in (5,129):
        with pytest.raises(ValueError):module.prepare_config({},'student','x'*length)


@pytest.mark.asyncio
async def test_six_character_password_registration_change_and_login():
    from tests.test_workflow import Client,unique
    client=Client();username='six_'+unique()
    bad=await client.call('POST','/auth/register',{'username':username,'password':'abc12'})
    assert bad.status_code==422
    credentials={'username':username,'password':'abc123'}
    assert (await client.call('POST','/auth/register',credentials)).status_code==201
    assert (await client.call('POST','/auth/login',credentials)).status_code==200
    assert (await client.call('POST','/auth/password/change',{'old_password':'abc123','new_password':'abc12'})).status_code==422
    assert (await client.call('POST','/auth/password/change',{'old_password':'abc123','new_password':'xyz789'})).status_code==200
    assert (await client.call('GET','/auth/me')).status_code==401
    assert (await client.call('POST','/auth/login',credentials)).status_code==401
    assert (await client.call('POST','/auth/login',{'username':username,'password':'xyz789'})).status_code==200
