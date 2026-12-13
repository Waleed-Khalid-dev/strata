"""Generic headless Playwright Chromium tools for the Strata Fargate agent."""

from concurrent.futures import ThreadPoolExecutor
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
    """Lazy-initialized single Playwright Chromium session pinned to one dedicated worker thread."""

    def __init__(self) -> None:
        self._executor: Optional[ThreadPoolExecutor] = None
        self._pw = None
        self._browser = None
        self._page = None

    def _ensure_page(self):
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

    @property
    def has_page(self) -> bool:
        return self._page is not None

    def run(self, fn: Callable[[Any], Any]) -> Any:
        """Execute `fn(page)` on the dedicated Playwright thread."""
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="strata-pw")
        return self._executor.submit(lambda: fn(self._ensure_page())).result()

    def capture_jpeg_bytes(self, quality: int = 65) -> Optional[bytes]:
        """Capture fast viewport JPEG bytes for real-time live streaming."""
        if self._page is None or self._executor is None:
            return None
        try:
            return self.run(lambda page: page.screenshot(type="jpeg", quality=quality, full_page=False))
        except Exception:
            return None

    def capture_png_bytes(self) -> Optional[bytes]:
        """Capture PNG bytes of the active browser page for Telegram help/proof photos."""
        if self._page is None or self._executor is None:
            return None
        try:
            return self.run(lambda page: page.screenshot(type="png", full_page=False))
        except Exception:
            return None

    def current_url(self) -> str:
        if self._page is None or self._executor is None:
            return ""
        try:
            return str(self.run(lambda page: page.url) or "")
        except Exception:
            return ""

    def execute_human_action(self, cmd: dict[str, Any]) -> str:
        """Execute an interactive browser action sent by the human from the Live Browser Viewer."""
        action = str(cmd.get("action", "")).lower()

        def _op(page):
            if action == "click":
                x = max(0, min(1280, float(cmd.get("x", 0))))
                y = max(0, min(900, float(cmd.get("y", 0))))
                page.mouse.click(x, y)
                page.wait_for_timeout(350)
                return f"Human clicked ({int(x)}, {int(y)})"
            if action == "type":
                text = str(cmd.get("text", ""))
                if text:
                    page.keyboard.type(text, delay=15)
                return f"Human typed {len(text)} chars"
            if action == "press":
                key = str(cmd.get("key", "Enter"))
                page.keyboard.press(key)
                page.wait_for_timeout(300)
                return f"Human pressed {key}"
            if action == "scroll":
                dy = float(cmd.get("dy", 450))
                page.mouse.wheel(0, dy)
                page.wait_for_timeout(200)
                return f"Human scrolled {int(dy)}px"
            if action == "goto":
                url = str(cmd.get("url", "")).strip()
                if url and not url.startswith(("http://", "https://")):
                    url = "https://" + url
                if url:
                    page.goto(url, wait_until="domcontentloaded", timeout=20000)
                return f"Human navigated to {page.url}"
            if action == "back":
                page.go_back(timeout=10000)
                return f"Human went back to {page.url}"
            return f"Ignored unknown action: {action}"

        return str(self.run(_op))

    def _close_on_worker(self) -> None:
        try:
            if self._browser is not None:
                self._browser.close()
        except Exception:
            pass
        finally:
            self._browser = None
            self._page = None
            if self._pw is not None:
                try:
                    self._pw.stop()
                except Exception:
                    pass
                finally:
                    self._pw = None

    def close(self) -> None:
        if self._executor is None:
            return
        try:
            self._executor.submit(self._close_on_worker).result(timeout=15)
        except Exception:
            pass
        finally:
            self._executor.shutdown(wait=False)
            self._executor = None


