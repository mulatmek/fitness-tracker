"""CI-only production-container checks against its isolated synthetic database."""
import argparse
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = 'http://127.0.0.1:8012'


def fetch(path, method='GET', data=None):
    body = json.dumps(data).encode() if data is not None else None
    request = Request(BASE + path,
                      method=method,
                      data=body,
                      headers={
                          'Content-Type': 'application/json',
                          'Origin': BASE
                      })
    with urlopen(request, timeout=3) as response:
        return response.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    deadline = time.monotonic() + 30
    while True:
        try:
            fetch('/api/v1/ready')
            break
        except (URLError, TimeoutError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(.5)
    if args.write:
        value = {
            'display_name': 'Container Demo',
            'language': 'en',
            'theme': 'dark',
            'timezone': 'UTC'
        }
        fetch('/api/v1/profile', 'PATCH', value)
    profile = json.loads(fetch('/api/v1/profile'))
    assert profile['display_name'] == 'Container Demo'
    assert b'id="root"' in fetch('/history')
    for path in ('/api/v1/not-found', '/assets/missing.js'):
        try:
            fetch(path)
        except HTTPError as exc:
            assert exc.code == 404
        else:
            raise AssertionError(f'Expected 404: {path}')
    print('Production container: database, persistence, SPA deep link and API/asset 404s passed.')


if __name__ == '__main__':
    main()
