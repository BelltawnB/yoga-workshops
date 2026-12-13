"""Render studio pages with a headless browser (handles JavaScript booking widgets)
and find the sub-pages most likely to list workshops/events."""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

KEYWORDS = re.compile(
    r"workshop|event|special|retreat|training|immersion|series|course|calendar|"
    r"sound.?bath|kirtan|intensive|masterclass|teacher.?training|ytt|"
    r"veranstaltung|kurse|termine|ausbildung",   # German
    re.I,
)
BOOKING_HOSTS = (
    "mindbodyonline.com", "mindbody.io", "momence.com", "wellnessliving.com",
    "arketa.co", "punchpass.com", "walla.app", "eventbrite.com", "offeringtree.com",
    "bsport.io", "eversports", "glofox.com", "marianatek.com", "teamup.com",
)


class Browser:
    """Thin wrapper so the rest of the code doesn't depend on Playwright directly."""

    def __init__(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch()
        self._ctx = self._browser.new_context(
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
            locale="en-US",
        )

    def get(self, url: str, timeout_ms: int = 30000) -> tuple[str, list[tuple[str, str]]]:
        """Return (visible text, [(link_text, absolute_url)]) for a page."""
        page = self._ctx.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            try:
                page.wait_for_load_state("networkidle", timeout=12000)
            except Exception:
                pass  # some pages never go idle; use what we have
            # Text inside booking-widget iframes (Mindbody, Momence etc.)
            text = page.inner_text("body")
            for frame in page.frames[1:]:
                try:
                    t = frame.inner_text("body", timeout=3000)
                    if t and len(t) > 200:
                        text += "\n\n[embedded widget]\n" + t
                except Exception:
                    continue
            links = page.eval_on_selector_all(
                "a[href]", "els => els.map(e => [e.innerText.trim(), e.href])")
            return text, [(t or "", urljoin(url, h)) for t, h in links]
        finally:
            page.close()

    def close(self):
        self._browser.close()
        self._pw.stop()


def pick_event_links(base_url: str, links: list[tuple[str, str]], limit: int) -> list[str]:
    """Choose sub-pages that probably list workshops: same site or a booking platform,
    with a workshop/event keyword in the link text or URL."""
    base_host = urlparse(base_url).netloc.replace("www.", "")
    scored: dict[str, int] = {}
    for text, href in links:
        if re.search(r"/export/|\.ics($|\?)|/login|/signin|/cart", href, re.I):
            continue
        if not href.startswith("http") or href.split("#")[0].rstrip("/") == base_url.rstrip("/"):
            continue
        host = urlparse(href).netloc.replace("www.", "")
        same_site = host == base_host
        booking = any(b in host for b in BOOKING_HOSTS)
        if not (same_site or booking):
            continue
        score = 0
        if KEYWORDS.search(text):
            score += 3
        if KEYWORDS.search(urlparse(href).path):
            score += 2
        if booking:
            score += 2  # booking platforms usually hold the workshop listings
        if KEYWORDS.search(href):
            score += 1
        if score >= 2:
            key = href.split("#")[0]
            scored[key] = max(scored.get(key, 0), score)
    return [u for u, _ in sorted(scored.items(), key=lambda kv: -kv[1])][:limit]
