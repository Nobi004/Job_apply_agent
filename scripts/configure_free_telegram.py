"""Register the existing free bot webhook without printing or storing credentials."""

import hashlib
import hmac
import json
import shutil
import subprocess
import sys

import requests

TARGET = 'https://careeros-e2f4hhbeh5feefem.indiasouthcentral-01.azurewebsites.net/telegram/webhook'


def main():
    az = shutil.which('az') or 'C:/Program Files/Microsoft SDKs/Azure/CLI2/wbin/az.cmd'
    result = subprocess.run([az, 'webapp', 'config', 'appsettings', 'list', '-g', 'careeros-free-demo', '-n', 'careeros', '-o', 'json'], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError('Could not read existing bot configuration from Azure')
    settings = {s['name']: s['value'] for s in json.loads(result.stdout)}
    token, jwt_key = settings.get('TELEGRAM_BOT_TOKEN'), settings.get('JWT_SECRET_KEY')
    if not token or not jwt_key:
        raise RuntimeError('Existing Telegram or JWT credential is missing')
    def call(method, body=None):
        try:
            response = requests.post(f'https://api.telegram.org/bot{token}/{method}', json=body or {}, timeout=20).json()
            if not response.get('ok'):
                raise ValueError('rejected')
            return response['result']
        except (requests.RequestException, ValueError, KeyError):
            raise RuntimeError(f'Telegram {method} failed; credential values suppressed') from None
    bot = call('getMe')
    if bot['username'].lower() != settings.get('TELEGRAM_BOT_USERNAME', '').lstrip('@').lower():
        raise RuntimeError('Configured bot username does not match the token')
    current = call('getWebhookInfo').get('url', '')
    if current and current != TARGET:
        raise RuntimeError('Bot already has a different webhook; explicit approval is required before replacing it')
    secret = hmac.new(jwt_key.encode(), b'careeros-telegram-webhook-v1', hashlib.sha256).hexdigest()
    call('setWebhook', {'url': TARGET, 'secret_token': secret, 'allowed_updates': ['message'], 'max_connections': 1})
    if call('getWebhookInfo')['url'] != TARGET:
        raise RuntimeError('Webhook verification failed')
    print(f'Existing bot @{bot["username"]}: free authenticated webhook configured and verified.')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(str(error) if isinstance(error, RuntimeError) else 'Configuration failed; details suppressed to protect credentials', file=sys.stderr)
        raise SystemExit(1)
