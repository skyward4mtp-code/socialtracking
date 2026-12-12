import json
import unittest
import facebook

def story(owner='skywardmtp'):
    return {'post_id': '123', 'creation_time': 1700000000,
            'permalink_url': f'https://www.facebook.com/{owner}/posts/123?tracking=removed',
            'actors': [{'url': 'https://www.facebook.com/' + owner}],
            'comet_sections': {'content': {'story': {'comet_sections': {'message': {'story': {'message': {'text': 'Skyward post'}}}}}},
                               'feedback': {'story': {'reaction_count': {'count': 2417}, 'share_count': {'count': 5},
                                                      'comment_rendering_instance': {'comments': {'total_count': 59}},
                                                      'comments': [{'reaction_count': {'count': 99999}, 'share_count': {'count': 99999}}]}}}}

def page(items):
    return '<script type="application/json">' + json.dumps({'nested': items}) + '</script>'

class PublicFacebookTests(unittest.TestCase):
    def test_counts_belong_to_post_not_comments(self):
        posts = facebook.parse_public_posts(page([story()]), 'skywardmtp')
        self.assertEqual(len(posts), 1)
        self.assertEqual((posts[0]['reactions'], posts[0]['comments'], posts[0]['shares']), (2417, 59, 5))
        self.assertEqual(posts[0]['url'], 'https://www.facebook.com/skywardmtp/posts/123')

    def test_other_authors_and_duplicates_are_excluded(self):
        posts = facebook.parse_public_posts(page([story(), story(), story('someone-else')]), 'skywardmtp')
        self.assertEqual(len(posts), 1)

    def test_missing_counters_remain_unknown(self):
        item = story()
        del item['comet_sections']['feedback']['story']['comment_rendering_instance']
        self.assertIsNone(facebook.parse_public_posts(page([item]), 'skywardmtp')[0]['comments'])

    def test_plugin_header_is_not_a_post(self):
        self.assertEqual(facebook.parse_public_posts('<h1>Skyward</h1><p>15K followers</p>', 'skywardmtp'), [])
