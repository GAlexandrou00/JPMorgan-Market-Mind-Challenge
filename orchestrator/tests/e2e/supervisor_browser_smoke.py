"""Optional headless Chrome supervisor smoke; creates only synthetic temp state.

Run: PYTHONPATH=src .venv/bin/python tests/e2e/supervisor_browser_smoke.py
No real account, inference, approval, forecasting checkout or port 8765 is used.
"""

import asyncio
import socket
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import repo_tree
from test_supervisor import rig, protected
from marketmind_orchestrator.forecast_repository import GitForecastRepository
from marketmind_orchestrator.runtime.application import Application
from marketmind_orchestrator.ui.app import create_app
from playwright.async_api import async_playwright, expect
import uvicorn


async def probe():
    directory = Path(tempfile.mkdtemp(prefix="marketmind-supervisor-smoke-"))
    repository = repo_tree.__wrapped__(directory)
    app = rig.__wrapped__(GitForecastRepository(repository), directory)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    app.settings = app.settings.model_copy(update={"app_port": port})
    app.store.put(
        "account",
        dict(
            connected=True,
            email="synthetic@example.invalid",
            scopes=["chatgpt.tokens.use.direct"],
        ),
    )
    app.launch = Application.launch.__get__(app, Application)
    before = protected(app)
    workflow = app.workflow.get_snapshot(1)
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(app, manage_lifecycle=False),
            host="127.0.0.1",
            port=port,
            access_log=False,
            log_level="warning",
        )
    )
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.05)
    url = f"http://127.0.0.1:{port}"
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                channel="chrome",
                headless=True,
                args=["--disable-background-networking", "--no-first-run"],
            )
            try:
                page = await browser.new_page(viewport={"width": 1440, "height": 1050})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                await page.route(
                    "**/*",
                    lambda route: (
                        route.continue_()
                        if route.request.url.startswith(url + "/")
                        else route.abort()
                    ),
                )
                await page.goto(url, wait_until="networkidle")
                await expect(page.locator("#model")).to_have_value("gpt-6.1-sol")
                await expect(page.locator("#supervisor-model")).to_have_value(
                    "gpt-6-astra"
                )
                await page.screenshot(
                    path=str(directory / "initial-dashboard.png"), full_page=True
                )
                print(
                    "Rendered controls:",
                    await page.get_by_role("button").all_text_contents(),
                    flush=True,
                )
                print(
                    "Inspection screenshot:",
                    directory / "initial-dashboard.png",
                    flush=True,
                )
                await page.get_by_role(
                    "button", name="Run Supervisor Review", exact=True
                ).click()
                await expect(page.locator("#supervisor-summary")).to_contain_text(
                    "9/10 research-ready", timeout=60000
                )
                await page.screenshot(
                    path=str(directory / "dashboard.png"), full_page=True
                )
                await page.get_by_role(
                    "button", name="Run supervisor follow-ups", exact=True
                ).click()
                await expect(page.locator("#supervisor-summary")).to_contain_text(
                    "STALE", timeout=30000
                )
                await (
                    page.locator("#supervisor-questions button")
                    .filter(has_text="Q02")
                    .click()
                )
                await expect(
                    page.locator("#messages .supervisor-message .speaker")
                ).to_have_text("Astra supervisor")
                await expect(page.locator("#messages .speaker").last).to_have_text(
                    "Sol question agent"
                )
                await expect(page.locator("#messages .message-body").last).to_have_text(
                    "Neutral research answer"
                )
                await page.locator("#messages").evaluate(
                    "(e)=>{window.savedMessage=e.firstChild}"
                )
                await page.wait_for_timeout(5500)
                assert await page.locator("#messages").evaluate(
                    "(e)=>e.firstChild===window.savedMessage"
                )
                assert await page.locator("#messages .supervisor-message").count() == 1
                await page.screenshot(
                    path=str(directory / "question-chat.png"), full_page=True
                )
                assert not errors, errors
                assert protected(app) == before
                assert app.workflow.get_snapshot(1) == workflow
                assert not app.workflow.get_approvals(1)
                print(
                    "PASS: dashboard, account catalog defaults, exact instruction/reply, actor labels, stale status, duplicate protection and stable polling; no official writes or approvals."
                )
                print("Synthetic screenshots/state:", directory)
            finally:
                await browser.close()
    finally:
        server.should_exit = True
        await task
        await app.close()


if __name__ == "__main__":
    asyncio.run(probe())
