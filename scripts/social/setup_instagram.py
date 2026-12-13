"""User-run, interactive Instagram session setup. Never writes plaintext credentials to disk."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.tmp/ig-setup-packages'))
REPOSITORY = 'skyward4mtp-code/socialtracking'
COOKIE_NAMES = {'sessionid', 'csrftoken', 'ds_user_id', 'ig_did', 'mid', 'rur'}

class SetupError(Exception):
    pass

def build_session(cookies, user_agent):
    selected = {c['name']: c['value'] for c in cookies
                if c.get('name') in COOKIE_NAMES and c.get('domain', '').lstrip('.') == 'instagram.com'}
    if not selected.get('sessionid') or not selected.get('csrftoken'):
        raise SetupError('Instagram chua tao phien dang nhap hop le. Hay hoan tat dang nhap/xac minh.')
    return {'cookie': '; '.join(f'{k}={v}' for k, v in sorted(selected.items())), 'ua': user_agent}

def github_token():
    result = subprocess.run(['git', 'credential', 'fill'],
        input=f'protocol=https\nhost=github.com\npath={REPOSITORY}.git\n\n', text=True,
        capture_output=True, timeout=30, env=os.environ | {'GIT_TERMINAL_PROMPT': '0', 'GCM_INTERACTIVE': 'never'})
    fields = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    if not fields.get('password'):
        raise SetupError('Chua co phien GitHub tren may. Nhan Codex de ket noi GitHub truoc.')
    return fields['password']

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def github_api(token, path, method='GET', payload=None):
    request = urllib.request.Request('https://api.github.com/repos/' + REPOSITORY + path,
        method=method, data=json.dumps(payload).encode() if payload is not None else None,
        headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json',
                 'Content-Type': 'application/json', 'User-Agent': 'Skyward-Instagram-Setup'})
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
            body = response.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as error:
        raise SetupError(f'GitHub tra HTTP {error.code}. Khong in thong tin dang nhap.') from None

def save_session(token, session):
    from nacl.public import PublicKey, SealedBox
    key = github_api(token, '/actions/secrets/public-key')
    encrypted = SealedBox(PublicKey(base64.b64decode(key['key']))).encrypt(json.dumps(session).encode())
    github_api(token, '/actions/secrets/IG_SESSION', 'PUT',
               {'key_id': key['key_id'], 'encrypted_value': base64.b64encode(encrypted).decode()})

def main():
    from playwright.sync_api import sync_playwright
    token = github_token()
    permissions = github_api(token, '').get('permissions', {})
    if not permissions.get('push'):
        raise SetupError('Tai khoan GitHub hien tai khong co quyen ghi repo socialtracking.')
    print('\nKET NOI INSTAGRAM CHO SKYWARD\n')
    print('Chrome rieng se mo. Tu dang nhap tai khoan phu va hoan tat xac minh neu co.')
    print('Khong nhap mat khau hoac cookie vao cua so nay. Khong can bat DevTools.\n')
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel='chrome', headless=False, chromium_sandbox=True)
        context = browser.new_context()
        page = context.new_page()
        try:
            page.goto('https://www.instagram.com/accounts/login/', wait_until='domcontentloaded', timeout=60000)
            input('Sau khi da thay trang chu Instagram, quay lai day va nhan Enter: ')
            session = build_session(context.cookies('https://www.instagram.com/'), page.evaluate('navigator.userAgent'))
            print('\nSe luu phien vao GitHub Actions secret IG_SESSION cua ' + REPOSITORY)
            print('Workflow trong repo se dung phien nay de doc du lieu Instagram cong khai.')
            print('Cookie duoc ma hoa bang khoa cong khai cua GitHub truoc khi gui; khong luu ra file.')
            if input('Dong y luu phien? Go LUU va nhan Enter: ').strip() != 'LUU':
                print('Da huy. Chua luu phien len GitHub.')
                return
            save_session(token, session)
            print('Da luu IG_SESSION. Dang chay workflow kiem tra...')
            github_api(token, '/actions/workflows/social.yml/dispatches', 'POST', {'ref': 'main'})
            print('Da bat dau cap nhat. Quay lai Codex va nhan: da luu phien IG.')
        finally:
            context.close()
            browser.close()

if __name__ == '__main__':
    try:
        main()
    except SetupError as error:
        print('\n' + str(error))
        sys.exit(1)
    except KeyboardInterrupt:
        print('\nDa dung thiet lap.')
        sys.exit(1)
    except Exception as error:
        print('\nKhong hoan tat: ' + type(error).__name__ + '. Khong in cookie/token/mat khau.')
        sys.exit(1)
