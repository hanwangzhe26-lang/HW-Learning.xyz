import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

PATH = Path(__file__).resolve().parents[1] / 'ngrok_preview.py'
SPEC = importlib.util.spec_from_file_location('ngrok_preview_test', PATH)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class NgrokPreviewTests(unittest.TestCase):
    def test_exact_domain_and_https_origin(self):
        self.assertEqual(module.origin_for(module.DEFAULT_DOMAIN), 'https://' + module.DEFAULT_DOMAIN)
        self.assertEqual(module.origin_for('https://' + module.DEFAULT_DOMAIN + '/'), 'https://' + module.DEFAULT_DOMAIN)
        for domain in ('http://' + module.DEFAULT_DOMAIN, 'localhost', 'a.ngrok-free.dev.attacker.invalid',
                       'https://user:pass@a.ngrok-free.dev', 'a.ngrok-free.dev/path', 'a.ngrok-free.dev?x=1',
                       'a.ngrok-free.dev:8088', 'a.ngrok-free.dev#fragment'):
            with self.subTest(domain=domain), self.assertRaises(ValueError):
                module.origin_for(domain)

    def test_compose_uses_preview_origin_and_reuses_images_without_writing_secrets(self):
        config = {'PREVIEW_ADMIN_PASSWORD': "secret$' value"}
        with patch.object(module.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')) as run:
            module.compose(['up', '--no-build', '--pull', 'never', '-d', 'db', 'api', 'web'], config,
                           'https://' + module.DEFAULT_DOMAIN)
        args, kwargs = run.call_args
        override = json.loads(kwargs['input'])['services']['api']['environment']
        self.assertEqual(override['APP_ENV'], 'preview')
        self.assertEqual(override['HW_SEED_DEMO'], '0')
        self.assertEqual(override['APP_ORIGIN'], 'https://' + module.DEFAULT_DOMAIN)
        self.assertEqual(kwargs['env']['PREVIEW_ADMIN_PASSWORD'], config['PREVIEW_ADMIN_PASSWORD'])
        self.assertNotIn(config['PREVIEW_ADMIN_PASSWORD'], args[0])
        self.assertNotIn('--build', args[0])

    def test_agent_api_is_disabled_without_storing_credentials_or_overwriting_custom_config(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(module, 'ROOT', Path(folder)):
            path = module.prepare_agent_config()
            self.assertEqual(json.loads(path.read_text()), {'version': '3', 'agent': {'web_addr': False}})
            self.assertNotIn('authtoken', path.read_text())
            self.assertEqual(module.prepare_agent_config(), path)
            path.write_text('{"version":"3","agent":{"web_addr":"0.0.0.0:4040"}}')
            with self.assertRaises(RuntimeError):
                module.prepare_agent_config()
            self.assertIn('0.0.0.0:4040', path.read_text())

    def test_docker_error_redacts_token(self):
        result = subprocess.CompletedProcess([], 1, '', 'failed with secret-token')
        with patch.object(module.subprocess, 'run', return_value=result):
            with self.assertRaises(RuntimeError) as error:
                module.docker(['run'], ['secret-token'])
        self.assertNotIn('secret-token', str(error.exception))
        self.assertIn('[已隐藏]', str(error.exception))

    def test_unrelated_container_is_not_removed(self):
        result = subprocess.CompletedProcess([], 0, '{}', '')
        with patch.object(module.subprocess, 'run', return_value=result) as run:
            with self.assertRaises(RuntimeError):
                module.remove_tunnel()
        self.assertEqual(run.call_count, 1)

    def test_health_check_requires_expected_environment(self):
        data = json.dumps({'status': 'ok', 'database': 'postgresql', 'environment': 'lan'}).encode()
        with patch.object(module, 'fetch', return_value=('application/json', data)):
            with self.assertRaises(RuntimeError):
                module.verify_health(object(), 'https://a.ngrok-free.dev')

    def public_responses(self):
        health=json.dumps({'status':'ok','database':'postgresql','environment':'preview'}).encode()
        release=json.dumps({'commit':'a'*40,'apps':{'student':'/','admin':'/admin/'}}).encode()
        return [('application/json',health),('application/json',release),
                ('text/html',b'<script type="module" src="/assets/index-user.js"></script>'),
                ('application/javascript',b'user app'),
                ('text/html',b'<script type="module" src="/admin/assets/index-admin.js"></script>'),
                ('application/javascript',b'admin app')]

    def test_success_requires_both_real_applications_not_interstitials(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(module,'ROOT',Path(folder)):
            for index in (3,5):
                responses=self.public_responses();responses[index]=('text/html',b'Visit Site')
                with patch.object(module,'fetch',side_effect=responses):
                    with self.assertRaisesRegex(RuntimeError,'应用脚本'):module.verify_public(object(),'https://a.ngrok-free.dev')
            with patch.object(module,'fetch',side_effect=self.public_responses()) as fetch:
                module.verify_public(object(),'https://a.ngrok-free.dev');self.assertEqual(fetch.call_count,6)

    def test_health_only_or_wrong_admin_base_is_not_success(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(module,'ROOT',Path(folder)):
            responses=self.public_responses();responses[4]=responses[2]
            with patch.object(module,'fetch',side_effect=responses):
                with self.assertRaisesRegex(RuntimeError,'管理端.*应用入口'):module.verify_public(object(),'https://a.ngrok-free.dev')
            responses=self.public_responses();responses[1]=('text/html',b'old app')
            with patch.object(module,'fetch',side_effect=responses):
                with self.assertRaisesRegex(RuntimeError,'旧镜像'):module.verify_public(object(),'https://a.ngrok-free.dev')

    def test_mismatched_public_commit_is_not_reported_as_updated(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(module,'ROOT',Path(folder)):
            (Path(folder)/'.env.sync-release.json').write_text(json.dumps({'commit':'b'*40}))
            with patch.object(module,'fetch',side_effect=self.public_responses()):
                with self.assertRaisesRegex(RuntimeError,'版本.*不一致'):module.verify_public(object(),'https://a.ngrok-free.dev')

    def exercise_main(self, agent_running):
        token = 'private-authtoken-fixture'
        calls = []
        def fake_docker(args, secrets=(), env=None):
            calls.append((args, env))
            if args[0] == 'inspect':
                return 'true' if agent_running else 'false'
            if args[0] == 'logs':
                return 'authentication: ' + token
            return 'ok'
        with tempfile.TemporaryDirectory() as folder:
            out = io.StringIO()
            with contextlib.ExitStack() as stack:
                stack.enter_context(patch.object(module, 'ROOT', Path(folder)))
                stack.enter_context(patch.object(module.sys, 'argv', ['ngrok_preview.py']))
                stack.enter_context(patch.object(module, 'load_configuration', return_value={'PREVIEW_ADMIN_PASSWORD': 'admin-secret'}))
                stack.enter_context(patch.object(module, 'owned_container', return_value=False))
                removed = stack.enter_context(patch.object(module, 'remove_tunnel'))
                stack.enter_context(patch.object(module, 'docker', side_effect=fake_docker))
                stack.enter_context(patch.object(module.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')))
                stack.enter_context(patch.object(module.getpass, 'getpass', return_value=token))
                stack.enter_context(patch.object(module, 'compose'))
                stack.enter_context(patch.object(module, 'verify_health'))
                public = stack.enter_context(patch.object(module, 'verify_public'))
                stack.enter_context(contextlib.redirect_stdout(out))
                if agent_running:
                    module.main()
                    self.assertEqual(public.call_count, 1)
                    self.assertEqual(removed.call_count, 1)  # replace old managed tunnel only
                else:
                    with self.assertRaisesRegex(RuntimeError, '进程已退出'):
                        module.main()
                    self.assertEqual(removed.call_count, 2)  # cleanup failed new tunnel
                    self.assertEqual(public.call_count, 0)
            self.assertNotIn(token, out.getvalue())
            self.assertEqual('公网首页、接口和入口脚本检查通过' in out.getvalue(), agent_running)
            run, env = next((args, env) for args, env in calls if args[0] == 'run')
            self.assertNotIn(token, run)
            self.assertEqual(env['NGROK_AUTHTOKEN'], token)
            self.assertIn('--inspect=false', run)
            # Explicit Docker -e values override CLI proxy auto-injection.
            for key in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy','http_proxy_env','HTTP_PROXY_ENV'):
                self.assertIn(key+'=',run)

    def test_token_is_local_and_success_is_printed_after_verification(self):
        self.exercise_main(True)

    def test_agent_failure_redacts_logs_and_cleans_up_without_success(self):
        self.exercise_main(False)


if __name__ == '__main__':
    unittest.main()

class CompressedFetchTests(unittest.TestCase):
    def test_fetch_requests_and_decodes_gzip_for_large_frontend_entries(self):
        import gzip
        from unittest.mock import Mock
        response=io.BytesIO(gzip.compress(b'new app script'))
        response.status=200
        response.headers={'Content-Type':'application/javascript','Content-Encoding':'gzip'}
        opener=Mock();opener.open.return_value=response
        self.assertEqual(module.fetch(opener,'https://a.ngrok-free.dev/assets/app.js'),('application/javascript',b'new app script'))
        self.assertEqual(opener.open.call_args.args[0].get_header('Accept-encoding'),'gzip')

    def test_decompression_is_bounded(self):
        import gzip
        from unittest.mock import Mock
        response=io.BytesIO(gzip.compress(b'x'*(4*1024*1024+1)))
        response.status=200
        response.headers={'Content-Encoding':'gzip'}
        opener=Mock();opener.open.return_value=response
        with self.assertRaisesRegex(RuntimeError,'解压'):module.fetch(opener,'https://a.ngrok-free.dev/assets/app.js')
