"""Combine the account's own original posts from public Threads and Media tabs."""
import sources
import gzip
import json
import os
import re
import urllib.request
import urllib.parse
import urllib.error


class ThreadsLoginError(sources.SocialError):
    pass


def signed_request(url, headers, data=None):
    """Keep authenticated cookies on the exact Threads host, including redirects."""
    if urllib.parse.urlsplit(url).netloc != 'www.threads.com':
        raise ThreadsLoginError('Invalid Threads destination')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            return None
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    request = urllib.request.Request(url, body, headers)
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=40) as response:
            raw = response.read()
            if response.headers.get('Content-Encoding') == 'gzip':
                raw = gzip.decompress(raw)
            return raw.decode('utf-8')
    except (urllib.error.URLError, ValueError, OSError):
        raise ThreadsLoginError('Threads session request failed') from None


def session_headers(raw):
    try:
        value = json.loads(raw)
        cookie, agent = value['cookie'], value.get('ua') or sources.UA
    except (ValueError, TypeError, KeyError):
        raise ThreadsLoginError('Invalid Threads session') from None
    if not isinstance(cookie, str) or not isinstance(agent, str) or '\r' in cookie + agent or '\n' in cookie + agent:
        raise ThreadsLoginError('Invalid Threads session')
    csrf = re.search(r'(?:^|;\s*)csrftoken=([^;]+)', cookie)
    if not csrf or not re.search(r'(?:^|;\s*)sessionid=[^;]+', cookie):
        raise ThreadsLoginError('Threads session cookies missing')
    return dict(sources.NAVIGATE, Cookie=cookie, **{'User-Agent': agent, 'X-CSRFToken': csrf.group(1)})


def fetch_authenticated(username, raw):
    headers = session_headers(raw)
    url = sources.THREADS_PAGE % username
    page = signed_request(url, headers)
    dtsg = re.search(r'"DTSGInitialData",\[\],\{"token":"([^"]+)"', page)
    lsd = re.search(r'"LSD",\[\],\{"token":"([^"]+)"', page)
    if not dtsg or not lsd or '"actorID":"0"' in page:
        raise ThreadsLoginError('Threads requires login')
    primary = sources.parse_threads(page, username)
    queries = []
    for block in re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', page, re.S):
        try:
            queries.extend(o for o in sources._dicts(json.loads(block))
                           if str(o.get('queryName', '')).startswith('BarcelonaProfileThreadsTab')
                           and o.get('queryID') and isinstance(o.get('variables'), dict))
        except ValueError:
            continue
    posts = {p['id']: p for p in primary['latest']}
    if len(posts) < 5:
        if not queries:
            raise sources.SocialError('Threads profile query missing')
        query = queries[0]
        variables = dict(query['variables'], first=12)
        # Use only the profile query and target user selected by this page.
        if not variables.get('userID'):
            raise sources.SocialError('Threads profile owner missing')
        seen_cursors = set()
        for _ in range(3):
            response = signed_request('https://www.threads.com/api/graphql',
                dict(headers, **{'X-FB-LSD': lsd.group(1), 'X-FB-Friendly-Name': query['queryName'],
                                'Origin': 'https://www.threads.com', 'Referer': url,
                                'Content-Type': 'application/x-www-form-urlencoded'}),
                {'fb_dtsg': dtsg.group(1), 'lsd': lsd.group(1), 'doc_id': query['queryID'],
                 'fb_api_req_friendly_name': query['queryName'], 'variables': json.dumps(variables)})
            try:
                payload = json.loads(response.removeprefix('for (;;);'))
            except ValueError:
                raise sources.SocialError('Invalid Threads profile response') from None
            if payload.get('errors') or payload.get('error'):
                raise ThreadsLoginError('Threads rejected profile query')
            # Reuse the same target-author, root-post and repost filters as public HTML.
            wrapped = '<meta name="description" content="0 Followers"><script type="application/json">' + json.dumps(payload) + '</script>'
            rows = sources.parse_threads(wrapped, username)['latest']
            posts.update({p['id']: p for p in rows})
            infos = [o['page_info'] for o in sources._dicts(payload) if isinstance(o.get('page_info'), dict)]
            info = next((i for i in infos if i.get('has_next_page') and i.get('end_cursor')), {})
            print('threads: profile page posts=%s next=%s' % (len(rows), bool(info)), flush=True)
            cursor = info.get('end_cursor')
            if len(posts) >= 5 or not cursor or cursor in seen_cursors:
                break
            seen_cursors.add(cursor)
            variables['after'] = cursor
    if len(posts) < 5:
        media_page = signed_request(url + '/media', headers)
        try:
            media = sources.parse_threads(media_page, username)
            posts.update({p['id']: p for p in media['latest']})
        except sources.SocialError:
            pass
    primary.update(latest=sorted(posts.values(), key=lambda p: -(p.get('at') or 0))[:5], source='login')
    return primary

def fetch_threads(username):
    raw = os.environ.get('THREADS_SESSION', '').strip()
    if raw:
        return fetch_authenticated(username, raw)
    primary = sources.fetch_threads(username)
    posts = {p['id']: p for p in primary['latest'] if not p.get('pinned')}
    try:
        status, page = sources.http_get(sources.THREADS_PAGE % username + '/media', sources.NAVIGATE)
        if status == 200:
            media = sources.parse_threads(page, username)
            posts.update({p['id']: p for p in media['latest'] if not p.get('pinned')})
    except sources.SocialError:
        pass
    primary['latest'] = sorted(posts.values(), key=lambda p: -(p.get('at') or 0))[:5]
    primary['source'] = 'public-threads-and-media'
    return primary
