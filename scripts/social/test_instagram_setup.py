import unittest
from setup_instagram import build_session, SetupError, verification_pending, wait_for_login
from unittest.mock import Mock, AsyncMock, patch

class InstagramSetupTests(unittest.IsolatedAsyncioTestCase):
    def test_challenge_or_login_page_is_not_a_completed_session(self):
        for path in ('/auth_platform/recaptcha/', '/challenge/', '/checkpoint/', '/accounts/login/'):
            self.assertTrue(verification_pending('https://www.instagram.com' + path))
        self.assertFalse(verification_pending('https://www.instagram.com/'))
        self.assertTrue(verification_pending('https://other.example/'))

    async def test_enter_during_verification_never_reads_or_saves_session(self):
        page = Mock()
        page.url = 'https://www.instagram.com/auth_platform/recaptcha/'
        page.is_closed.return_value = False
        context = Mock()
        context.pages = [page]
        with patch('builtins.input', side_effect=['', 'Q']), patch('builtins.print'):
            self.assertIsNone(await wait_for_login(context, page))
        context.cookies.assert_not_called()

    async def test_browser_event_loop_keeps_running_while_user_is_typing(self):
        import asyncio
        import threading
        typing = threading.Event()
        release = threading.Event()
        def delayed_input(prompt):
            typing.set()
            release.wait(timeout=2)
            return 'Q'
        context = Mock()
        page = Mock()
        with patch('builtins.input', side_effect=delayed_input):
            task = asyncio.create_task(wait_for_login(context, page))
            try:
                for _ in range(100):
                    if typing.is_set():
                        break
                    await asyncio.sleep(.001)
                self.assertTrue(typing.is_set())
                self.assertFalse(task.done())
            finally:
                release.set()
            self.assertIsNone(await task)

    async def test_completed_login_returns_session_without_blocking_browser(self):
        page = Mock()
        page.url = 'https://www.instagram.com/'
        page.is_closed.return_value = False
        page.evaluate = AsyncMock(return_value='test-agent')
        context = Mock()
        context.pages = [page]
        context.cookies = AsyncMock(return_value=[{'name': 'sessionid', 'value': 'fake-session', 'domain': '.instagram.com'}, {'name': 'csrftoken', 'value': 'fake-csrf', 'domain': '.instagram.com'}])
        with patch('builtins.input', return_value=''):
            result = await wait_for_login(context, page)
        self.assertIn('sessionid=fake-session', result['cookie'])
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
