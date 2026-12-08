"""登录/注册/未授权/死路由/接口错误提示的真实页面验证。"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

EVIDENCE = Path(__file__).resolve().parent / "evidence"
INIT = """
sessionStorage.setItem('busmind_access_token', 'diagnostic-placeholder-token');
sessionStorage.setItem('busmind_current_user', JSON.stringify({username:'diagnostic',nickname:'诊断占位账号',role:'passenger'}));
"""
report: dict = {"checks": [], "api": [], "console": []}


def check(name: str, data: dict) -> None:
    report["checks"].append({"name": name, **data})
    print(f"[CHECK] {name}: {json.dumps(data, ensure_ascii=False)[:600]}", flush=True)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)

    # --- 登录页 ---
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.on("response", lambda r: report["api"].append(
        {"url": r.url.split("?")[0], "status": r.status})
        if "/api/" in r.url else None)
    page.on("console", lambda m: report["console"].append(
        {"type": m.type, "text": m.text[:200]}))
    page.goto("http://127.0.0.1:5173/login", wait_until="networkidle")
    page.locator('button[type="submit"]').click()
    page.wait_for_timeout(300)
    check("login_empty_submit", {"tip": page.locator(".form-tip").inner_text()})

    page.locator('input[placeholder="请输入账号"]').fill("__no_such_user__")
    page.locator('input[placeholder="请输入密码"]').fill("wrong-password-123")
    page.locator('button[type="submit"]').click()
    page.wait_for_timeout(2500)
    check("login_bad_credentials", {
        "tip": page.locator(".form-tip").inner_text(),
        "url": page.url,
        "api": report["api"][-1] if report["api"] else None,
    })
    page.screenshot(path=str(EVIDENCE / "ui-login-error.png"), full_page=True)

    # --- 注册页 ---
    ctx2 = browser.new_context(viewport={"width": 1440, "height": 900})
    page2 = ctx2.new_page()
    page2.goto("http://127.0.0.1:5173/register", wait_until="networkidle")
    page2.locator('input[placeholder="请输入邮箱地址"]').fill("not-an-email")
    page2.locator("button.countdown-button").click()
    page2.wait_for_timeout(400)
    check("register_invalid_email", {"tip": page2.locator(".form-tip").inner_text()})

    page2.locator('input[placeholder="4-32 位用户名"]').fill("testuser")
    page2.locator('input[placeholder="请输入邮箱地址"]').fill("test@example.com")
    page2.locator('input[placeholder="6 位数字"]').fill("123456")
    page2.locator('input[placeholder="8-64 位密码"]').fill("password123")
    page2.locator('input[placeholder="请再次输入密码"]').fill("password456")
    page2.locator('button[type="submit"]').click()
    page2.wait_for_timeout(2500)
    check("register_password_mismatch", {
        "tip": page2.locator(".form-tip").inner_text(),
        "url": page2.url,
    })
    page2.screenshot(path=str(EVIDENCE / "ui-register-error.png"), full_page=True)

    # --- 未登录访问受保护页 / 死路由 ---
    ctx3 = browser.new_context(viewport={"width": 1440, "height": 900})
    page3 = ctx3.new_page()
    page3.goto("http://127.0.0.1:5173/home", wait_until="domcontentloaded")
    page3.wait_for_timeout(600)
    check("home_without_token", {"url": page3.url})

    page3.goto("http://127.0.0.1:5173/lines", wait_until="domcontentloaded")
    page3.wait_for_timeout(600)
    check("lines_route_unregistered", {"url": page3.url})

    page3.goto("http://127.0.0.1:5173/passenger-flow", wait_until="domcontentloaded")
    page3.wait_for_timeout(600)
    check("passenger_flow_route_unregistered", {"url": page3.url})

    page3.goto("http://127.0.0.1:5173/admin", wait_until="domcontentloaded")
    page3.wait_for_timeout(600)
    check("admin_without_token", {"url": page3.url})

    # --- 过期/占位 token 访问个人中心与管理员页 ---
    ctx4 = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx4.add_init_script(INIT)
    page4 = ctx4.new_page()
    page4.on("response", lambda r: report["api"].append(
        {"url": r.url.split("?")[0], "status": r.status})
        if "/api/" in r.url else None)

    # 登录态首页不再出现线路/客流/车辆死链（P1-05 方案 B）
    page4.goto("http://127.0.0.1:5173/home", wait_until="domcontentloaded")
    page4.wait_for_timeout(1800)
    check("dead_route_links_on_home", {
        "count": page4.locator(
            'a[href^="/lines"], a[href^="/passenger-flow"], a[href^="/vehicles"]'
        ).count(),
    })

    page4.goto("http://127.0.0.1:5173/profile", wait_until="domcontentloaded")
    page4.wait_for_timeout(4000)
    check("profile_with_placeholder_token", {
        "url": page4.url,
        "body": page4.inner_text("body")[:1000],
        "api": report["api"][-3:],
    })
    page4.screenshot(path=str(EVIDENCE / "ui-profile-401.png"), full_page=True)

    page4.goto("http://127.0.0.1:5173/admin", wait_until="domcontentloaded")
    page4.wait_for_timeout(1200)
    check("admin_with_passenger_role", {"url": page4.url})

    # --- 无路线时前端提示（拦截推荐接口返回 404） ---
    ctx5 = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx5.add_init_script(INIT)
    page5 = ctx5.new_page()

    def fulfil_404(route):
        route.fulfill(status=404, content_type="application/json",
                      body=json.dumps({"code": 40400, "message": "no route recommendation found",
                                       "data": None, "trace_id": "diag", "timestamp": "diag"}))

    page5.route("**/api/v1/recommend-routes", fulfil_404)
    page5.goto("http://127.0.0.1:5173/home", wait_until="domcontentloaded")
    page5.wait_for_timeout(8000)
    if page5.locator(".map-mini-toggle").count():
        page5.locator(".map-mini-toggle").click()
        page5.wait_for_timeout(600)
    page5.locator('input[placeholder="输入当前位置"]').fill("Yishun Int")
    page5.wait_for_timeout(800)
    page5.locator('input[placeholder="搜索地点、公交站、线路"]').fill("Opp Khatib Stn Exit A")
    page5.wait_for_timeout(800)
    page5.locator(".search-submit-chip").click()
    page5.wait_for_timeout(2500)
    notice = page5.locator(".form-tip").all_inner_texts()
    check("search_no_route_message", {"notice": notice, "body": page5.inner_text("body")[:600]})
    page5.screenshot(path=str(EVIDENCE / "ui-search-no-route.png"), full_page=True)

    (EVIDENCE / "ui-auth-errors.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    browser.close()
print("done")
