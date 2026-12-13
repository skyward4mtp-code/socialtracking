"""Collect Skyward using the reference's public-page/embed methods, retaining SQLite history."""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path
import sqlite3
import time
from datetime import datetime, timezone
import sources
import facebook

ROOT = Path(__file__).resolve().parents[2]
HANDLES = {'facebook': 'skywardmtp', 'instagram': 'skyward.about.mtp',
           'threads': 'skyward.about.mtp', 'tiktok': 'skyward.about.mtp', 'x': 'skyward4mtp'}
INTERVALS = {'facebook': 1800, 'tiktok': 7200, 'x': 1800}

def iso(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()

def valid_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0

def converted_posts(platform, rows):
    result = []
    for p in sorted(rows, key=lambda x: -(x.get('at') or 0))[:5]:
        if not p.get('at'):
            continue
        likes = p.get('reactions') if platform == 'facebook' else p.get('likes')
        comments = p.get('replies') if platform in ('x', 'threads') else p.get('comments')
        if platform == 'instagram':
            shares = 0  # ER on Instagram uses likes + comments only.
        elif platform == 'x':
            shares = sum(p[k] for k in ('reposts', 'quotes')) if all(valid_count(p.get(k)) for k in ('reposts', 'quotes')) else None
        elif platform == 'threads':
            shares = sum(p[k] for k in ('reposts', 'quotes', 'shares')) if all(valid_count(p.get(k)) for k in ('reposts', 'quotes', 'shares')) else None
        else:
            shares = p.get('shares')
        url = p.get('url')
        if platform == 'tiktok' and p.get('id'):
            url = f'https://www.tiktok.com/@{HANDLES[platform]}/video/{p["id"]}'
        if platform == 'facebook' and not url:
            url = 'https://www.facebook.com/skywardmtp'  # plugin does not expose a reliable permalink.
        if not url:
            continue
        result.append({'id': str(p['id']) if p.get('id') else None,
                       'url': url, 'title': p.get('text') or 'Bài viết', 'at': iso(p['at']),
                       'likes': likes, 'comments': comments, 'shares': shares,
                       'rounded': bool(p.get('rounded')), 'permalink': platform != 'facebook' or bool(p.get('url'))})
    return result

def merge_post_snapshots(current, previous, now):
    combined = []
    def same_post(a, b):
        if a.get('id') and b.get('id'):
            return a['id'] == b['id']
        if a['url'] == b['url']:
            return True
        # Migrate old snapshots which discarded Facebook's stable story id.
        def text(p):
            return re.sub(r'\s+', '', unicodedata.normalize('NFC', p.get('title', ''))).casefold()
        x, y = text(a), text(b)
        return a['at'] == b['at'] and min(len(x), len(y)) >= 40 and (x.startswith(y) or y.startswith(x))
    for fresh, rows in ((False, previous.get('posts', [])), (True, current)):
        for p in rows:
            item = {**p, 'stale': not fresh, 'observedAt': iso(now) if fresh else p.get('observedAt') or previous.get('postsAt')}
            matches = [i for i, old in enumerate(combined) if same_post(old, item)]
            if matches:
                old = combined[matches[0]]
                if not fresh and (old.get('observedAt') or '') > (item.get('observedAt') or ''):
                    continue
                for i in reversed(matches):
                    combined.pop(i)
            combined.append(item)
    return sorted(combined, key=lambda p: p['at'], reverse=True)[:5]

def read_platform(platform, previous, now):
    handle = HANDLES[platform]
    if platform == 'facebook':
        status, page = sources.http_get(sources.FB_PAGE % handle, sources.NAVIGATE)
        if status != 200:
            raise sources.SocialError('Facebook public profile unavailable')
        value = sources.parse_fb_page(page)
        direct_posts = facebook.parse_public_posts(page, handle)
        direct_posts = facebook.expand_public_posts(handle, direct_posts, previous)
        if os.environ.get('SOCIAL_BROWSER') == '1':
            try:
                from browser_feed import facebook_feed
                expanded = facebook_feed(handle)
                # Scrolling discovers new stories even when seeds already supplied five old ones.
                # Preserve the newest main-page story when the browser returns a different subset.
                merged = {p['id']: p for p in direct_posts}
                merged.update({p['id']: p for p in expanded})
                direct_posts = sorted(merged.values(), key=lambda p: -p['at'])[:5]
            except Exception as error:
                print('facebook browser: ' + type(error).__name__, flush=True)
        if direct_posts:
            value.update(latest=direct_posts, source='public-profile')
    elif platform == 'instagram':
        value = sources.fetch_instagram(handle)
    elif platform == 'threads':
        from threads_feed import fetch_threads
        value = fetch_threads(handle)
    elif platform == 'tiktok':
        value = sources.fetch_tiktok(handle)
    else:
        value = sources.fetch_x(handle)
    posts = value.get('latest') if isinstance(value.get('latest'), list) else None
    posts_error = False
    posts_at = previous.get('postsAt')
    if platform in INTERVALS and now - previous.get('postsChecked', 0) >= INTERVALS[platform]:
        try:
            if platform == 'facebook':
                if posts is None:
                    profile = sources.fetch_facebook(handle)
                    posts = sources.fetch_facebook_posts(handle, profile.get('name') or handle, profile.get('latest'))
            elif platform == 'tiktok':
                ids = sources.tiktok_video_ids(handle)[:5]
                posts = [p for p in (sources.fetch_tiktok_video(handle, v) for v in ids) if p]
            elif sources.x_session():
                posts = sources.fetch_x_posts(handle, value.get('user_id'))
            else:
                posts_error = True
        except sources.SocialError:
            posts_error = True
    followers = value.get('followers')
    rounded = False
    if not valid_count(followers) and value.get('followers_text'):
        followers = sources.short_count(value['followers_text'])
        rounded = True
    if not valid_count(followers):
        raise sources.SocialError('missing followers')
    converted = converted_posts(platform, posts) if posts is not None else previous.get('posts', [])
    if platform == 'facebook' and posts is not None:
        baseline = previous
        if len(previous.get('posts', [])) < 5:
            try:
                seed = next(x for x in json.loads((ROOT / 'public/data.json').read_text(encoding='utf-8'))['accounts'] if x['id'] == 'facebook')
                baseline = {**previous, 'posts': merge_post_snapshots(previous.get('posts', []), seed, int(datetime.fromisoformat(previous['postsAt']).timestamp()))} if previous.get('postsAt') else seed
            except (OSError, ValueError, KeyError, StopIteration):
                pass
        converted = merge_post_snapshots(converted, baseline, now)
    return {'id': platform, 'followers': followers, 'rounded': rounded,
            'updatedAt': iso(now), 'posts': converted,
            'postsAt': iso(now) if posts is not None else posts_at,
            'postsChecked': (previous.get('postsChecked', 0) if platform == 'facebook' and now - previous.get('postsChecked', 0) < INTERVALS['facebook'] else now) if posts is not None or posts_error else previous.get('postsChecked', 0),
            'postsStatus': 'unavailable' if posts_error else ('ready' if posts is not None else previous.get('postsStatus', 'unavailable')),
            'source': value.get('source') or 'public', 'state': 'ready', 'checkedAt': iso(now)}

def collect(db_path, output):
    now = int(time.time())
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(db_path)
    db.executescript('CREATE TABLE IF NOT EXISTS social_state (id TEXT PRIMARY KEY, body TEXT NOT NULL);'
                     'CREATE TABLE IF NOT EXISTS social_history (id TEXT, bucket INTEGER, at INTEGER, followers INTEGER, rounded INTEGER, PRIMARY KEY(id,bucket));')
    saved = {key: json.loads(body) for key, body in db.execute('SELECT id,body FROM social_state')}
    results = []
    # Each platform fails independently; requests within a platform remain sequential.
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {}
        for platform in HANDLES:
            old = saved.get(platform, {})
            secret = os.environ.get({'instagram': 'IG_SESSION', 'threads': 'THREADS_SESSION', 'x': 'X_SESSION'}[platform], '') if platform in ('instagram', 'threads', 'x') else ''
            fingerprint = hashlib.sha256(secret.encode()).hexdigest()[:12]
            if old.get('retryAfter', 0) > now and old.get('sessionFingerprint') == fingerprint:
                results.append(old)
                continue
            jobs[pool.submit(read_platform, platform, old, now)] = (platform, fingerprint)
        for future in concurrent.futures.as_completed(jobs):
            platform, fingerprint = jobs[future]
            try:
                item = future.result()
            except Exception as error:
                item = {**saved.get(platform, {}), 'id': platform, 'state': 'stale' if saved.get(platform, {}).get('updatedAt') else 'unavailable', 'checkedAt': iso(now)}
                # Never log exception messages, headers, responses or session data.
                from threads_feed import ThreadsLoginError
                if isinstance(error, (sources.IgLoginError, sources.XLoginError, ThreadsLoginError)):
                    item['retryAfter'] = now + 10800
                print(f'{platform}: {item["state"]} ({type(error).__name__})', flush=True)
            else:
                db.execute('INSERT OR REPLACE INTO social_history VALUES(?,?,?,?,?)',
                           (platform, now // 3600, now, item['followers'], int(item['rounded'])))
                print(f'{platform}: {item["followers"]} followers' + (' (rounded)' if item['rounded'] else ''), flush=True)
            item['sessionFingerprint'] = fingerprint
            db.execute('INSERT OR REPLACE INTO social_state VALUES(?,?)', (platform, json.dumps(item)))
            results.append(item)
    db.commit()
    public = []
    for platform in HANDLES:
        item = next(x for x in results if x['id'] == platform)
        history = [{'at': iso(at), 'followers': count, 'rounded': bool(rounded)} for at, count, rounded in db.execute(
            'SELECT at,followers,rounded FROM social_history WHERE id=? ORDER BY at DESC LIMIT 1000', (platform,))][::-1]
        public.append({k: v for k, v in item.items() if k not in ('sessionFingerprint', 'retryAfter', 'postsChecked')} | {'history': history})
    db.close()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix('.tmp')
    temporary.write_text(json.dumps({'collectedAt': iso(now), 'accounts': public}, ensure_ascii=False), encoding='utf-8')
    temporary.replace(output)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', type=Path, default=ROOT / '.social-data/history.sqlite')
    parser.add_argument('--out', type=Path, default=ROOT / 'public/data.json')
    parser.add_argument('--http-only', action='store_true', help='Do not launch headless Chrome')
    args = parser.parse_args()
    # Bound each request; never print cookies or response bodies.
    original_get = sources.http_get
    sources.http_get = lambda *a, **kw: original_get(*a, **(kw | {'timeout': 20}))
    if args.http_only:
        def no_browser(*args, **kwargs):
            raise sources.SocialError('rendering disabled')
        sources.render = no_browser
    collect(args.database, args.out)
