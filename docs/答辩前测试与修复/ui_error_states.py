"""前端异常提示：后端离线时的检索与 AI 提示。"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

EVIDENCE = Path(__file__).resolve().parent / "evidence"
INIT = """
sessionStorage.setItem('busmind_access_token', 'diagnostic-placeholder-token');
sessionStorage.setItem('busmind_current_user', JSON.stringify({username:'diagnostic',nickname:'诊断占位账号',role:'passenger'}));
"""
report = {"checks": [], "console": []}

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_init_script(INIT)
    page = ctx.new_page()
    page.on("console", lambda m: report["console"].append(
        {"type": m.type, "text": m.text[:200]}))
    page.goto("http://127.0.0.1:5173/home", wait_until="domcontentloaded")
    page.wait_for_timeout(10000)

    # 后端全部 API 失败
    page.route("**/api/v1/**", lambda route: route.abort("failed"))
    if page.locator(".map-mini-toggle").count():
        page.locator(".map-mini-toggle").click()
        page.wait_for_timeout(600)
    page.locator('input[placeholder="输入当前位置"]').fill("Yishun Int")
    page.wait_for_timeout(500)
    page.locator('input[placeholder="搜索地点、公交站、线路"]').fill("Opp Khatib Stn Exit A")
    page.wait_for_timeout(500)
    page.locator(".search-submit-chip").click()
    page.wait_for_timeout(3500)
    notice = page.locator(".form-tip").all_inner_texts()
    report["checks"].append({"name": "search_backend_offline", "notice": notice,
                             "body": page.inner_text("body")[:800]})
    print("OFFLINE SEARCH:", json.dumps(report["checks"][-1], ensure_ascii=False)[:900])

    # AI 接口失败
    page.locator(".ai-floating-button").click()
    page.wait_for_timeout(600)
    page.locator(".ai-composer input").fill("下一班车多久到")
    page.locator(".ai-composer button[type=submit]").click()
    page.wait_for_timeout(3500)
    messages = page.locator(".map-ai-messages").inner_text()
    report["checks"].append({"name": "ai_backend_offline", "messages": messages[-800:]})
    print("OFFLINE AI:", messages[-500:])
    page.screenshot(path=str(EVIDENCE / "ui-offline-errors.png"), full_page=True)

    (EVIDENCE / "ui-error-states.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    browser.close()
print("done")
