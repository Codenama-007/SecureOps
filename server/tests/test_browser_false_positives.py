"""Offline tests for Priority 2: false positives in browser checks."""

from types import SimpleNamespace

from tools.browser.agent import BrowserAgent, TestAccount
from tools.browser.checks import check_admin_routes
from tools.browser.planner import RuleBasedPlanner
from tools.frontend.models import CrawlData, Finding


def test_spa_200_for_every_path_produces_no_admin_finding():
    """An SPA returning 200 with identical shell for every path must produce no admin finding."""

    class _FakeResp:
        def __init__(self, status=200):
            self.status = status

    class _FakePage:
        def __init__(self):
            self.url = "https://api.example.com/"

        def goto(self, url, **kwargs):
            self.url = url
            return _FakeResp(200)

        def title(self):
            return "My SPA"

        def inner_text(self, selector):
            return "Welcome to My SPA"

        def content(self):
            return "<html><body>Welcome to My SPA</body></html>"

        def close(self):
            pass

    class _FakeContext:
        def new_page(self):
            return _FakePage()

    findings = check_admin_routes(_FakeContext(), ["https://api.example.com/admin"])
    assert findings == []


def test_login_without_marker_blocks_idor_and_session_checks():
    """Login without a configured marker must return False and not mark account authenticated."""

    class _FakeLocator:
        def __init__(self, count_val=1):
            self._count = count_val
            self.first = self

        def count(self):
            return self._count

        def fill(self, val):
            pass

        def click(self):
            pass

        def press(self, key):
            pass

    class _FakePage:
        url = "https://api.example.com/login"

        def goto(self, url, **kwargs):
            pass

        def locator(self, selector):
            return _FakeLocator(1)

        def wait_for_load_state(self, state, **kwargs):
            pass

        def query_selector(self, sel):
            return None

        def content(self):
            return "<html><body>Login failed</body></html>"

        def close(self):
            pass

    class _FakeContext:
        def new_page(self):
            return _FakePage()

    acct = TestAccount(label="A", username="a@example.com", password="pw")
    ok = BrowserAgent._perform_login(_FakeContext(), "https://api.example.com/login", acct)
    assert ok is False


def test_no_logout_request_when_no_logout_control_exists():
    """_perform_logout must not navigate to /logout when no logout control exists on the page."""
    visited: list[str] = []

    class _EmptyLocator:
        first = None

        def count(self):
            return 0

    class _FakePage:
        def goto(self, url, **kwargs):
            visited.append(url)

        def locator(self, selector):
            return _EmptyLocator()

        def get_by_role(self, role, **kwargs):
            return _EmptyLocator()

        def get_by_text(self, text, **kwargs):
            return _EmptyLocator()

        def close(self):
            pass

    class _FakeContext:
        def new_page(self):
            return _FakePage()

    BrowserAgent._perform_logout(_FakeContext(), "https://api.example.com")
    assert not any("/logout" in u for u in visited)


def test_homepage_is_never_an_idor_candidate():
    """_extract_resource_urls must not add finding locations starting with http (e.g. homepage)."""
    findings = [
        Finding(
            id="FE-001",
            category="A01",
            severity="low",
            confidence="confirmed",
            location="https://api.example.com/",
            evidence="e",
            description="d",
            remediation="r",
        )
    ]
    crawl = CrawlData(url="https://api.example.com", final_url="https://api.example.com", resource_urls=["https://api.example.com/api/orders/1"])
    urls = RuleBasedPlanner._extract_resource_urls("https://api.example.com", crawl, findings)
    assert "https://api.example.com/" not in urls
    assert urls == ["https://api.example.com/api/orders/1"]
