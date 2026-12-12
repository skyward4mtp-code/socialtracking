"""Read a profile's own public story data when Page Plugin does not expose its timeline."""
import json
import re
import time
from urllib.parse import urlsplit, urlunsplit
import sources

def dig(value, *keys):
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value

def clean_url(value):
    if not isinstance(value, str):
        return None
    parsed = urlsplit(value)
    if parsed.scheme != 'https' or parsed.hostname not in ('www.facebook.com', 'facebook.com'):
        return None
    return urlunsplit(('https', 'www.facebook.com', parsed.path, '', ''))

def parse_public_posts(page, page_name):
    posts = {}
    for block in re.findall(r'<script\b[^>]*type=["\']application/json["\'][^>]*>(.*?)</script>', page, re.S):
        try:
            payload = json.loads(block)
        except ValueError:
            continue
        for story in sources._dicts(payload):
            post_id, created = story.get('post_id'), story.get('creation_time')
            if not post_id or not isinstance(created, int) or created > time.time() + 60:
                continue
            actors = story.get('actors') or dig(story, 'comet_sections', 'content', 'story', 'actors') or []
            # Do not attribute shared posts or comments from other authors to Skyward.
            owns_story = any(isinstance(a, dict) and clean_url(a.get('url')) == 'https://www.facebook.com/' + page_name for a in actors)
            url = clean_url(story.get('permalink_url'))
            if not owns_story and not (url and url.startswith('https://www.facebook.com/' + page_name + '/posts/')):
                continue
            if not url:
                continue
            content = dig(story, 'comet_sections', 'content', 'story') or {}
            text = dig(content, 'comet_sections', 'message', 'story', 'message', 'text') or dig(content, 'comet_sections', 'message_container', 'story', 'message', 'text') or dig(story, 'message', 'text') or ''
            feedback_section = dig(story, 'comet_sections', 'feedback') or {}
            feedback = next((o for o in sources._dicts(feedback_section)
                             if isinstance(o.get('reaction_count'), dict) and isinstance(o.get('share_count'), dict)), {})
            reaction = dig(feedback, 'reaction_count', 'count')
            shares = dig(feedback, 'share_count', 'count')
            comments = dig(feedback, 'comment_rendering_instance', 'comments', 'total_count')
            if comments is None:
                comments = dig(feedback, 'comments_count_summary_renderer', 'feedback', 'comment_rendering_instance', 'comments', 'total_count')
            item = {'id': str(post_id), 'url': url, 'at': created, 'text': text[:600],
                    'reactions': reaction, 'comments': comments, 'shares': shares, 'rounded': False}
            if post_id not in posts or sum(item[k] is not None for k in ('reactions', 'comments', 'shares')) > sum(posts[post_id][k] is not None for k in ('reactions', 'comments', 'shares')):
                posts[post_id] = item
    return sorted(posts.values(), key=lambda p: -p['at'])[:5]

def fetch_public_posts(page_name, page=None):
    if page is None:
        status, page = sources.http_get(sources.FB_PAGE % page_name, sources.NAVIGATE)
        if status != 200:
            raise sources.SocialError('Facebook public profile unavailable')
    posts = parse_public_posts(page, page_name)
    if not posts:
        raise sources.SocialError('Facebook public profile contains no stories')
    return posts