def make_browser_tools(
    session: BrowserSession,
    workdir: Path,
    task_id: str,
    bucket: str,
    budget: TaskBudget,
    artifacts_out: list[dict[str, str]],
    s3_client: Any = None,
    region: str = "us-west-2",
    on_frame: Optional[Callable[[str], None]] = None,
) -> list[Callable]:
    """Create generic Playwright browser tools bound to `session` under `budget`."""
    client = s3_client or boto3.client("s3", region_name=region)

    def _emit(note: str) -> None:
        if on_frame is not None:
            try:
                on_frame(note)
            except Exception:
                pass

    @tool
    @budget.enforce
    def open_url(url: str) -> str:
        """Navigate the browser to a URL (retries once on timeout) and return title and URL.

        Args:
            url: Full http:// or https:// URL to open.
        """
        def _op(page):
            last_err: Optional[Exception] = None
            for _ in range(2):
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=25000)
                    return f"Opened: {page.url}\nTitle: {page.title()}"
                except Exception as exc:
                    last_err = exc
            return f"Navigation failed for {url}: {last_err}"

        out = session.run(_op)
        _emit(f"Opened {url}")
        return out

    @tool
    @budget.enforce
    def page_text(max_chars: int = MAX_PAGE_CHARS) -> str:
        """Return trimmed visible page text plus a list of interactive elements and CSS selectors.

        Args:
            max_chars: Maximum characters of body text to return (default 6000).
        """
        def _op(page):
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

        return session.run(_op)

    @tool
    @budget.enforce
    def click(selector: str) -> str:
        """Click an element by CSS selector or Playwright text selector (e.g. 'text=Checkout').

        Args:
            selector: CSS selector or Playwright selector string.
        """
        def _op(page):
            page.locator(selector).first.click(timeout=15000)
            page.wait_for_timeout(400)
            return f"Clicked {selector}. Current URL: {page.url}"

        out = session.run(_op)
        _emit(f"Clicked {selector}")
        return out

    @tool
    @budget.enforce
    def fill(selector: str, value: str) -> str:
        """Fill text into an input or textarea element.

        Args:
            selector: CSS selector for the input field.
            value: Text value to enter.
        """
        def _op(page):
            page.locator(selector).first.fill(value, timeout=15000)
            return f"Filled {selector}"

        out = session.run(_op)
        _emit(f"Filled {selector}")
        return out

    @tool
    @budget.enforce
    def press(selector: str, key: str) -> str:
        """Press a keyboard key on an element (e.g. 'Enter', 'Tab').

        Args:
            selector: CSS selector for the target element.
            key: Key name such as 'Enter'.
        """
        def _op(page):
            page.locator(selector).first.press(key, timeout=15000)
            page.wait_for_timeout(400)
            return f"Pressed {key} on {selector}. Current URL: {page.url}"

        out = session.run(_op)
        _emit(f"Pressed {key} on {selector}")
        return out

    @tool
    @budget.enforce
    def wait_for(selector: str, timeout_ms: int = 10000) -> str:
        """Wait until an element matching `selector` is visible on the page.

        Args:
            selector: CSS selector to wait for.
            timeout_ms: Maximum milliseconds to wait (default 10000).
        """
        def _op(page):
            page.locator(selector).first.wait_for(state="visible", timeout=min(timeout_ms, 20000))
            return f"Visible: {selector}"

        return session.run(_op)

    @tool
    @budget.enforce
    def extract_table() -> str:
        """Extract structured text from HTML tables or repeated item cards on the current page."""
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

        def _op(page):
            data = (page.evaluate(js) or "").strip()
            if len(data) > MAX_PAGE_CHARS:
                data = data[:MAX_PAGE_CHARS] + "\n... [truncated]"
            return data or "(empty)"

        return session.run(_op)

    @tool
    @budget.enforce
    def screenshot(name: str = "screenshot.png") -> str:
        """Capture a screenshot of the current browser page and upload it to S3.

        Args:
            name: Filename ending in .png (default 'screenshot.png').
        """
        safe_name = Path(name).name
        if not safe_name.endswith(".png"):
            safe_name += ".png"
        target = _safe_path(workdir, safe_name)
        target.parent.mkdir(parents=True, exist_ok=True)
        session.run(lambda page: page.screenshot(path=str(target), full_page=True))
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
