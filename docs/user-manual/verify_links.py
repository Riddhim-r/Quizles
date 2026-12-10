"""Check that the user-manual links in the running Quizles app work as intended.

Usage:  python verify_links.py [BASE_URL]      # default http://127.0.0.1:5000

Run it against a throwaway copy of the database: it registers the test student `link_test`.
Checks: who can open each manual, that the links open in a new tab, that the download icons
download the file with a readable name, and that students never see the Quiz Master link.
"""
import sys

import requests
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")
STUDENT = dict(username="link_test", password="Demo@1234", name="Link Test",
               email="link.test@example.test", branch_id="1", dob="2000-01-01")
ADMIN = dict(username="admin", password="admin123")  # seeded by models.create_admin()
results = []


def check(name, cond, extra=""):
    results.append(cond)
    print(("PASS  " if cond else "FAIL  ") + name + (f"  ({extra})" if extra else ""))


def opens_in_new_tab(ctx, page, link, url_suffix):
    """Headless Chromium has no PDF viewer, so check the new tab's request instead of its render."""
    seen = []
    ctx.on("request", lambda r: seen.append(r.url))
    with ctx.expect_page() as popup:
        link.click()
    page.wait_for_timeout(1500)
    popup.value.close()
    return any(u.endswith(url_suffix) for u in seen)


def download_name(browser, login, url_path, selector):
    ctx = browser.new_context(accept_downloads=True)
    p = ctx.new_page()
    if login:
        p.goto(BASE + "/login"); p.fill("#username", login["username"]); p.fill("#password", login["password"])
        p.click(".login-btn"); p.wait_for_load_state("networkidle")
    p.goto(BASE + url_path, wait_until="networkidle")
    with p.expect_download() as d:
        p.locator(selector).click()
    name = d.value.suggested_filename
    with open(d.value.path(), "rb") as fh:
        is_pdf = fh.read(5) == b"%PDF-"
    ctx.close()
    return name if is_pdf else f"NOT A PDF: {name}"


# ---- access rules (plain HTTP) ----
r = requests.get(BASE + "/manual")
check("anyone can open the Student manual", r.status_code == 200 and r.headers["Content-Type"] == "application/pdf")
check("Student manual opens inline", r.headers.get("Content-Disposition", "").startswith("inline"), r.headers.get("Content-Disposition"))
r = requests.get(BASE + "/admin/manual", allow_redirects=False)
check("logged-out visitor can't open the Quiz Master manual", r.status_code in (302, 401), f"{r.status_code} {r.headers.get('Location', '')}")
check("Quiz Master PDF has no public URL", requests.get(BASE + "/manuals/user-manual-quiz-master.pdf").status_code == 404)
check("Quiz Master PDF not under /static", requests.get(BASE + "/static/manuals/user-manual-quiz-master.pdf").status_code == 404)

s = requests.Session()
s.post(BASE + "/register", data=STUDENT)
s.post(BASE + "/login", data=dict(username=STUDENT["username"], password=STUDENT["password"]))
r = s.get(BASE + "/admin/manual", allow_redirects=False)
check("student can't open the Quiz Master manual", r.status_code == 302, r.headers.get("Location", ""))

a = requests.Session()
a.post(BASE + "/login", data=ADMIN)
r = a.get(BASE + "/admin/manual")
check("Quiz Master can open their manual inline",
      r.status_code == 200 and r.headers["Content-Type"] == "application/pdf"
      and r.headers.get("Content-Disposition", "").startswith("inline"), r.headers.get("Content-Disposition"))

# ---- links in the pages (browser) ----
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1280, "height": 860})
    p = ctx.new_page()

    p.goto(BASE + "/", wait_until="networkidle")
    link = p.locator("footer.site-footer a[target=_blank]")
    check("landing page footer has 'User Manual'", link.count() == 1 and link.inner_text().strip() == "User Manual")
    check("footer link has rel=noopener", "noopener" in (link.get_attribute("rel") or ""))
    check("footer link opens the PDF in a new tab", opens_in_new_tab(ctx, p, link, "/manual"))

    p.goto(BASE + "/login"); p.fill("#username", STUDENT["username"]); p.fill("#password", STUDENT["password"])
    p.click(".login-btn"); p.wait_for_load_state("networkidle")
    for path in ["/homepage", "/profile"]:
        p.goto(BASE + path, wait_until="networkidle")
        link = p.locator(".header .manual-links a[target=_blank]")
        check(f"{path} header has the manual icon", link.count() == 1)
        check(f"{path} icon opens the PDF in a new tab", opens_in_new_tab(ctx, p, link, "/manual"))
        check(f"{path} shows no Quiz Master link", "/admin/manual" not in p.content())
    p.goto(BASE + "/profile"); p.click(".logout-btn"); p.wait_for_load_state()

    p.goto(BASE + "/login"); p.fill("#username", ADMIN["username"]); p.fill("#password", ADMIN["password"])
    p.click(".login-btn"); p.wait_for_load_state("networkidle")
    link = p.locator(".header .manual-links a[target=_blank]")
    check("admin home header has the manual icon", link.count() == 1 and link.get_attribute("href").endswith("/admin/manual"))
    check("admin icon opens the PDF in a new tab", opens_in_new_tab(ctx, p, link, "/admin/manual"))
    ctx.close()

    name = download_name(browser, None, "/", "footer.site-footer a[download]")
    check("landing download icon saves the Student manual", name == "Quizles User Manual - Student.pdf", name)
    name = download_name(browser, STUDENT, "/profile", ".header .manual-links a[download]")
    check("student header download icon works", name == "Quizles User Manual - Student.pdf", name)
    name = download_name(browser, ADMIN, "/admin/admin_home", ".header .manual-links a[download]")
    check("admin download icon saves the Quiz Master manual", name == "Quizles User Manual - Quiz Master.pdf", name)
    browser.close()

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
