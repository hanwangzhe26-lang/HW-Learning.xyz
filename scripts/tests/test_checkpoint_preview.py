import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('checkpoint', Path(__file__).parents[1] / 'checkpoint_preview.py')
cp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cp)


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.root = self.base / 'project'
        self.root.mkdir()
        self.config = {'PREVIEW_DB_PASSWORD': 'not-a-real-password', 'PREVIEW_CODE_HMAC_KEY': 'not-a-real-key'}
        (self.root / '.env.preview.json').write_text(json.dumps(self.config))
        (self.root / 'local-launcher.py').write_text('local changes kept\n')
        self.records = {}
        for service in ('db', 'api', 'web'):
            env = {'POSTGRES_USER': 'hwpreview', 'POSTGRES_DB': 'hwpreview',
                   'POSTGRES_PASSWORD': self.config['PREVIEW_DB_PASSWORD']} if service == 'db' else {
                   'MEDIA_ROOT': '/data/private-media', 'APP_ENV': 'preview',
                   'CODE_HMAC_KEY': self.config['PREVIEW_CODE_HMAC_KEY']}
            self.records[service] = {'Id': service, 'Image': 'sha256:fake', 'State': {'Running': True},
                                    'Config': {'Env': [k + '=' + v for k, v in env.items()]}}
        self.calls = []
        self.fail_copy = False
        self.rows = {'users': [1, 'test-digest']}

    def fake_docker(self, *args, **kwargs):
        self.calls.append(args)
        if args[0] == 'cp':
            if self.fail_copy:
                raise cp.CheckpointError('copy failed')
            Path(args[-1], 'test.mp4').write_bytes(b'test media')
        if 'pg_dump' in args:
            kwargs['stdout'].write(b'not a real database dump')
        return b''

    def backup(self):
        with patch.object(cp, 'ROOT', self.root), patch.object(cp, 'identify', return_value=self.records), \
             patch.object(cp, 'docker', side_effect=self.fake_docker), \
             patch.object(cp, 'snapshot', return_value=self.rows), \
             patch.object(cp, 'media_records', return_value=[]), contextlib.redirect_stdout(io.StringIO()):
            cp.backup(self.base / 'backups')
        return next((self.base / 'backups').iterdir())

    def test_preserves_local_source_and_secrets_and_validates_manifest(self):
        folder = self.backup()
        self.assertEqual((folder / 'source/local-launcher.py').read_text(), 'local changes kept\n')
        self.assertEqual(json.loads((folder / 'source/.env.preview.json').read_text()), self.config)
        self.assertEqual(cp.verify(folder)['tables'], self.rows)
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        self.assertEqual((folder / 'source/.env.preview.json').stat().st_mode & 0o777, 0o600)

    def test_copy_failure_recovers_services_and_does_not_mark_complete(self):
        self.fail_copy = True
        with self.assertRaises(cp.CheckpointError):
            self.backup()
        self.assertIn(('start', 'api'), self.calls)
        self.assertIn(('start', 'web'), self.calls)
        self.assertFalse(list((self.base / 'backups').rglob('manifest.json')))

    def test_originally_stopped_service_stays_stopped(self):
        self.records['web']['State']['Running'] = False
        self.backup()
        self.assertNotIn(('start', 'web'), self.calls)
        self.assertIn(('start', 'api'), self.calls)

    def test_secrets_mismatch_refuses_before_stop(self):
        self.records['api']['Config']['Env'][-1] = 'CODE_HMAC_KEY=different'
        with self.assertRaises(cp.CheckpointError):
            self.backup()
        self.assertEqual(self.calls, [])

    def test_tampering_and_extra_files_fail_verification(self):
        folder = self.backup()
        (folder / 'extra').write_text('unlisted')
        with self.assertRaises(cp.CheckpointError):
            cp.verify(folder)
        (folder / 'extra').unlink()
        (folder / 'database.dump').write_bytes(b'changed')
        with self.assertRaises(cp.CheckpointError):
            cp.verify(folder)

    def test_path_traversal_and_media_hash_failure_are_rejected(self):
        with self.assertRaises(cp.CheckpointError):
            cp.safe_child(self.base, '../outside')
        with self.assertRaises(cp.CheckpointError):
            cp.check_media(self.base, [{'key': 'missing.mp4', 'sha256': 'wrong'}])

    def test_source_excludes_generated_and_data_but_keeps_local_overrides(self):
        for name in ('data', 'node_modules', '.git'):
            (self.root / name).mkdir()
            (self.root / name / 'excluded').write_text('x')
        folder = self.backup()
        for name in ('data', 'node_modules', '.git'):
            self.assertFalse((folder / 'source' / name).exists())

    def test_backup_inside_repository_is_refused(self):
        with patch.object(cp, 'ROOT', self.root), self.assertRaises(cp.CheckpointError):
            cp.backup(self.root / 'backups')

    def test_restore_mismatch_cleans_only_new_isolated_container(self):
        folder = self.backup()
        self.calls = []
        with patch.object(cp, 'docker', side_effect=self.fake_docker), \
             patch.object(cp, 'snapshot', return_value={'changed': [2, 'different']}), \
             patch.object(cp.subprocess, 'run', return_value=type('Result', (), {'returncode': 0})()), \
             self.assertRaises(cp.CheckpointError):
            cp.drill(folder)
        run = next(c for c in self.calls if c[0] == 'run')
        self.assertIn('none', run)
        self.assertNotIn('-p', run)
        rm = next(c for c in self.calls if c[0] == 'rm')
        self.assertTrue(rm[-1].startswith('hw-checkpoint-drill-'))
        self.assertFalse(any('hw-learning-preview' in str(c) for c in self.calls))

    def test_private_runtime_config_is_not_printed(self):
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            self.backup()
        self.assertNotIn(self.config['PREVIEW_DB_PASSWORD'], capture.getvalue())
        self.assertNotIn(self.config['PREVIEW_CODE_HMAC_KEY'], capture.getvalue())


if __name__ == '__main__':
    unittest.main()
