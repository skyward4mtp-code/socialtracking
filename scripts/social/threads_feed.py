"""Combine the account's own original posts from public Threads and Media tabs."""
import sources

def fetch_threads(username):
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
