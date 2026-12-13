"""Generic headless Playwright Chromium tools for the Strata Fargate agent."""

from pathlib import Path
from typing import Any, Callable, Optional
import boto3

from strands import tool

from agent.tools.artifacts import PRESIGN_EXPIRY_SECONDS
from agent.tools.budget import TaskBudget
from agent.tools.code_tools import _safe_path

MAX_PAGE_CHARS = 6000

_INTERACTIVE_JS = """() => {
  const els = Array.from(document.querySelectorAll('a, button, input, select, textarea, [role="button"]'));
  const out = [];
  for (const el of els) {
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 && rect.height === 0) continue;
    const tag = el.tagName.toLowerCase();
    const id = el.id ? '#' + el.id : '';
    const dt = el.getAttribute('data-test') ? `[data-test="${el.getAttribute('data-test')}"]` : '';
    const name = el.getAttribute('name') ? `[name="${el.getAttribute('name')}"]` : '';
    const sel = id || dt || name || (tag === 'a' && el.getAttribute('href') ? `a[href="${el.getAttribute('href')}"]` : tag);
    const label = (el.innerText || el.value || el.getAttribute('placeholder') || el.getAttribute('aria-label') || '').trim().replace(/\\s+/g, ' ').slice(0, 60);
    const type = el.getAttribute('type') || '';
    out.push(`${tag}${type ? '[' + type + ']' : ''} | "${label}" | selector: ${sel}`);
    if (out.length >= 60) break;
  }
  return out.join('\\n');
}"""


class BrowserSession:
    """Lazy-initialized single Playwright Chromium session, always closed in finally."""

    def __init__(self) -> None:
        self._pw = None
        self._browser = None
        self._page = None

    def page(self):
        if self._page is None:
            from playwright.sync_api import sync_playwright

            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            ctx = self._browser.new_context(viewport={"width": 1280, "height": 900})
            self._page = ctx.new_page()
            self._page.set_default_timeout(20000)
        return self._page

    def close(self) -> None:
        try:
            if self._browser is not None:
                self._browser.close()
        finally:
            self._browser = None
            self._page = None
            if self._pw is not None:
                try:
                    self._pw.stop()
                finally:
                    self._pw = None


def make_browser_tools(
    session: BrowserSession,
    workdir: Path,
    task_id: str,
    bucket: str,
    budget: TaskBudget,
    artifacts_out: list[dict[str, str]],
    s3_client: Any = None,
    region: str = "us-west-2",
) -> list[Callable]:
    """Create generic Playwright browser tools bound to `session` under `budget`."""
    client = s3_client or boto3.client("s3", region_name=region)

    @tool
    @budget.enforce
    def open_url(url: str) -> str:
        """Navigate the browser to a URL (retries once on timeout) and return title and URL.

        Args:
            url: Full http:// or https:// URL to open.
        """
        page = session.page()
        last_err: Optional[Exception] = None
        for _ in range(2):
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=25000)
                return f"Opened: {page.url}\nTitle: {page.title()}"
            except Exception as exc:
                last_err = exc
        return f"Navigation failed for {url}: {last_err}"

    @tool
    @budget.enforce
    def page_text(max_chars: int = MAX_PAGE_CHARS) -> str:
        """Return trimmed visible page text plus a list of interactive elements and CSS selectors.

        Args:
            max_chars: Maximum characters of body text to return (default 6000).
        """
        page = session.page()
        limit = min(max(500, max_chars), MAX_PAGE_CHARS)
        body = (page.inner_text("body") or "").strip()
        if len(body) > limit:
            body = body[:limit] + f"\n... [truncated {len(body) - limit} chars]"
        interactive = page.evaluate(_INTERACTIVE_JS) or "(none)"
        return (
            f"URL: {page.url}\nTitle: {page.title()}\n\n"
            f"--- PAGE TEXT ---\n{body}\n\n"
            f"--- INTERACTIVE ELEMENTS ---\n{interactive}"
        )

    @tool
    @budget.enforce
    def click(selector: str) -> str:
        """Click an element by CSS selector or Playwright text selector (e.g. 'text=Checkout').

        Args:
            selector: CSS selector or Playwright selector string.
        """
        page = session.page()
        page.locator(selector).first.click(timeout=15000)
        page.wait_for_timeout(400)
        return f"Clicked {selector}. Current URL: {page.url}"

    @tool
    @budget.enforce
    def fill(selector: str, value: str) -> str:
        """Fill text into an input or textarea element.

        Args:
            selector: CSS selector for the input field.
            value: Text value to enter.
        """
        page = session.page()
        page.locator(selector).first.fill(value, timeout=15000)
        return f"Filled {selector}"

    @tool
    @budget.enforce
    def press(selector: str, key: str) -> str:
        """Press a keyboard key on an element (e.g. 'Enter', 'Tab').

        Args:
            selector: CSS selector for the target element.
            key: Key name such as 'Enter'.
        """
        page = session.page()
        page.locator(selector).first.press(key, timeout=15000)
        page.wait_for_timeout(400)
        return f"Pressed {key} on {selector}. Current URL: {page.url}"

    @tool
    @budget.enforce
    def wait_for(selector: str, timeout_ms: int = 10000) -> str:
        """Wait until an element matching `selector` is visible on the page.

        Args:
            selector: CSS selector to wait for.
            timeout_ms: Maximum milliseconds to wait (default 10000).
        """
        page = session.page()
        page.locator(selector).first.wait_for(state="visible", timeout=min(timeout_ms, 20000))
        return f"Visible: {selector}"

    @tool
    @budget.enforce
    def extract_table() -> str:
        """Extract structured text from HTML tables or repeated item cards on the current page."""
        page = session.page()
        js = """() => {
          const tables = Array.from(document.querySelectorAll('table'));
          if (tables.length > 0) {
            return tables.slice(0, 3).map(t =>
              Array.from(t.querySelectorAll('tr')).map(r =>
                Array.from(r.querySelectorAll('th,td')).map(c => c.innerText.trim()).join(' | ')
              ).join('\\n')
            ).join('\\n---\\n');
          }
          const cards = Array.from(document.querySelectorAll('article, .inventory_item, .product_pod'));
          if (cards.length > 0) {
            return cards.slice(0, 40).map((c, i) => {
              const star = c.querySelector('.star-rating');
              const rating = star ? star.className : '';
              return `${i + 1}. ${c.innerText.replace(/\\s+/g, ' ').trim()} ${rating}`.trim();
            }).join('\\n');
          }
          return (document.body.innerText || '').slice(0, 4000);
        }"""
        data = (page.evaluate(js) or "").strip()
        if len(data) > MAX_PAGE_CHARS:
            data = data[:MAX_PAGE_CHARS] + "\n... [truncated]"
        return data or "(empty)"

    @tool
    @budget.enforce
    def screenshot(name: str = "screenshot.png") -> str:
        """Capture a screenshot of the current browser page and upload it to S3.

        Args:
            name: Filename ending in .png (default 'screenshot.png').
        """
        page = session.page()
        safe_name = Path(name).name
        if not safe_name.endswith(".png"):
            safe_name += ".png"
        target = _safe_path(workdir, safe_name)
        target.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(target), full_page=True)
        key = f"artifacts/{task_id}/{safe_name}"
        client.upload_file(str(target), bucket, key, ExtraArgs={"ContentType": "image/png"})
        url = client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=PRESIGN_EXPIRY_SECONDS,
        )
        artifacts_out.append({"type": "screenshot", "name": safe_name, "url": url})
        return url

    return [open_url, page_text, click, fill, press, wait_for, extract_table, screenshot]
