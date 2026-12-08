"""Optional offline Chrome regression; requires Playwright and installed Chrome.

Run with --repo pointing only at the retained synthetic smoke fixture.
"""

import argparse, asyncio, socket, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from e2e.support import Harness
from conftest import fake_codex
from marketmind_orchestrator.ui.app import create_app
from playwright.async_api import async_playwright, expect
import uvicorn


async def probe(repo):
    repo = repo.resolve()
    temporary_roots = (Path(tempfile.gettempdir()).resolve(), Path("/private/tmp"))
    assert any(repo.is_relative_to(root) for root in temporary_roots), (
        "Use an owned temporary synthetic repository"
    )
    assert (
        repo / "src/marketmind/__init__.py"
    ).read_text() == "SYNTHETIC_SOURCE = True\n", "Synthetic fixture required"
    directory = Path(tempfile.mkdtemp(prefix="marketmind-phase9-browser-state-"))
    harness = Harness(repo, directory, fake_codex.__wrapped__(directory))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    harness.settings = harness.settings.model_copy(update={"app_port": port})
    server = None
    task = None
    browser = None
    try:
        await harness.open()
        server = uvicorn.Server(
            uvicorn.Config(
                create_app(harness.app, manage_lifecycle=False),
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
            page = await browser.new_page(viewport={"width": 1440, "height": 1000})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.route(
                "**/*",
                lambda route: (
                    route.continue_()
                    if route.request.url.startswith(f"http://127.0.0.1:{port}/")
                    else route.abort()
                ),
            )
            await page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
            await expect(page.locator("#connection")).to_have_text(
                "participant@example.invalid"
            )
            await page.get_by_role(
                "button", name="Initialize round", exact=True
            ).click()
            await expect(page.locator("#tabs button")).to_have_count(12)
            await page.get_by_role("button", name="Start triage", exact=True).click()
            await expect(page.locator("#stage")).to_have_text(
                "Questions active", timeout=30000
            )
            await page.locator("#tabs button").filter(has_text="Q01").click()
            await page.locator("#message").fill(
                "Review synthetic evidence; chat cannot approve."
            )
            await page.locator("#send").click()
            await expect(page.locator("#messages .assistant")).to_have_count(
                1, timeout=30000
            )
            await expect(page.locator("#messages a")).to_have_count(1)
            await page.get_by_role(
                "button", name="Review / Approve Research", exact=True
            ).click()
            await expect(page.locator("#review-dialog")).to_be_visible()
            assert not harness.app.workflow.get_approvals(1)
            await page.get_by_role(
                "button", name="Confirm approval", exact=True
            ).click()
            await expect(
                page.get_by_role("button", name="Approve Implementation", exact=True)
            ).to_be_visible(timeout=60000)
            await expect(page.locator("#implementation-evidence")).to_contain_text(
                "passed"
            )
            await page.screenshot(
                path="/private/tmp/marketmind-phase9-review.png", full_page=True
            )
            await page.get_by_role(
                "button", name="Approve Implementation", exact=True
            ).click()
            await page.get_by_role(
                "button", name="Confirm approval", exact=True
            ).click()
            try:
                await expect(page.locator("#stage")).to_have_text("Ready for allocation", timeout=30000)
            except AssertionError:
                print("Approval notification:", await page.locator("#notification").inner_text(), flush=True)
                raise
            await page.get_by_role("button", name="Allocation", exact=True).click()
            await expect(page.locator("#allocation-lock")).to_be_visible()
            assert await page.locator("#stage").inner_text() == "Questions active", (
                "Allocation inherited the previous question stage"
            )
            assert "Q01" not in await page.locator("#subtitle").inner_text(), (
                "Allocation inherited the previous question subtitle"
            )
            await page.screenshot(
                path="/private/tmp/marketmind-phase9-allocation-locked.png",
                full_page=True,
            )
            assert len(harness.app.workflow.get_approvals(1)) == 2
            assert not errors, errors
            print(
                "PASS: actual Chrome UI, ten tabs, triage, streamed citations, research confirmation, isolated Codex review, implementation confirmation, allocation lock; no page errors."
            )
            print(
                "Synthetic model requests:",
                len(harness.provider.calls),
                "temporary state:",
                directory,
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
        await harness.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(probe(args.repo))
