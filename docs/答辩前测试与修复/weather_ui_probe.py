"""首页天气摘要卡与 NEA 详情浮层走查（占位 token，不代表真实登录）。

运行前需保证后端 8001、前端 5173 已启动。
"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

EVIDENCE = Path(__file__).resolve().parent / "evidence"
EVIDENCE.mkdir(exist_ok=True)
INIT = """
sessionStorage.setItem('busmind_access_token', 'diagnostic-placeholder-token');
sessionStorage.setItem('busmind_current_user', JSON.stringify({username:'diagnostic',nickname:'诊断占位账号',role:'passenger'}));
"""

report: dict = {"steps": [], "weather_api": [], "console": [], "failed": []}


def step(name: str, detail: dict) -> None:
    report["steps"].append({"name": name, **detail})
    print(f"[STEP] {name}: {json.dumps(detail, ensure_ascii=False)[:600]}", flush=True)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 1600, "height": 1000})
    context.add_init_script(INIT)
    page = context.new_page()
    page.set_default_timeout(60000)

    def on_response(response):
        if "/api/v1/weather/overview" in response.url:
            try:
                report["weather_api"].append({
                    "url": response.url.split("?")[0],
                    "status": response.status,
                    "body": response.json(),
                })
            except Exception:
                report["weather_api"].append({
                    "url": response.url.split("?")[0],
                    "status": response.status,
                })

    page.on("response", on_response)
    page.on("console", lambda m: report["console"].append(
        {"type": m.type, "text": m.text[:300]}))
    page.on("requestfailed", lambda r: report["failed"].append(
        {"url": r.url, "failure": str(r.failure)[:200]}))

    page.goto("http://127.0.0.1:5173/home", wait_until="domcontentloaded")
    page.wait_for_timeout(10000)
    step("home_loaded", {"url": page.url})

    if page.locator(".map-mini-toggle").count():
        page.locator(".map-mini-toggle").click()
        page.wait_for_timeout(800)

    card = page.locator(".life-card.weather")
    card.wait_for(state="visible", timeout=30000)
    step("weather_card_visible", {
        "text": card.inner_text()[:300],
        "tag": card.evaluate("el => el.tagName"),
    })
    page.screenshot(path=str(EVIDENCE / "weather-card.png"), full_page=True)
    card.click()
    page.wait_for_selector(".weather-panel", timeout=30000)
    page.wait_for_selector(".weather-panel .weather-temp", timeout=30000)
    page.wait_for_function(
        "() => document.querySelector('.weather-refresh')?.textContent.trim() === '刷新'",
        timeout=30000,
    )
    page.wait_for_timeout(500)

    panel_text = page.locator(".weather-panel").inner_text()
    step("weather_panel_visible", {
        "text": panel_text[:1200],
        "temperature": page.locator(".weather-panel .weather-temp").inner_text(),
        "periods": page.locator(".weather-panel .weather-period").count(),
        "metrics": page.locator(".weather-panel .weather-metric").count(),
    })
    page.screenshot(path=str(EVIDENCE / "weather-panel.png"), full_page=True)

    page.locator(".weather-close").click()
    page.wait_for_selector(".weather-panel", state="detached", timeout=10000)
    step("weather_panel_closed", {"card_visible": card.is_visible()})

    report["panel_text"] = panel_text
    report["passed"] = (
        "NEA 实时天气" in panel_text
        and "Yishun" in panel_text
        and "24 小时预报" in panel_text
        and bool(report["weather_api"])
        and card.is_visible()
    )
    (EVIDENCE / "weather-ui-flow.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    browser.close()

print(json.dumps({"passed": report["passed"], "api_calls": len(report["weather_api"])},
                 ensure_ascii=False))
if not report["passed"]:
    raise SystemExit(1)
