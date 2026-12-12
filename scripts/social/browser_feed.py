"""Read publicly returned feed responses after ordinary scrolling in a fresh browser."""
import json
from urllib.parse import urlsplit
import sources
import facebook

def graphql_posts(text, handle):
    posts = []
    for line in text.splitlines():
        try:
            payload = json.loads(line.removeprefix('for (;;);'))
        except ValueError:
            continue
        html = '<script type="application/json">' + json.dumps(payload).replace('</', '<\\/') + '</script>'
        posts.extend(facebook.parse_public_posts(html, handle))
    return posts

def facebook_feed(handle):
    from playwright.sync_api import sync_playwright
    found, responses = {}, []
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel='chrome', headless=True, chromium_sandbox=True)
        context = browser.new_context(locale='en-US', viewport={'width': 1280, 'height': 1000})
        page = context.new_page()
        page.set_default_timeout(5000)
        def received(response):
            if urlsplit(response.url).hostname in ('www.facebook.com', 'facebook.com') and '/api/graphql' in response.url and len(responses) < 60:
                responses.append(response)
        page.on('response', received)
        try:
            page.goto(sources.FB_PAGE % handle, wait_until='domcontentloaded', timeout=45000)
            page.wait_for_timeout(2500)
            close = page.get_by_role('button', name='Close', exact=True)
            if close.count() and close.first.is_visible():
                close.first.click()
            page.mouse.move(850, 700)
            for attempt in range(8):
                for item in facebook.parse_public_posts(page.content(), handle):
                    found[item['id']] = item
                pending, responses[:] = list(responses), []
                print('facebook scroll %d: %d responses, %d post links' % (attempt, len(pending), page.locator('a[href*="/posts/"],a[href*="/reel/"]').count()), flush=True)
                for response in pending:
                    try:
                        body = response.text()
                        print('facebook feed response: %d bytes, %d story ids' % (len(body), body.count('"post_id"')), flush=True)
                        if len(body) <= 10000000:
                            for item in graphql_posts(body, handle):
                                found[item['id']] = item
                    except Exception:
                        continue
                if len(found) >= 6:
                    break
                page.mouse.wheel(0, 1400)
                page.wait_for_timeout(2000)
            print('facebook browser: %d public stories' % len(found), flush=True)
            return sorted(found.values(), key=lambda x: -x['at'])[:5]
        finally:
            context.close()
            browser.close()
