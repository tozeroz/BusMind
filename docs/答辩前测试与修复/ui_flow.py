"""首页真实交互链路：检索 -> 推荐列表 -> 路线详情 -> AI 助手多轮。

使用 Playwright + 本机 Chrome，通过 add_init_script 注入占位登录态。
仅用于前端展示层验证，不代表真实账号登录成功。
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

EVIDENCE = Path(__file__).resolve().parent / "evidence"
EVIDENCE.mkdir(exist_ok=True)
INIT = """
sessionStorage.setItem('busmind_access_token', 'diagnostic-placeholder-token');
sessionStorage.setItem('busmind_current_user', JSON.stringify({username:'diagnostic',nickname:'诊断占位账号',role:'passenger'}));
"""

report: dict = {"steps": [], "api": [], "console": [], "failed": []}


def step(name: str, detail: dict) -> None:
    report["steps"].append({"name": name, **detail})
    print(f"[STEP] {name}: {json.dumps(detail, ensure_ascii=False)[:500]}", flush=True)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 1600, "height": 1000})
    context.add_init_script(INIT)
    page = context.new_page()
    page.set_default_timeout(120000)

    def on_response(resp):
        if "/api/" in resp.url:
            entry = {"url": resp.url.split("?")[0], "status": resp.status,
                     "ms": round(resp.request.timing.get("responseEnd", 0), 1)}
            try:
                body = resp.body()
                entry["bytes"] = len(body)
            except Exception:
                entry["bytes"] = None
            report["api"].append(entry)

    page.on("response", on_response)
    page.on("console", lambda m: report["console"].append(
        {"type": m.type, "text": m.text[:300]}))
    page.on("requestfailed", lambda r: report["failed"].append(
        {"url": r.url, "failure": str(r.failure)[:200]}))

    ai_payloads = []
    page.on("request", lambda r: ai_payloads.append(r.post_data)
            if "/api/v1/ai/travel" in r.url else None)

    page.goto("http://127.0.0.1:5173/home", wait_until="domcontentloaded")
    page.wait_for_timeout(12000)
    step("home_loaded", {"url": page.url, "body": page.inner_text("body")[:300]})

    # 展开检索面板
    if page.locator(".map-mini-toggle").count():
        page.locator(".map-mini-toggle").click()
        page.wait_for_timeout(800)
    step("search_panel_open", {
        "start_input": page.locator('input[placeholder="输入当前位置"]').count(),
        "end_input": page.locator('input[placeholder="搜索地点、公交站、线路"]').count(),
    })

    page.locator('input[placeholder="输入当前位置"]').fill("Yishun Int")
    page.wait_for_timeout(1200)
    page.locator('input[placeholder="搜索地点、公交站、线路"]').fill("Opp Khatib Stn Exit A")
    page.wait_for_timeout(1200)
    page.screenshot(path=str(EVIDENCE / "ui-search-before.png"), full_page=True)

    started = time.monotonic()
    page.locator(".search-submit-chip").click()
    try:
        page.wait_for_selector(".route-results-popup", timeout=180000)
        popup_shown = True
    except Exception as exc:  # noqa: BLE001
        popup_shown = False
        report["search_error"] = str(exc)[:300]
    elapsed = round(time.monotonic() - started, 2)
    page.wait_for_timeout(1000)
    body_after = page.inner_text("body")
    route_items = page.locator(".route-result-item").count()
    step("search_finished", {
        "popup_shown": popup_shown, "seconds": elapsed,
        "route_items": route_items,
        "notice": body_after[:600],
    })
    page.screenshot(path=str(EVIDENCE / "ui-search-results.png"), full_page=True)

    if route_items:
        first_title = page.locator(".route-result-item strong").first.inner_text()
        page.locator(".route-result-action").first.click()
        page.wait_for_timeout(1500)
        step("route_detail", {
            "first_title": first_title,
            "detail_visible": page.locator(".selected-route-detail-card").count(),
            "body": page.inner_text("body")[:900],
        })
        page.screenshot(path=str(EVIDENCE / "ui-route-detail.png"), full_page=True)

    # AI 面板
    page.locator(".ai-floating-button").click()
    page.wait_for_timeout(800)
    step("ai_panel_open", {
        "panel": page.locator(".map-ai-card").count(),
        "quick_prompts": page.locator(".ai-quick-prompts button").all_inner_texts(),
    })

    ai_started = time.monotonic()
    page.locator(".ai-quick-prompts button", has_text="不太挤").first.click()
    page.wait_for_timeout(1000)
    try:
        page.wait_for_function(
            "() => !document.querySelector('.ai-composer button.primary-button')"
            "?.textContent.includes('\u53d1\u9001\u4e2d')",
            timeout=120000)
    except Exception:
        pass
    page.wait_for_timeout(1500)
    ai_text = page.locator(".map-ai-messages").inner_text() if page.locator(".map-ai-messages").count() else ""
    card_text = page.locator(".ai-route-result").inner_text() if page.locator(".ai-route-result").count() else ""
    step("ai_first_answer", {
        "seconds": round(time.monotonic() - ai_started, 2),
        "messages": ai_text[-1200:],
        "route_card": card_text[:500],
        "request_payload": ai_payloads[-1] if ai_payloads else None,
    })
    page.screenshot(path=str(EVIDENCE / "ui-ai-first.png"), full_page=True)

    # 为什么推荐
    if page.locator(".ai-route-result button", has_text="为什么推荐").count():
        page.locator(".ai-route-result button", has_text="为什么推荐").first.click()
        page.wait_for_timeout(9000)
        explain_text = page.locator(".map-ai-messages").inner_text()
        step("ai_explain", {"request_payload": ai_payloads[-1] if ai_payloads else None,
                            "messages_tail": explain_text[-900:]})
        page.screenshot(path=str(EVIDENCE / "ui-ai-explain.png"), full_page=True)

    # 换一条
    if page.locator(".ai-route-result button", has_text="换一条").count():
        page.locator(".ai-route-result button", has_text="换一条").first.click()
        page.wait_for_timeout(9000)
        next_text = page.locator(".map-ai-messages").inner_text()
        next_card = page.locator(".ai-route-result").inner_text() if page.locator(".ai-route-result").count() else ""
        step("ai_next", {"request_payload": ai_payloads[-1] if ai_payloads else None,
                         "messages_tail": next_text[-700:], "route_card": next_card[:400]})
        page.screenshot(path=str(EVIDENCE / "ui-ai-next.png"), full_page=True)

    report["ai_payloads"] = ai_payloads
    (EVIDENCE / "ui-flow.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    browser.close()
print("done")
