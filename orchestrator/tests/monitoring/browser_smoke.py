"""Optional actual-Chrome monitoring probe; constructs only temporary fake state."""

import asyncio, socket, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import repo_tree, fake_codex
from e2e.support import Harness, expand_round
from monitoring.conftest import configure
from monitoring.test_sdk_ui import MonitoringProvider
from marketmind_orchestrator.ui.app import create_app
from playwright.async_api import async_playwright, expect
import uvicorn


async def probe():
    root = Path(
        tempfile.mkdtemp(prefix="marketmind-phase10-browser-", dir="/private/tmp")
    ).resolve()
    repo = repo_tree.__wrapped__(root)
    expand_round(repo, 1, 2)
    configure(repo, web=True)
    h = Harness(repo, root, fake_codex.__wrapped__(root))
    h.provider = MonitoringProvider()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    h.settings = h.settings.model_copy(update={"app_port": port})
    server = None
    task = None
    browser = None
    try:
        await h.open()
        h.app.monitoring.runtime = h.app.runtime
        await h.activate()
        server = uvicorn.Server(
            uvicorn.Config(
                create_app(h.app, manage_lifecycle=False),
                host="127.0.0.1",
                port=port,
                access_log=False,
                log_level="warning",
            )
        )
        task = asyncio.create_task(server.serve())
        while not server.started:
            await asyncio.sleep(0.05)
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                channel="chrome",
                headless=True,
                args=["--disable-background-networking", "--no-first-run"],
            )
            page = await browser.new_page(viewport={"width": 1440, "height": 1050})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.route(
                "**/*",
                lambda r: (
                    r.continue_()
                    if r.request.url.startswith(f"http://127.0.0.1:{port}/")
                    else r.abort()
                ),
            )
            await page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
            await expect(page.locator("#monitoring-summary")).to_contain_text(
                "No scan recorded"
            )
            await page.get_by_role(
                "button", name="Preview / Enable Monitoring", exact=True
            ).click()
            await expect(page.locator("#review-content")).to_contain_text("PLAN-BACKED")
            assert not h.app.monitoring.store.schedules()
            await page.get_by_role(
                "button", name="Confirm approval", exact=True
            ).click()
            await expect(page.locator("#monitoring-config")).to_contain_text("Enabled")
            await page.locator("#tabs button").filter(has_text="Q01").click()
            await page.get_by_role("button", name="Monitor Now", exact=True).click()
            await expect(page.locator("#question-monitoring-body")).to_contain_text(
                "New no update required", timeout=60000
            )
            assert not h.app.workflow.get_approvals(1)
            assert not await page.locator("#question-monitoring-body script").count()
            await page.screenshot(
                path="/private/tmp/marketmind-phase10-question.png", full_page=True
            )
            before = len(h.provider.calls)
            await page.evaluate("refresh()")
            assert len(h.provider.calls) == before
            await page.get_by_role("button", name="Control", exact=True).click()
            await expect(page.locator("#monitoring-summary")).to_contain_text(
                "Pending AI reviews: 0"
            )
            await page.screenshot(
                path="/private/tmp/marketmind-phase10-control.png", full_page=True
            )
            assert not errors, errors
            print(
                "PASS: actual Chrome monitoring preview, protected activation, Monitor Now, question evidence, safe text, no approvals or inference on refresh; synthetic model calls:",
                len(h.provider.calls),
            )
            await page.unroute_all(behavior="wait")
            await browser.close()
            browser = None
    finally:
        if browser:
            await browser.close()
        if server:
            server.should_exit = True
        if task:
            await task
        await h.close()


if __name__ == "__main__":
    asyncio.run(probe())
