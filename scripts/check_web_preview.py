"""Check both built apps through Nginx; this does not test authenticated business flows."""
import argparse
import json
import re
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler


def check(base, expected_commit):
    opener = build_opener(ProxyHandler({}))

    def get(path):
        with opener.open(base.rstrip('/') + path, timeout=10) as response:
            data = response.read(4 * 1024 * 1024)
            return response.headers, data, response.geturl()

    headers, data, _ = get('/release.json')
    manifest = json.loads(data)
    assert 'application/json' in headers.get('Content-Type', '')
    assert manifest['commit'] == expected_commit, 'Image does not contain the requested commit'
    assert manifest['apps'] == {'student': '/', 'admin': '/admin/'}
    pages = {}
    for prefix in ('/', '/admin/'):
        headers, html, _ = get(prefix)
        assert 'text/html' in headers.get('Content-Type', '')
        assert 'no-cache' in headers.get('Cache-Control', ''), 'HTML must not be cached as immutable'
        entries = re.findall(rb'<script\b[^>]*\bsrc=["\']([^"\']+)["\']', html, re.I)
        assert entries and all(p.decode().startswith(prefix + 'assets/') for p in entries)
        for entry in entries:
            headers, script, _ = get(entry.decode())
            assert script and any(mime in headers.get('Content-Type', '') for mime in ('application/javascript', 'text/javascript'))
        for path in re.findall(rb'<link\b[^>]*href=["\']([^"\']+\.css)["\']', html, re.I):
            headers, css, _ = get(path.decode())
            assert css and 'text/css' in headers.get('Content-Type', '')
        _, logo, _ = get(prefix + 'hongwen-mark.png')
        assert logo.startswith(b'\x89PNG\r\n\x1a\n'), 'Brand asset is missing or unreadable'
        try:
            get(prefix + 'assets/does-not-exist.js')
        except HTTPError as error:
            assert error.code == 404
        else:
            raise AssertionError('Missing assets must return 404 rather than application HTML')
        pages[prefix] = html
    assert pages['/'] != pages['/admin/'], 'Admin URL serves the student application'
    assert get('/courses/preview-route-check')[1] == pages['/']
    assert get('/admin/preview-route-check')[1] == pages['/admin/']
    assert get('/admin')[2].endswith('/admin/')
    print('Both apps, route fallback, entry scripts, styles, brand assets and release commit passed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default='http://127.0.0.1:18088')
    parser.add_argument('--expected-commit', required=True)
    args = parser.parse_args()
    check(args.base, args.expected_commit)
