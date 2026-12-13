import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import collect

class CollectionTests(unittest.TestCase):
    def test_facebook_alias_migration_keeps_fresh_snapshot_once(self):
        title = 'Same Facebook story with enough text to identify the legacy cached alias safely'
        previous = {'postsAt': collect.iso(100), 'posts': [{'url': 'old-alias', 'at': collect.iso(10), 'title': title, 'likes': 10}]}
        current = [{'id': 'story-1', 'url': 'new-alias', 'at': collect.iso(10), 'title': title, 'likes': 20}]
        rows = collect.merge_post_snapshots(current, previous, 200)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['likes'], 20)
        self.assertFalse(rows[0]['stale'])

    def test_stable_story_id_merges_changed_permalink(self):
        previous = {'posts': [{'id': '1', 'url': 'old', 'at': collect.iso(10)}]}
        rows = collect.merge_post_snapshots([{'id': '1', 'url': 'new', 'at': collect.iso(10)}], previous, 200)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['url'], 'new')

    def test_browser_subset_does_not_discard_new_main_page_story(self):
        newest = {'id': 'new', 'at': 100, 'url': 'new', 'text': 'new'}
        older = [{'id': str(i), 'at': i, 'url': str(i), 'text': str(i)} for i in range(1, 6)]
        with patch.dict(collect.os.environ, {'SOCIAL_BROWSER': '1'}), \
             patch.object(collect.sources, 'http_get', return_value=(200, 'page')), \
             patch.object(collect.sources, 'parse_fb_page', return_value={'followers': 100}), \
             patch.object(collect.facebook, 'parse_public_posts', return_value=[newest]), \
             patch.object(collect.facebook, 'expand_public_posts', return_value=[newest] + older[-4:]), \
             patch('browser_feed.facebook_feed', return_value=older) as browser:
            previous = {'posts': [{'id': str(i), 'url': str(i), 'at': collect.iso(i)} for i in range(1, 6)]}
            result = collect.read_platform('facebook', previous, 200)
        browser.assert_called_once()
        self.assertEqual(result['posts'][0]['id'], 'new')
        self.assertEqual(len(result['posts']), 5)

    def test_partial_read_retains_missing_posts_with_original_timestamp(self):
        previous = {'postsAt': '2026-01-01T00:00:00+00:00', 'posts': [{'url': 'https://www.facebook.com/skywardmtp/posts/old', 'at': '2025-12-31T00:00:00+00:00', 'likes': 10}]}
        current = [{'url': 'https://www.facebook.com/skywardmtp/posts/new', 'at': '2026-01-01T00:00:00+00:00', 'likes': 20}]
        rows = collect.merge_post_snapshots(current, previous, 1767312000)
        self.assertEqual(len(rows), 2)
        self.assertFalse(rows[0]['stale'])
        self.assertTrue(rows[1]['stale'])
        self.assertEqual(rows[1]['observedAt'], previous['postsAt'])
    def test_unknown_interactions_remain_unknown(self):
        rows = collect.converted_posts('threads', [{'at': 1000, 'url': 'https://www.threads.com/@skyward.about.mtp/post/a', 'likes': 2, 'replies': 3, 'reposts': 1, 'quotes': 0}])
        self.assertIsNone(rows[0]['shares'])

    def test_history_and_previous_metrics_survive_fetch_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / 'history.sqlite'
            output = Path(folder) / 'data.json'
            def success(platform, previous, now):
                return {'id': platform, 'followers': 12, 'rounded': False, 'updatedAt': collect.iso(now), 'posts': [], 'state': 'ready'}
            with patch.object(collect, 'read_platform', success):
                collect.collect(db, output)
            with patch.object(collect, 'read_platform', side_effect=collect.sources.SocialError('failure')):
                collect.collect(db, output)
            body = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(len(body['accounts']), 5)
            for item in body['accounts']:
                self.assertEqual(item['followers'], 12)
                self.assertEqual(item['state'], 'stale')
                self.assertEqual(len(item['history']), 1)
                self.assertNotIn('sessionFingerprint', item)

if __name__ == '__main__':
    unittest.main()
