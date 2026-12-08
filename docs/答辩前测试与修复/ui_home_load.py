"""首页真实加载探针：Playwright 注入占位登录态，记录网络与页面状态。"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

EVIDENCE = Path(__file__).resolve().parent / "evidence"
requests: list[dict] = []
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
    page.on("request", lambda req: requests.append({
        "method": req.method, "url": req.url, "type": req.resource_type}))
    page.on("console", lambda msg: console.append({"type": msg.type, "text": msg.text[:300]}))
    page.on("requestfailed", lambda req: failed.append({
        "url": req.url, "failure": str(req.failure)[:200]}))

    page.goto("http://127.0.0.1:5173/home", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(15000)
    print("URL:", page.url)
    print("TITLE:", page.title())
    body = page.inner_text("body")
    print("BODY:", body[:1800])
    page.screenshot(path=str(EVIDENCE / "ui-home-load.png"), full_page=True)

    api_requests = [r for r in requests if "/api/" in r["url"]]
    report = {
        "url": page.url,
        "title": page.title(),
        "body_head": body[:3000],
        "api_requests": api_requests,
        "request_count": len(requests),
        "failed": failed,
        "console": console[-40:],
    }
    (EVIDENCE / "ui-home-load.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("API REQUESTS:", len(api_requests))
    for r in api_requests:
        print(" ", r["method"], r["url"])
    print("FAILED:", len(failed))
    for f in failed[:10]:
        print(" ", f)
    print("CONSOLE ERRORS:", [c for c in console if c["type"] in ("error", "warning")][:10])
    browser.close()
