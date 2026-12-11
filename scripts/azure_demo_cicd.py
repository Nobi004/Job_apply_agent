import os
"""Deploy only existing F1 demo apps, then verify the packaged release.

Uses Azure CLI's current login; never changes plans, secrets, or database data.
"""

import argparse
import json
import subprocess
import time
import urllib.request
import zipfile
from pathlib import Path

GROUP = 'careeros-free-demo'
BACKEND = 'careeros-api-nobi'
FRONTEND = 'careeros-app'
API = 'https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net'
UI = 'https://careeros-app.azurewebsites.net'
ROOT = Path(__file__).resolve().parents[1]


def az(*args):
    result = subprocess.run(['az', *args, '-o', 'json'], capture_output=True, text=True)
    if result.returncode:
        # Azure responses may contain application settings; do not dump them.
        raise RuntimeError(f'Azure operation failed: {args[:3]}')
    return json.loads(result.stdout) if result.stdout.strip() else None


def validate(app, plan, settings, backend=False):
    if plan.get('sku', {}).get('name') != 'F1':
        raise RuntimeError('Refusing deployment: hosting plan must be Free F1')
    if not app.get('httpsOnly'):
        raise RuntimeError('Refusing deployment: HTTPS is required')
    if backend:
        expected = {
            'FREE_DEMO': 'true', 'BILLING_ENABLED': 'false',
            'DATABASE_URL': 'sqlite:////home/careeros-demo/demo.db',
        }
        if any(settings.get(k) != v for k, v in expected.items()):
            raise RuntimeError('Refusing deployment: demo safety settings do not match')


def request(url, data=None, token=None):
    headers = {'Content-Type': 'application/json', 'Cache-Control': 'no-cache'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def validate_runtime(config, backend=False):
    expected = 'PYTHON|' if backend else 'NODE|'
    if not config.get('linuxFxVersion', '').upper().startswith(expected):
        raise RuntimeError('Refusing deployment: app runtime does not match its deployment role')


def validate_artifacts(release):
    for name, manifest, required in (
        ('backend.zip', 'demo-release.json', 'src/api/free_demo.py'),
        ('frontend.zip', 'public/demo-release.json', 'server.js'),
    ):
        path = ROOT / '.azure-deploy' / name
        if not path.exists():
            raise RuntimeError(f'Missing artifact: {name}')
        with zipfile.ZipFile(path) as archive:
            if required not in archive.namelist():
                raise RuntimeError(f'Invalid demo package: {name}')
            if json.loads(archive.read(manifest))['sha'] != release:
                raise RuntimeError(f'Wrong release in {name}')
            if any(Path(entry).name.startswith('.env') for entry in archive.namelist()):
                raise RuntimeError(f'Environment file in {name}')


def verify(release):
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        try:
            if request(API + '/demo/release')['sha'] != release:
                raise ValueError('Backend release mismatch')
            if request(UI + '/demo-release.json')['sha'] != release:
                raise ValueError('Frontend release mismatch')
            if request(API + '/health')['status'] != 'ok':
                raise ValueError('Backend unhealthy')
            if request(UI + '/api/health')['status'] != 'ok':
                raise ValueError('Frontend proxy unhealthy')
            token = request(UI + '/api/auth/login', {
                'email': 'demo@example.com', 'password': os.environ['FREE_DEMO_PASSWORD'],
            })['access_token']
            request(UI + '/api/jobs', token=token)
            print(f'Verified backend, frontend, database, proxy, login and jobs for {release}')
            return
        except (KeyError, OSError, ValueError):
            time.sleep(15)
    raise RuntimeError('Deployment did not pass release and smoke checks within 10 minutes')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--release', required=True)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if not args.verify_only:
        validate_artifacts(args.release)
        # Validate both apps before touching either deployment.
        for name in (BACKEND, FRONTEND):
            app = az('webapp', 'show', '-g', GROUP, '-n', name)
            plan = az('appservice', 'plan', 'show', '--ids', app['serverFarmId'])
            settings = {item['name']: item['value'] for item in az(
                'webapp', 'config', 'appsettings', 'list', '-g', GROUP, '-n', name)}
            validate(app, plan, settings, backend=name == BACKEND)
            config = az('webapp', 'config', 'show', '-g', GROUP, '-n', name)
            validate_runtime(config, backend=name == BACKEND)
        for name, archive in ((BACKEND, 'backend.zip'), (FRONTEND, 'frontend.zip')):
            path = ROOT / '.azure-deploy' / archive
            az('webapp', 'deploy', '-g', GROUP, '-n', name, '--src-path', str(path),
               '--type', 'zip', '--async', 'false', '--track-status', 'false', '--timeout', '600000')
            print(f'Uploaded {archive}')
            az('webapp', 'restart', '-g', GROUP, '-n', name)
            print(f'Restarted {name} to load the deployed runtime')
    verify(args.release)


if __name__ == '__main__':
    main()
