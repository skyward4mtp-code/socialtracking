"""User-run update: dispatch existing Actions collector and verify public deployment."""
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone

from setup_instagram import github_api, github_token, SetupError

SITE = 'https://skyward4mtp-code.github.io/socialtracking/'
PATHS = {'.github/workflows/social.yml', '.github/workflows/scheduled-social.yml'}


def public_data():
    request = urllib.request.Request(SITE + 'data.json?t=' + str(time.time_ns()),
                                     headers={'Cache-Control': 'no-cache'})
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.load(response)


def deployed_after(data, started):
    try:
        return datetime.fromisoformat(data['collectedAt']) >= datetime.fromisoformat(started)
    except (KeyError, TypeError, ValueError):
        return False


def find_run(token):
    runs = github_api(token, '/actions/runs?per_page=30')['workflow_runs']
    active = [r for r in runs if r.get('path') in PATHS and r.get('status') in
              ('queued', 'in_progress', 'waiting', 'pending', 'requested')]
    if active:
        print('Da co luot cap nhat dang chay. Dang cho luot nay...', flush=True)
        return max(active, key=lambda r: r['id'])
    known = {r['id'] for r in runs}
    requested_at = datetime.now(timezone.utc).replace(microsecond=0)
    github_api(token, '/actions/workflows/social.yml/dispatches', 'POST', {'ref': 'main'})
    print('Da gui yeu cau cap nhat len GitHub.', flush=True)
    for _ in range(20):
        time.sleep(3)
        runs = github_api(token, '/actions/workflows/social.yml/runs?event=workflow_dispatch&per_page=10')['workflow_runs']
        candidates = [r for r in runs if r['id'] not in known and
                      datetime.fromisoformat(r['created_at']) >= requested_at]
        if candidates:
            return min(candidates, key=lambda r: r['id'])
    raise SetupError('GitHub chua tao luot chay sau 60 giay. Kiem tra trang Actions truoc khi chay lai.')


def main():
    print('SKYWARD - CAP NHAT SO LIEU THU CONG\nKhong goi Codex/AI. Khong can nhap cookie hay mat khau.\n', flush=True)
    token = github_token()
    run = find_run(token)
    print('Theo doi: ' + run['html_url'], flush=True)
    deadline = time.monotonic() + 16 * 60
    while run.get('status') != 'completed':
        if time.monotonic() >= deadline:
            raise SetupError('Qua thoi gian cho. Luot GitHub co the van chay; xem link tren, khong can bam lien tuc.')
        print('Dang lay so lieu va trien khai web... (' + run['status'] + ')', flush=True)
        time.sleep(10)
        run = github_api(token, '/actions/runs/' + str(run['id']))
    if run.get('conclusion') != 'success':
        raise SetupError('GitHub cap nhat khong thanh cong: ' + str(run.get('conclusion')) + '. Xem link Actions tren.')
    print('GitHub da xong. Dang kiem tra du lieu tren web...', flush=True)
    data = None
    for _ in range(12):
        try:
            candidate = public_data()
            if deployed_after(candidate, run['created_at']):
                data = candidate
                break
        except (OSError, ValueError):
            pass
        time.sleep(10)
    if data is None:
        raise SetupError('GitHub da xong nhung web chua tra du lieu moi. Thu tai lai web sau 1-2 phut.')
    stamp = datetime.fromisoformat(data['collectedAt']).astimezone()
    print('\nDA CAP NHAT WEB: ' + stamp.strftime('%d/%m/%Y %H:%M:%S %z'), flush=True)
    warnings = []
    for account in data['accounts']:
        count = len(account.get('posts', []))
        state = account.get('state')
        old_posts = sum(bool(p.get('stale')) for p in account.get('posts', []))
        warning = state != 'ready' or not count or old_posts or account.get('postsStatus') != 'ready'
        print('%s: %s | %s bai%s' % (account['id'], state, count,
              ' | CANH BAO: du lieu thieu/cu' if warning else ''), flush=True)
        if warning:
            warnings.append(account['id'])
    print('\nMo web: ' + SITE + '?v=' + str(time.time_ns()) + '#detail', flush=True)
    print('Neu dang mo web, bam Ctrl+F5 de tai lai.', flush=True)
    if warnings:
        print('Nguon can kiem tra: ' + ', '.join(warnings) + '. Khong tu coi so lieu cu la so lieu moi.', flush=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('\nDa dung cho. Neu da gui yeu cau thi workflow tren GitHub van tiep tuc.')
        sys.exit(1)
    except SetupError as error:
        print('\nCHUA HOAN TAT: ' + str(error))
        sys.exit(1)
    except Exception as error:
        print('\nCHUA HOAN TAT: ' + type(error).__name__ + '. Kiem tra mang, Python va dang nhap GitHub tren may.')
        sys.exit(1)
