"""User-run, interactive Instagram session setup. Never writes plaintext credentials to disk."""
import base64
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.tmp/ig-setup-packages'))
REPOSITORY = 'skyward4mtp-code/socialtracking'
COOKIE_NAMES = {'sessionid', 'csrftoken', 'ds_user_id', 'ig_did', 'mid', 'rur'}

class SetupError(Exception):
    pass

def verification_pending(url):
    parsed = urlsplit(url)
    if parsed.hostname not in ('www.instagram.com', 'instagram.com'):
        return True
    return any(part in parsed.path.lower() for part in ('/auth_platform/', '/challenge/', '/checkpoint/', '/accounts/login', '/two_factor'))

async def wait_for_login(context, page):
    while True:
        answer = (await asyncio.to_thread(input, 'Khi da vao trang chu Instagram, nhan Enter de kiem tra (Q de huy): ')).strip()
        if answer.lower() == 'q':
            return None
        pages = [p for p in context.pages if not p.is_closed()]
        if not pages:
            raise SetupError('Cua so Chrome da dong. Chay lai file thiet lap neu muon tiep tuc.')
        active = next((p for p in reversed(pages) if urlsplit(p.url).hostname in ('www.instagram.com', 'instagram.com')), page)
        if verification_pending(active.url):
            print('Instagram van dang o buoc dang nhap/xac minh. Chua luu phien, Chrome van duoc giu mo.')
            print('Neu trang Meta trang: tai lai mot lan bang Ctrl+Shift+R trong Chrome va tu hoan tat CAPTCHA.')
            print('Neu van khong tai, dung thu dang nhap lien tuc. Go Q de huy va bao Codex.')
            continue
        try:
            return build_session(await context.cookies('https://www.instagram.com/'), await active.evaluate('navigator.userAgent'))
        except SetupError:
            print('Chua co phien hop le. Tiep tuc dang nhap trong Chrome roi nhan Enter de kiem tra lai.')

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

def save_session(token, session, secret_name='IG_SESSION'):
    if secret_name not in ('IG_SESSION', 'THREADS_SESSION'):
        raise SetupError('Unsupported session destination')
    from nacl.public import PublicKey, SealedBox
    key = github_api(token, '/actions/secrets/public-key')
    encrypted = SealedBox(PublicKey(base64.b64decode(key['key']))).encrypt(json.dumps(session).encode())
    github_api(token, '/actions/secrets/' + secret_name, 'PUT',
               {'key_id': key['key_id'], 'encrypted_value': base64.b64encode(encrypted).decode()})

async def main():
    from playwright.async_api import async_playwright
    token = github_token()
    permissions = github_api(token, '').get('permissions', {})
    if not permissions.get('push'):
        raise SetupError('Tai khoan GitHub hien tai khong co quyen ghi repo socialtracking.')
    print('\nKET NOI INSTAGRAM CHO SKYWARD\n')
    print('Chrome rieng se mo. Tu dang nhap tai khoan phu va hoan tat xac minh neu co.')
    print('Khong nhap mat khau hoac cookie vao cua so nay. Khong can bat DevTools.\n')
    async with async_playwright() as runtime:
        browser = await runtime.chromium.launch(channel='chrome', headless=False, chromium_sandbox=True)
        context = await browser.new_context()
        page = await context.new_page()
        reported_hosts = set()
        def resource_failed(request):
            host = urlsplit(request.url).hostname or ''
            if host not in reported_hosts and ('captcha' in host or host in ('www.google.com', 'www.gstatic.com', 'www.facebook.com')):
                reported_hosts.add(host)
                print('Khong tai duoc tai nguyen xac minh tu: ' + host, flush=True)
        page.on('requestfailed', resource_failed)
        try:
            await page.goto('https://www.instagram.com/accounts/login/', wait_until='domcontentloaded', timeout=60000)
            session = await wait_for_login(context, page)
            if session is None:
                print('Da huy. Chua luu phien len GitHub.')
                return
            print('\nSe luu phien vao GitHub Actions secret IG_SESSION cua ' + REPOSITORY)
            print('Workflow trong repo se dung phien nay de doc du lieu Instagram cong khai.')
            print('Cookie duoc ma hoa bang khoa cong khai cua GitHub truoc khi gui; khong luu ra file.')
            if (await asyncio.to_thread(input, 'Dong y luu phien? Go LUU va nhan Enter: ')).strip() != 'LUU':
                print('Da huy. Chua luu phien len GitHub.')
                return
            await asyncio.to_thread(save_session, token, session)
            print('Da luu IG_SESSION. Dang chay workflow kiem tra...')
            await asyncio.to_thread(github_api, token, '/actions/workflows/social.yml/dispatches', 'POST', {'ref': 'main'})
            print('Da bat dau cap nhat. Quay lai Codex va nhan: da luu phien IG.')
        finally:
            await context.close()
            await browser.close()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except SetupError as error:
        print('\n' + str(error))
        sys.exit(1)
    except KeyboardInterrupt:
        print('\nDa dung thiet lap.')
        sys.exit(1)
    except Exception as error:
        print('\nKhong hoan tat: ' + type(error).__name__ + '. Khong in cookie/token/mat khau.')
        sys.exit(1)
