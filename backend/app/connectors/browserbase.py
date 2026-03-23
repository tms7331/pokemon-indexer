from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator


def env_flag(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


@contextmanager
def browserbase_page(source_name: str) -> Iterator[object]:
    try:
        from browserbase import Browserbase
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            f"Browserbase {source_name} sync requires optional browser dependencies. "
            "Run `uv sync --extra browser` in backend/."
        ) from exc

    api_key = os.environ.get("BROWSERBASE_API_KEY")
    project_id = os.environ.get("BROWSERBASE_PROJECT_ID")
    region = os.environ.get("BROWSERBASE_REGION", "us-west-2")
    use_proxies = env_flag("BROWSERBASE_USE_PROXIES", False)
    solve_captchas = env_flag("BROWSERBASE_SOLVE_CAPTCHAS", True)
    if not api_key:
        raise RuntimeError(f"Set BROWSERBASE_API_KEY before running `pokemon-index sync-{source_name}`.")

    bb = Browserbase(api_key=api_key)
    session = bb.sessions.create(
        project_id=project_id or None,
        proxies=True if use_proxies else None,
        region=region,
        keep_alive=False,
        timeout=900,
        browser_settings={
            "recordSession": True,
            "logSession": True,
            "solveCaptchas": solve_captchas,
        },
    )
    playwright = sync_playwright().start()
    browser = playwright.chromium.connect_over_cdp(session.connect_url)
    context = browser.contexts[0] if browser.contexts else browser.new_context()
    page = context.pages[0] if context.pages else context.new_page()
    page.set_default_timeout(45_000)
    try:
        yield page
    finally:
        browser.close()
        playwright.stop()
