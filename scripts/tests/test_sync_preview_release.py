import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('sync_release', Path(__file__).parents[1] / 'sync_preview_release.py')
sync = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync)


class SyncReleaseTests(unittest.TestCase):
    def test_only_deployment_files_are_copied_and_original_application_is_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, destination = root / 'original', root / 'release'
            source.mkdir();destination.mkdir()
            for name in ('compose.preview.yaml', '.dockerignore', '.env.preview.json', '.env'):
                (source / name).write_text('local-' + name)
            (source / 'infra').mkdir();(source / 'infra/nginx.conf').write_text('local-proxy')
            (source / 'infra/Dockerfile.web').write_text('old-single-app')
            (source / 'infra/Dockerfile.api').write_text('local-api-network-fix')
            (destination / 'infra').mkdir()
            (destination / 'infra/nginx.conf').write_text('reviewed-dual-routing')
            (destination / 'infra/Dockerfile.web').write_text('reviewed-dual-build')
            (destination / '.dockerignore').write_text('reviewed-ignore')
            (source / 'Student.vue').write_text('custom-original-page')
            (destination / 'Student.vue').write_text('reviewed-fixed-page')
            sync.copy_deployment(source, destination)
            self.assertEqual((source / 'Student.vue').read_text(), 'custom-original-page')
            self.assertEqual((destination / 'Student.vue').read_text(), 'reviewed-fixed-page')
            self.assertEqual((destination / 'infra/nginx.conf').read_text(), 'reviewed-dual-routing')
            self.assertEqual((destination / 'infra/Dockerfile.web').read_text(), 'reviewed-dual-build')
            self.assertEqual((destination / 'infra/Dockerfile.api').read_text(), 'local-api-network-fix')
            self.assertEqual((destination / '.dockerignore').read_text(), 'reviewed-ignore')
            self.assertEqual((destination / '.env.preview.json').stat().st_mode & 0o777, 0o600)

    def test_symlink_config_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'old';destination=root/'new'
            source.mkdir();destination.mkdir()
            (source/'compose.preview.yaml').symlink_to(root/'external')
            (root/'external').write_text('external')
            with self.assertRaises(RuntimeError):sync.copy_deployment(source,destination)
            self.assertEqual((root/'external').read_text(),'external')

    def test_duplicate_containers_are_refused(self):
        one={'Config':{'Labels':{'com.docker.compose.service':'api'}}}
        with patch.object(sync,'run',side_effect=[b'one two',json.dumps([one,one]).encode()]):
            with self.assertRaises(RuntimeError):sync.find_stack()

    def test_incomplete_stack_is_refused(self):
        with patch.object(sync,'run',side_effect=[b'one',b'[]']):
            with self.assertRaises(RuntimeError):sync.find_stack()

    def test_failed_command_does_not_echo_credentials(self):
        result=type('Result',(),{'returncode':1,'stdout':b'private-token','stderr':b'private-token'})()
        with patch.object(sync.subprocess,'run',return_value=result):
            with self.assertRaises(RuntimeError) as caught:sync.run(['docker','inspect'])
        self.assertNotIn('private-token',str(caught.exception))

    def test_failed_backup_does_not_create_checkout_or_build_images(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'scripts').mkdir()
            (root/'.env.preview.json').write_text('{}')
            (root/'scripts/checkpoint_preview.py').write_bytes(b'backup-code')
            db={'Id':'db-id','Image':'db-image','State':{'Running':True}}
            stack={'db':db,'api':db,'web':db}
            calls=[]
            def call(args,cwd=root):
                calls.append(args)
                if args[:2]==['git','rev-parse']: return b'a'*40
                return b'backup-code' if args[:2]==['git','show'] else b''
            results=[type('Result',(),{'returncode':0})(),type('Result',(),{'returncode':1})()]
            with patch.object(sync,'ROOT',root),patch.object(sync,'find_stack',return_value=stack),patch.object(sync,'run',side_effect=call),patch.object(sync.subprocess,'run',side_effect=results),patch('sys.argv',['sync_preview_release.py']):
                with self.assertRaises(RuntimeError):sync.main()
            self.assertFalse(any('worktree' in args for args in calls))
            self.assertFalse(any('build' in args for args in calls))


if __name__=='__main__':unittest.main()

class PublicAssetPermissionsTests(unittest.TestCase):
    def test_restricted_public_assets_become_readable_but_secrets_stay_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            brand=root/'frontend/user-web/public/brand';brand.mkdir(parents=True)
            (root/'frontend/admin-web/public').mkdir(parents=True)
            logo=brand/'logo.jpg';logo.write_bytes(b'original-image-bytes')
            secret=root/'.env.preview.json';secret.write_text('private');secret.chmod(0o600)
            for p in [root/'frontend/user-web/public',brand]:p.chmod(0o700)
            logo.chmod(0o600)
            sync.prepare_public_assets(root)
            self.assertEqual(brand.stat().st_mode&0o777,0o755)
            self.assertEqual(logo.stat().st_mode&0o777,0o644)
            self.assertEqual(logo.read_bytes(),b'original-image-bytes')
            self.assertEqual(secret.stat().st_mode&0o777,0o600)

    def test_public_symlink_is_rejected_before_permission_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);public=root/'frontend/user-web/public';public.mkdir(parents=True)
            (root/'frontend/admin-web/public').mkdir(parents=True)
            outside=root/'secret';outside.write_text('private');outside.chmod(0o600)
            (public/'link').symlink_to(outside)
            with self.assertRaises(RuntimeError):sync.prepare_public_assets(root)
            self.assertEqual(outside.stat().st_mode&0o777,0o600)

class ResolveReleaseTests(unittest.TestCase):
    def test_default_follows_fetched_main_and_records_an_immutable_sha(self):
        self.assertEqual(sync.DEFAULT_REF,'origin/main')
        with patch.object(sync,'run',return_value=b'a'*40+b'\n') as run:
            self.assertEqual(sync.resolve_target('origin/main'),'a'*40)
        self.assertIn('--end-of-options',run.call_args.args[0])
        self.assertEqual(run.call_args.args[0][-1],'origin/main^{commit}')
    def test_invalid_revision_stops_before_preparing_a_release(self):
        with patch.object(sync,'run',return_value=b'not-a-commit'):
            with self.assertRaises(RuntimeError):sync.resolve_target('origin/main')
