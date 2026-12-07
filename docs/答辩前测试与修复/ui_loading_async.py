"""异步版加载态验证：路由延迟 2 秒，捕获“检索中/发送中”。"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from playwright.async_api import async_playwright

EVIDENCE = Path(__file__).resolve().parent / "evidence"
recommendation = json.loads((EVIDENCE / "recommendation-comfort.json").read_text(encoding="utf-8"))
INIT = """
sessionStorage.setItem('busmind_access_token', 'diagnostic-placeholder-token');
sessionStorage.setItem('busmind_current_user', JSON.stringify({username:'diagnostic',nickname:'诊断占位账号',role:'passenger'}));
"""
ai_payload = {
    "code": 0, "message": "success",
    "data": {
        "answer": "（加载态测试）已收到问题，正在整理结果。",
        "mode": "suggest", "status": "completed", "missing_fields": [],
        "used_tools": [], "related_routes": [], "reminders": [],
        "fallback": False, "conversation_id": "loading-diag", "resolved_slots": {},
    },
    "trace_id": "diag", "timestamp": "2026-12-08T00:00:00+08:00",
}


async def main() -> None:
    report = {"checks": []}
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome", headless=True)
        ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
        await ctx.add_init_script(INIT)
        page = await ctx.new_page()
        page.set_default_timeout(60000)

        async def slow_recommend(route):
            await asyncio.sleep(2.0)
            await route.fulfill(
                status=200, content_type="application/json",
                body=json.dumps({"code": 0, "message": "success", "data": recommendation,
                                 "trace_id": "diag", "timestamp": "2026-12-08T00:00:00+08:00"},
                                ensure_ascii=False))

        async def slow_ai(route):
            await asyncio.sleep(2.0)
            await route.fulfill(status=200, content_type="application/json",
                                body=json.dumps(ai_payload, ensure_ascii=False))

        await page.route("**/api/v1/recommend-routes", slow_recommend)
        await page.route("**/api/v1/ai/travel", slow_ai)

        await page.goto("http://127.0.0.1:5173/home", wait_until="domcontentloaded")
        await page.wait_for_timeout(9000)
        if await page.locator(".map-mini-toggle").count():
            await page.locator(".map-mini-toggle").click()
            await page.wait_for_timeout(500)
        await page.locator('input[placeholder="输入当前位置"]').fill("Yishun Int")
        await page.wait_for_timeout(700)
        await page.locator('input[placeholder="搜索地点、公交站、线路"]').fill("Opp Khatib Stn Exit A")
        await page.wait_for_timeout(700)
        await page.locator(".search-submit-chip").click()
        await page.wait_for_timeout(400)
        report["checks"].append({
            "name": "search_loading",
            "button": await page.locator(".search-submit-chip").inner_text(),
            "notice": await page.locator(".form-tip").all_inner_texts(),
        })
        await page.wait_for_selector(".route-results-popup", timeout=20000)
        report["checks"].append({
            "name": "search_loaded",
            "button": await page.locator(".search-submit-chip").inner_text(),
            "items": await page.locator(".route-result-item").count(),
        })

        await page.locator(".ai-floating-button").click()
        await page.wait_for_timeout(500)
        await page.locator(".ai-quick-prompts button").first.click()
        await page.wait_for_timeout(400)
        report["checks"].append({
            "name": "ai_loading",
            "button": await page.locator(".ai-composer button[type=submit]").inner_text(),
            "messages": (await page.locator(".map-ai-messages").inner_text())[-300:],
        })
        await page.wait_for_timeout(2500)
        report["checks"].append({
            "name": "ai_loaded",
            "messages": (await page.locator(".map-ai-messages").inner_text())[-300:],
        })
        await page.screenshot(path=str(EVIDENCE / "ui-loading.png"), full_page=True)
        (EVIDENCE / "ui-loading.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        await browser.close()


asyncio.run(main())
