import json
import unittest
from unittest.mock import patch
import sources
import threads_feed

def post(code, at, info=None, username='skyward.about.mtp'):
    return {'thread_items': [{'post': {'code': code, 'taken_at': at, 'user': {'username': username},
            'caption': {'text': code}, 'like_count': 10, 'text_post_app_info': info or {}}}]}

def page(items):
    return '<meta name="description" content="100 Followers">' + '<script type="application/json">' + json.dumps({'thread_items_data': items}) + '</script>'

class ThreadsTests(unittest.TestCase):
    def test_excludes_pins_replies_reposts_and_other_authors(self):
        html = page([post('root', 20), post('pin', 1, {'pinned_post_info': {'is_pinned_to_profile': True}}),
                     post('reply', 25, {'is_reply': True}), post('repost', 24, {'share_info': {'reposted_post': {'id': 'other'}}}),
                     post('other', 30, username='someone_else')])
        rows = sources.parse_threads(html, 'skyward.about.mtp')['latest']
        self.assertEqual([x['id'] for x in rows], ['root'])

    def test_media_adds_originals_without_duplicates(self):
        primary = {'followers': 100, 'latest': [{'id': 'a', 'at': 30}]}
        with patch.object(sources, 'fetch_threads', return_value=primary), patch.object(sources, 'http_get', return_value=(200, page([post('a', 30), post('b', 20)]))):
            result = threads_feed.fetch_threads('skyward.about.mtp')
        self.assertEqual([x['id'] for x in result['latest']], ['a', 'b'])

    def test_media_failure_retains_primary(self):
        primary = {'followers': 100, 'latest': [{'id': 'a', 'at': 30}]}
        with patch.object(sources, 'fetch_threads', return_value=primary), patch.object(sources, 'http_get', side_effect=sources.SocialError('unavailable')):
            self.assertEqual(threads_feed.fetch_threads('skyward.about.mtp')['latest'], primary['latest'])
