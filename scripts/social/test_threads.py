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
    def test_signed_session_rejects_header_injection(self):
        with self.assertRaises(threads_feed.ThreadsLoginError):
            threads_feed.session_headers(json.dumps({'cookie': 'sessionid=a; csrftoken=b\r\nBad: x'}))

    def test_login_wall_never_reports_authenticated_data(self):
        with patch.object(threads_feed, 'signed_request', return_value=page([post('a', 1)])):
            with self.assertRaises(threads_feed.ThreadsLoginError):
                threads_feed.fetch_authenticated('skyward.about.mtp', json.dumps({'cookie': 'sessionid=a; csrftoken=b'}))

    def test_authenticated_profile_uses_its_own_query_and_filters(self):
        query = {'queryName': 'BarcelonaProfileThreadsTabDirectWWWQuery', 'queryID': '123',
                 'variables': {'userID': '75086330788'}}
        html = page([post('a', 1)]) + '<script type="application/json">' + json.dumps(query) + '</script>'
        html += '"DTSGInitialData",[],{"token":"d"} "LSD",[],{"token":"l"} "actorID":"123"'
        response = json.dumps({'data': {'items': [post(str(i), i) for i in range(2, 8)] +
                                                    [post('reply', 99, {'is_reply': True})]}})
        with patch.object(threads_feed, 'signed_request', side_effect=[html, response]) as request:
            result = threads_feed.fetch_authenticated('skyward.about.mtp', json.dumps({'cookie': 'sessionid=a; csrftoken=b'}))
        self.assertEqual(result['source'], 'login')
        self.assertEqual([p['id'] for p in result['latest']], ['7', '6', '5', '4', '3'])
        self.assertEqual(request.call_args.args[2]['doc_id'], '123')
        self.assertEqual(json.loads(request.call_args.args[2]['variables'])['userID'], '75086330788')

    def test_authenticated_profile_follows_cursor(self):
        query = {'queryName': 'BarcelonaProfileThreadsTabDirectWWWQuery', 'queryID': '123', 'variables': {'userID': '75086330788'}}
        html = page([post('a', 1)]) + '<script type="application/json">' + json.dumps(query) + '</script>'
        html += '"DTSGInitialData",[],{"token":"d"} "LSD",[],{"token":"l"} "actorID":"123"'
        first = json.dumps({'items': [post('b', 2)], 'page_info': {'has_next_page': True, 'end_cursor': 'cursor'}})
        second = json.dumps({'items': [post(str(i), i) for i in range(3, 7)]})
        with patch.object(threads_feed, 'signed_request', side_effect=[html, first, second]) as request:
            result = threads_feed.fetch_authenticated('skyward.about.mtp', json.dumps({'cookie': 'sessionid=a; csrftoken=b'}))
        self.assertEqual(len(result['latest']), 5)
        self.assertEqual(json.loads(request.call_args.args[2]['variables'])['after'], 'cursor')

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
