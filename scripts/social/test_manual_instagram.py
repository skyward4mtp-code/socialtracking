import unittest
from save_instagram_session import manual_session
from setup_instagram import SetupError

class ManualInstagramTests(unittest.TestCase):
    def test_accepts_only_two_scoped_cookie_values(self):
        session = manual_session('sessionid=123%3Afake%3Avalue', 'csrf-fake', 'test-agent')
        self.assertEqual(session['cookie'], 'csrftoken=csrf-fake; sessionid=123%3Afake%3Avalue')
        self.assertEqual(session['ua'], 'test-agent')

    def test_rejects_whole_cookie_headers_or_empty_fields(self):
        for value in ['', 'one; unrelated=two', 'one\r\nOther: two']:
            with self.assertRaises(SetupError):
                manual_session(value, 'csrf-fake')
