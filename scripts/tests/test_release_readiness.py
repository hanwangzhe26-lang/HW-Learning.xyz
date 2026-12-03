import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('release_readiness', Path(__file__).parents[1] / 'release_readiness.py')
rr = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rr)


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        samples = {
            'backend/app/main.py': 'provider = LocalPrivateVideoProvider(MEDIA)',
            'backend/app/adapters.py': 'class TencentVodProvider:\n def go(self):\n  raise NotConfigured("pending")',
            'backend/app/environment.py': 'raise RuntimeError("Formal deployment is disabled")',
            'infra/nginx.conf': "media-src 'self'; connect-src 'self';",
            'scripts/container_start.py': "command.upgrade(config, 'head')",
        }
        for name, source in samples.items():
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(source)

    def test_current_blockers_are_reported(self):
        result = rr.report(self.root)
        checks = {c['id']: c['status'] for c in result['checks']}
        for ident in ('video-provider', 'tencent-adapter', 'production-mode', 'cloud-player-csp'):
            self.assertEqual(checks[ident], 'blocked')
        self.assertFalse(result['ready_for_production'])

    def test_removing_known_blockers_never_claims_release_ready(self):
        for name in rr.FILES:
            (self.root / name).write_text('')
        result = rr.report(self.root)
        self.assertFalse(result['ready_for_production'])
        self.assertTrue(any(c['id'] == 'device-matrix' for c in result['checks']))
        self.assertEqual(next(c['status'] for c in result['checks'] if c['id'] == 'tencent-adapter'), 'blocked')

    def test_malformed_or_missing_source_blocks_instead_of_passing(self):
        (self.root / 'backend/app/main.py').write_text('if :')
        (self.root / 'backend/app/environment.py').unlink()
        result = rr.report(self.root)
        self.assertTrue(any(c['id'].startswith('syntax:') for c in result['checks']))
        self.assertTrue(any(c['id'].startswith('source:') for c in result['checks']))

    def test_report_does_not_read_or_echo_private_configuration(self):
        (self.root / '.env').write_text('SECRET=private-test-marker')
        result = rr.report(self.root)
        serialized = json.dumps(result)
        self.assertNotIn('private-test-marker', serialized)
        self.assertEqual(len(result['source_sha256']), len(rr.FILES))

    def test_inspection_does_not_import_or_execute_application_code(self):
        sentinel = self.root / 'must-not-exist'
        (self.root / 'backend/app/main.py').write_text('from pathlib import Path\nPath(%r).touch()' % str(sentinel))
        rr.report(self.root)
        self.assertFalse(sentinel.exists())


if __name__ == '__main__':
    unittest.main()
