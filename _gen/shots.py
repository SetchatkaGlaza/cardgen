"""Скриншоты CardGen AI для README и слайдов. Сервис должен работать на BASE (по умолчанию :3000).

    python _gen/shots.py                  # все
    python _gen/shots.py landing admin    # выбранные
Память: один браузер, по одному контексту за раз (машина с 2 ГБ RAM).
"""
import os
import sys

from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://localhost:3000")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("OUT", f"{ROOT}/_gen/raw")
XLSX100 = os.environ.get("XLSX100", "/var/tmp/products-100.xlsx")
os.makedirs(OUT, exist_ok=True)
ONLY = set(sys.argv[1:])


def login(page, email):
    r = page.request
    r.post(f"{BASE}/api/auth/email/request", data={"email": email})
    code = r.get(f"{BASE}/api/demo/inbox", params={"email": email}).json()[0]["subject"][:6]
    assert r.post(f"{BASE}/api/auth/email/verify", data={"email": email, "code": code}).ok


def shot(page, name, full=False):
    page.screenshot(path=f"{OUT}/{name}.png", full_page=full)
    print("ok", name, flush=True)


def s_landing(p):
    page = p("anon")
    page.goto(BASE, wait_until="networkidle")
    shot(page, "landing")
    for sec in ("example", "pricing", "features", "how"):
        page.locator(f"#{sec}").scroll_into_view_if_needed()
        page.evaluate(f"document.getElementById('{sec}').scrollIntoView({{block:'start'}})")
        page.wait_for_timeout(400)
        shot(page, f"landing-{sec}")


def s_login(p):
    page = p("anon")
    page.goto(f"{BASE}/login", wait_until="networkidle")
    page.get_by_role("button", name="demo@cardgen.ru").click()
    page.get_by_role("button", name="Получить код").click()
    page.get_by_text("Подставить").wait_for(timeout=8000)
    page.wait_for_timeout(300)
    shot(page, "login")
    page.goto(f"{BASE}/tg-emu/auth", wait_until="networkidle")
    shot(page, "tg-emu")


def s_generator(p):
    page = p("demo@cardgen.ru")
    page.goto(f"{BASE}/app", wait_until="networkidle")
    page.get_by_role("button", name="Заполнить примером").click()
    page.get_by_role("button", name="Сгенерировать · 1 кредит").click()
    page.wait_for_timeout(900)
    shot(page, "gen-stream")
    page.get_by_role("button", name="Сократить").first.wait_for(timeout=15000)
    page.wait_for_timeout(600)
    shot(page, "gen-done")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(400)
    shot(page, "gen-seo")


def s_history(p):
    page = p("demo@cardgen.ru")
    page.goto(f"{BASE}/app/history", wait_until="networkidle")
    page.wait_for_timeout(500)
    shot(page, "history")


def s_batch(p):
    page = p("demo@cardgen.ru")
    page.goto(f"{BASE}/app/batch", wait_until="networkidle")
    page.locator("input[type=file]").set_input_files(XLSX100)
    page.get_by_role("button", name="Запустить обработку").wait_for(timeout=8000)
    page.wait_for_timeout(300)
    shot(page, "batch-preview")
    page.get_by_role("button", name="Запустить обработку").click()
    page.wait_for_timeout(16000)
    shot(page, "batch-progress")


def s_billing(p):
    page = p("demo@cardgen.ru")
    page.goto(f"{BASE}/app/billing", wait_until="networkidle")
    page.wait_for_timeout(400)
    shot(page, "billing")
    page.get_by_role("button", name="Купить за 990 ₽").click()
    page.wait_for_url("**/yookassa-emu/checkout/**", timeout=10000)
    page.wait_for_load_state("networkidle")
    shot(page, "checkout")
    page.get_by_role("button", name="Заплатить 990 ₽").click()
    page.wait_for_url("**/app/billing?payment=*", timeout=10000)
    page.wait_for_timeout(2500)
    shot(page, "billing-success")


def s_admin(p):
    page = p("admin@cardgen.ru")
    page.goto(f"{BASE}/app/admin", wait_until="networkidle")
    page.wait_for_timeout(800)
    shot(page, "admin")
    page.evaluate("window.scrollTo(0, 820)")
    page.wait_for_timeout(400)
    shot(page, "admin-margin")
    for tab, name in (("Платежи", "admin-payments"), ("Вебхуки ЮKassa", "admin-webhooks"), ("Письма", "admin-mail"),
                      ("Пользователи", "admin-users"), ("Генерации", "admin-gens")):
        page.evaluate("window.scrollTo(0, 0)")
        page.get_by_role("button", name=tab, exact=True).click()
        page.wait_for_timeout(700)
        shot(page, name)


def s_mobile(p):
    page = p("demo@cardgen.ru", mobile=True)
    page.goto(f"{BASE}/app", wait_until="networkidle")
    page.get_by_role("button", name="Заполнить примером").click()
    page.get_by_role("button", name="Сгенерировать · 1 кредит").click()
    page.get_by_role("button", name="Сократить").first.wait_for(timeout=15000)
    page.get_by_role("button", name="Сократить").first.scroll_into_view_if_needed()
    page.evaluate("window.scrollBy(0, -420)")
    page.wait_for_timeout(500)
    shot(page, "mobile-gen")
    page2 = p("anon", mobile=True)
    page2.goto(BASE, wait_until="networkidle")
    shot(page2, "mobile-landing")


SCENES = {"landing": s_landing, "login": s_login, "generator": s_generator, "history": s_history,
          "batch": s_batch, "billing": s_billing, "admin": s_admin, "mobile": s_mobile}


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--disable-gpu", "--disable-dev-shm-usage", "--no-zygote", "--renderer-process-limit=1"])
        for name, scene in SCENES.items():
            if ONLY and name not in ONLY:
                continue
            ctxs = []

            def page_for(who, mobile=False):
                state = f"{OUT}/.state-{who}.json"  # одна сессия на e-mail: лимит — 3 кода за 10 минут
                ctx = b.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900},
                                    device_scale_factor=2 if mobile else 1, locale="ru-RU", timezone_id="Europe/Moscow",
                                    storage_state=state if who != "anon" and os.path.exists(state) else None)
                ctxs.append(ctx)
                pg = ctx.new_page()
                if who != "anon" and not os.path.exists(state):
                    login(pg, who)
                    ctx.storage_state(path=state)
                return pg

            try:
                scene(page_for)
            finally:
                for c in ctxs:
                    c.close()
        b.close()


if __name__ == "__main__":
    main()
