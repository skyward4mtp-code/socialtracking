import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import collect

class CollectionTests(unittest.TestCase):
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
