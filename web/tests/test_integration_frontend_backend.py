"""Integration test frontend <-> backend: the real server serves the real page to a headless Chromium (Playwright);
click «Get recommendation», a text appears; click «Get temperature», the reading appears.
Not end-to-end: the LLM is a stub (stub_llm), the MCP tools are SpyTools and the readings go straight into a real Store (no broker).
Needs Playwright (see README)."""
import socket
import threading
import time

import pytest
import uvicorn
from conftest import SpyTools, stub_llm

from app.config import Settings
from app.llm import Recommender
from app.main import create_app
from app.store import Store

playwright = pytest.importorskip("playwright.sync_api")


@pytest.fixture
def base_url():
    store = Store()
    store.add({"temperature": 22.5})
    store.add({"humidity": 45.0})
    settings = Settings()
    app = create_app(store=store, settings=settings, connect=False,
                     recommender=Recommender(settings, tools=SpyTools(), ask=stub_llm))
    with socket.socket() as s:  # free port
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", ws="none"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(5)


def test_click_get_recommendation_shows_text(base_url):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(base_url)
        page.get_by_role("button", name="Get recommendation").click()
        playwright.expect(page.locator("#rec")).to_have_text("Fake tip: all good.")
        playwright.expect(page.locator("#recmeta")).to_contain_text("tools: assess_climate")
        page.get_by_role("button", name="Get temperature").click()
        playwright.expect(page.locator("#now")).to_contain_text("22.5 °C")
        browser.close()
