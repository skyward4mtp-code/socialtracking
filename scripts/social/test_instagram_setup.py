import unittest
from setup_instagram import build_session, SetupError

class InstagramSetupTests(unittest.TestCase):
    def test_only_instagram_session_cookies_are_exported(self):
        cookies = [{'name': 'sessionid', 'value': 'fake-session', 'domain': '.instagram.com'},
                   {'name': 'csrftoken', 'value': 'fake-csrf', 'domain': '.instagram.com'},
                   {'name': 'unrelated', 'value': 'private', 'domain': '.instagram.com'},
                   {'name': 'sessionid', 'value': 'other-site', 'domain': 'other.example'}]
        result = build_session(cookies, 'test-agent')
        self.assertIn('sessionid=fake-session', result['cookie'])
        self.assertNotIn('private', result['cookie'])
        self.assertNotIn('other-site', result['cookie'])

    def test_logged_out_session_is_rejected(self):
        with self.assertRaises(SetupError):
            build_session([], 'test-agent')
