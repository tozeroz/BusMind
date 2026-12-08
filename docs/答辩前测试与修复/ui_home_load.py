"""首页真实加载探针：Playwright 注入占位登录态，记录网络、加载提示与首屏可交互耗时。"""
from __future__ import annotations

import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

EVIDENCE = Path(__file__).resolve().parent / "evidence"
requests: list[dict] = []
responses: list[dict] = []
console: list[dict] = []
failed: list[dict] = []

INIT = """
sessionStorage.setItem('busmind_access_token', 'diagnostic-placeholder-token');
sessionStorage.setItem('busmind_current_user', JSON.stringify({username:'diagnostic',nickname:'诊断占位账号',role:'passenger'}));
"""

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 1600, "height": 1000})
    context.add_init_script(INIT)
    page = context.new_page()
    page.set_default_timeout(60000)
    page.on("request", lambda req: requests.append({
        "method": req.method, "url": req.url.split("?")[0], "type": req.resource_type}))
    page.on("response", lambda resp: responses.append({
        "url": resp.url.split("?")[0], "status": resp.status,
        "bytes": len(resp.body()) if "/api/" in resp.url else None}))
    page.on("console", lambda msg: console.append({"type": msg.type, "text": msg.text[:300]}))
    page.on("requestfailed", lambda req: failed.append({
        "url": req.url, "failure": str(req.failure)[:200]}))

    started = time.monotonic()
    page.goto("http://127.0.0.1:5173/home", wait_until="domcontentloaded", timeout=60000)

    page.wait_for_timeout(400)
    overlay_early = page.locator(".map-loading-overlay").count()
    overlay_text = page.locator(".map-loading-overlay").inner_text() if overlay_early else ""
    page.screenshot(path=str(EVIDENCE / "ui-home-loading.png"), full_page=True)

    page.wait_for_selector(".map-mini-toggle", state="visible")
    first_interactive = round(time.monotonic() - started, 2)

    page.locator(".map-mini-toggle").click()
    page.wait_for_selector('input[placeholder="输入当前位置"]', state="visible")
    search_ready = round(time.monotonic() - started, 2)

    overlay_gone = True
    try:
        page.wait_for_selector(".map-loading-overlay", state="detached", timeout=60000)
    except Exception:  # noqa: BLE001
        overlay_gone = False
    map_ready = round(time.monotonic() - started, 2)

    page.wait_for_timeout(1000)
    print("URL:", page.url)
    print("TITLE:", page.title())
    print("first_interactive:", first_interactive, "search_ready:", search_ready, "map_ready:", map_ready)
    print("overlay_early:", overlay_early, overlay_text.replace("\n", " | "))
    body = page.inner_text("body")
    print("BODY:", body[:1200])
    page.screenshot(path=str(EVIDENCE / "ui-home-load.png"), full_page=True)

    api_responses = [r for r in responses if r["bytes"] is not None]
    report = {
        "url": page.url,
        "title": page.title(),
        "first_interactive_seconds": first_interactive,
        "search_ready_seconds": search_ready,
        "map_ready_seconds": map_ready,
        "loading_overlay_visible_at_400ms": bool(overlay_early),
        "loading_overlay_text": overlay_text,
        "loading_overlay_cleared": overlay_gone,
        "body_head": body[:3000],
        "api_responses": api_responses,
        "api_requests": [r for r in requests if "/api/" in r["url"]],
        "request_count": len(requests),
        "failed": failed,
        "console": console[-40:],
    }
    (EVIDENCE / "ui-home-load.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("API:", len(api_responses), "FAILED:", len(failed))
    for r in api_responses:
        print(" ", r["status"], r["bytes"], r["url"])
    print("CONSOLE ERRORS:", [c for c in console if c["type"] in ("error", "warning")][:10])
    browser.close()
