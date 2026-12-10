"""Capture annotated screenshots of a running Quizles instance for the user manuals.

Usage:
    python capture.py [BASE_URL]        # default http://127.0.0.1:5000

The app must be running with the bundled seed database (instance/db.sqlite3).
The script creates two fake student accounts through the app's own /register form
(see WORKLOG.md -> "Test accounts") and logs in with the seeded admin account.
Run it against a throwaway copy of the database: it adds users, scores and demo content.

Output: src/screens/<figure>.jpg and src/screens/figures.json
(marker positions as percentages of each image, used by build.py).
"""
import io
import json
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")
OUT = Path(__file__).parent / "src" / "screens"
OUT.mkdir(parents=True, exist_ok=True)

STUDENT = dict(username="asha_demo", password="Demo@1234", name="Asha Demo",
               email="asha.demo@example.test", dob="2003-05-14", branch="1")
ADMIN = dict(username="admin", password="admin123")  # seeded by models.create_admin()

figures = {}


def capture(page, name, markers, clip=None, clip_selector=None, pad=24, full_page=False):
    """Screenshot `clip` (CSS px rect) or the box of `clip_selector`, and record
    marker positions for each (selector, label) as % of the image."""
    page.wait_for_timeout(700)
    if full_page:  # grow the viewport so fixed elements (e.g. the quiz timer) stay at the top
        vw = page.viewport_size["width"]
        page.set_viewport_size({"width": vw, "height": page.evaluate("document.documentElement.scrollHeight")})
        page.evaluate("window.scrollTo(0, 0)"); page.wait_for_timeout(400)
    if clip_selector:
        b = page.locator(clip_selector).first.bounding_box()
        sx, sy = page.evaluate("[window.scrollX, window.scrollY]")
        clip = dict(x=max(b["x"] + sx - pad, 0), y=max(b["y"] + sy - pad, 0),
                    width=b["width"] + 2 * pad, height=b["height"] + 2 * pad)
    if clip is None:
        clip = dict(x=0, y=0, width=page.viewport_size["width"], height=page.viewport_size["height"])
    pts = []
    for i, (sel, label) in enumerate(markers, 1):
        loc = page.locator(sel).first
        if loc.count() == 0 or not loc.is_visible():
            raise RuntimeError(f"{name}: marker selector not visible: {sel}")
        # Use the box of the element's text when it has text (so markers sit next to words,
        # not at the far edge of a wide block); otherwise the element's own box.
        b = loc.evaluate("""el => {
            const tag = el.tagName;
            let r = el.getBoundingClientRect();
            if (!['INPUT','SELECT','TEXTAREA','CANVAS','IMG','BUTTON'].includes(tag) && el.innerText && el.innerText.trim()) {
                const rg = document.createRange(); rg.selectNodeContents(el);
                const t = rg.getBoundingClientRect(); if (t.width > 0) r = t;
            }
            return {x: r.left + window.scrollX, y: r.top + window.scrollY, width: r.width, height: r.height};
        }""")
        x, y = b["x"], b["y"]  # document coordinates
        pts.append(dict(n=i, label=label,
                        x=round((x - clip["x"]) / clip["width"] * 100, 2),
                        y=round((y + b["height"] / 2 - clip["y"]) / clip["height"] * 100, 2)))
    # Nudge markers that would overlap (closer than ~30 CSS px) to the left of the previous one.
    for i, a in enumerate(pts):
        for b in pts[:i]:
            dx = abs(a["x"] - b["x"]) / 100 * clip["width"]
            dy = abs(a["y"] - b["y"]) / 100 * clip["height"]
            if dx < 30 and dy < 30:
                a["x"] = round(b["x"] - 30 / clip["width"] * 100, 2)
    png = page.screenshot(clip=clip, full_page=True)
    if full_page:
        page.set_viewport_size({"width": vw, "height": 860})
    im = Image.open(io.BytesIO(png)).convert("RGB")
    if im.width > 1800:
        im = im.resize((1800, round(im.height * 1800 / im.width)), Image.LANCZOS)
    im.save(OUT / f"{name}.jpg", quality=86, optimize=True)
    figures[name] = dict(w=im.width, h=im.height, markers=pts)
    print(f"captured {name} ({im.width}x{im.height}, {len(pts)} markers)")


def union_clip(page, selectors, pad=20, max_h=None):
    """Clip rectangle covering every selector's box: crops away the empty sides of the
    admin pages so forms are readable in print."""
    boxes = []
    for sel in selectors:
        b = page.locator(sel).first.evaluate(
            "el => { const r = el.getBoundingClientRect(); return [r.left + scrollX, r.top + scrollY, r.right + scrollX, r.bottom + scrollY]; }")
        boxes.append(b)
    x0 = max(min(b[0] for b in boxes) - pad, 0); y0 = max(min(b[1] for b in boxes) - pad, 0)
    x1 = max(b[2] for b in boxes) + pad; y1 = max(b[3] for b in boxes) + pad
    if max_h:
        y1 = min(y1, y0 + max_h)
    return dict(x=x0, y=y0, width=x1 - x0, height=y1 - y0)


def quiz_clip(page):
    """The quiz page is captured at a narrower width so the fixed timer (top-left)
    and the centred questions fit in one readable image."""
    page.set_viewport_size({"width": 860, "height": 860}); page.wait_for_timeout(300)
    h = page.evaluate("document.documentElement.scrollHeight")
    return dict(x=0, y=0, width=860, height=h)


def submit(page, form_index=0):
    page.locator("form").nth(form_index).locator("button, input[type=submit]").first.click()
    page.wait_for_load_state("networkidle")


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1280, "height": 860}, device_scale_factor=2)
    p = ctx.new_page()
    p.on("dialog", lambda d: d.dismiss())  # never actually confirm deletions while capturing

    # ---------------- Visitor / student ----------------
    p.goto(BASE + "/", wait_until="networkidle")
    capture(p, "s-landing", [("body > .container > h2", "The Quizles wordmark"),
                             ("a .login-btn", "Login button")],
            clip=dict(x=0, y=0, width=1280, height=640))

    p.goto(BASE + "/register", wait_until="networkidle")
    p.fill("#username", STUDENT["username"]); p.fill("#name", STUDENT["name"])
    p.fill("#email", STUDENT["email"]); p.fill("#dob", STUDENT["dob"])
    p.select_option("#branch_id", STUDENT["branch"]); p.fill("#password", STUDENT["password"])
    capture(p, "s-register", [("#username", "Username"), ("#name", "Full name"), ("#email", "Email"),
                              ("#dob", "Date of birth"), ("#branch_id", "Branch"), ("#password", "Password"),
                              (".register-btn", "Register button"), ("a:has-text('Login here')", "Login here link")],
            clip_selector=".register-wrapper", pad=110)
    p.click(".register-btn"); p.wait_for_load_state("networkidle")

    p.fill("#username", STUDENT["username"]); p.fill("#password", "wrong-password")
    p.click(".login-btn"); p.wait_for_load_state("networkidle")
    p.fill("#username", STUDENT["username"]); p.fill("#password", STUDENT["password"])
    capture(p, "s-login", [(".alert", "Message bar"), ("#username", "Username"), ("#password", "Password"),
                           (".login-btn", "Login button"), ("a:has-text('Register here')", "Register here link")],
            clip=dict(x=0, y=0, width=1280, height=700))
    p.click(".login-btn"); p.wait_for_load_state("networkidle")

    p.select_option("select[name=quiz_id]", "1")
    capture(p, "s-homepage", [(".header h3", "Greeting"),
                              (".header .manual-links a >> nth=0", "User manual"),
                              (".header > a >> nth=0", "Profile button"),
                              (".header > a >> nth=1", "Home button"), ("select[name=quiz_id]", "Quiz list"),
                              (".form-container button", "Start Quiz button")],
            clip=dict(x=0, y=0, width=1280, height=520))
    p.click(".form-container button"); p.wait_for_load_state("networkidle")

    capture(p, "s-start-quiz", [(".details >> xpath=../div[contains(@class,'header')]/h3", "Quiz name"),
                                ("p:has-text('Duration')", "Duration"), (".btn-start", "Start Quiz button")],
            clip_selector=".btn-start >> xpath=ancestor::div[contains(@class,'container')][1]", pad=30)
    p.click(".btn-start"); p.wait_for_load_state("networkidle")

    radios = p.locator("input[type=radio]")
    names = sorted({radios.nth(i).get_attribute("name") for i in range(radios.count())})
    for k, nm in enumerate(names):
        if k < 4:  # leave the last question unanswered on purpose
            p.check(f"input[name='{nm}'] >> nth={k % 4}")
    capture(p, "s-quiz", [("#timer", "Timer"), (".question >> nth=0", "Question"),
                          ("input[type=radio] >> nth=0", "Answer options"),
                          ("button[type=reset]", "Clear button"), ("button[type=submit]", "Submit Quiz button")],
            clip=quiz_clip(p), full_page=True)
    p.set_viewport_size({"width": 1280, "height": 860})
    p.click("button[type=submit]"); p.wait_for_load_state("networkidle")

    capture(p, "s-end-quiz", [(".score", "Your score"),
                              (".btn-home", "Back to Homepage")],
            clip_selector=".btn-home >> xpath=ancestor::div[contains(@class,'container')][1]", pad=30)

    # a second attempt so the profile has more than one row
    p.goto(BASE + "/quiz/4", wait_until="networkidle")
    for nm in sorted({radios.nth(i).get_attribute("name") for i in range(radios.count())}):
        p.check(f"input[name='{nm}'] >> nth=0")
    p.click("button[type=submit]"); p.wait_for_load_state("networkidle")

    p.goto(BASE + "/profile", wait_until="networkidle"); p.wait_for_timeout(1500)
    capture(p, "s-profile", [(".header .manual-links a >> nth=0", "User manual"),
                             (".back-button a", "Back arrow"), (".profile-pic", "Your card"),
                             (".logout-btn", "Log out"), ("#topScoresBarChart", "Top-scoring subject"),
                             ("#correctAttemptsPieChart", "Correct vs wrong"), (".quizzes-box", "Quizzes attempted")],
            clip=dict(x=0, y=0, width=1280, height=760))
    p.click(".logout-btn"); p.wait_for_load_state("networkidle")

    # ---------------- Quiz Master (admin) ----------------
    p.goto(BASE + "/login", wait_until="networkidle")
    p.fill("#username", ADMIN["username"]); p.fill("#password", ADMIN["password"])
    p.click(".login-btn"); p.wait_for_load_state("networkidle")
    p.evaluate("document.querySelectorAll('.alert').forEach(e => e.remove())")
    capture(p, "a-home", [(".header h3", "Greeting"), (".header .manual-links a >> nth=0", "User manual"),
                          (".header a[href*=dashboard]", "Dashboard button"),
                          (".header form button", "Log out button"), ("input[name=q]", "Search box"),
                          ("a.btn:has-text('Manage Branches')", "Manage Branches"),
                          ("a.btn:has-text('Manage Subjects')", "Manage Subjects"),
                          ("a.btn:has-text('Manage Chapters')", "Manage Chapters"),
                          ("a.btn:has-text('Manage Quizzes')", "Manage Quizzes"),
                          ("a.btn:has-text('Manage Questions')", "Manage Questions"),
                          ("a.btn:has-text('Manage Users')", "Manage Users")],
            clip=dict(x=0, y=0, width=1280, height=p.evaluate("document.documentElement.scrollHeight")),
            full_page=True)

    p.fill("input[name=q]", "network"); p.press("input[name=q]", "Enter"); p.wait_for_load_state("networkidle")
    capture(p, "a-search", [("h2", "Search term"), ("h3:has-text('Subjects')", "Matching subjects"),
                            ("h3:has-text('Quizzes')", "Matching quizzes"), (".back-btn", "Back")],
            clip=dict(x=0, y=0, width=1280, height=640))

    p.goto(BASE + "/admin/dashboard", wait_until="networkidle"); p.wait_for_timeout(1500)
    capture(p, "a-dashboard", [("a[href^='javascript']", "Back arrow"),
                               ("h3:has-text('Admin Details')", "Your details"), (".logout-btn", "Log out"),
                               ("h3:has-text('Users Count')", "Users per branch"),
                               ("h3:has-text('Total Quizzes')", "Quizzes per branch")],
            clip=dict(x=0, y=0, width=1280, height=760))

    p.goto(BASE + "/admin/manage_branch", wait_until="networkidle")
    p.fill("input[name=name]", "Civil Engineering")
    capture(p, "a-branch", [("input[name=name]", "Branch name"), ("form button[type=submit]", "Add Branch"),
                            ("table a:has-text('Edit') >> nth=0", "Edit"),
                            ("table a:has-text('Delete') >> nth=0", "Delete")],
            clip=union_clip(p, ["h1", "form", "table tr >> nth=3"]))

    p.goto(BASE + "/admin/manage_subject", wait_until="networkidle")
    capture(p, "a-subject", [(".header h3", "Quizles header (back to admin home)"),
                             ("input[name=name]", "Subject name"), ("select[name=branch_id]", "Branch"),
                             ("form >> nth=0 >> :is(button, input[type=submit])", "Submit"),
                             ("table a:has-text('Edit') >> nth=0", "Edit"),
                             ("table a:has-text('Delete') >> nth=0", "Delete")],
            clip=union_clip(p, [".header", "form", "table tr >> nth=3"]))

    p.goto(BASE + "/admin/manage_chapter", wait_until="networkidle")
    capture(p, "a-chapter", [(".header h3", "Quizles header (back to admin home)"), ("input[name=name]", "Chapter name"), ("select[name=subject_id]", "Subject"),
                             ("form >> nth=0 >> :is(button, input[type=submit])", "Submit"),
                             ("table button.edit-btn >> nth=0", "Edit"),
                             ("table button.delete-btn >> nth=0", "Delete")],
            clip=union_clip(p, [".header", "form", "table tr >> nth=2"]))

    p.goto(BASE + "/admin/manage_quiz", wait_until="networkidle")
    capture(p, "a-quiz", [("input[name=new_name]", "Quiz name"), ("select[name=new_chapter_id]", "Chapter"),
                          ("input[name=new_nos]", "No. of questions"), ("input[name=new_time]", "Time (seconds)"),
                          ("button[name=add]", "+ Add Quiz"), ("table .edit-btn >> nth=0", "Edit"),
                          ("table .delete-btn >> nth=0", "Delete")],
            clip=union_clip(p, ["h2", "form", "table tr >> nth=3"]))
    first_id = p.locator("table .edit-btn").first.get_attribute("id").split("_")[-1]
    p.click(f"#edit_btn_{first_id}")
    capture(p, "a-quiz-edit", [(f"input[name=name_{first_id}]", "Editable fields"),
                               (f"#save_btn_{first_id}", "Save")],
            clip_selector=f"#save_btn_{first_id} >> xpath=ancestor::tr", pad=16)

    p.goto(BASE + "/admin/manage_question", wait_until="networkidle")
    capture(p, "a-question", [("select[name=quiz_id]", "Quiz"), ("[name=question_text]", "Question text"),
                              ("[name=option1]", "Options 1–4"), ("[name=correct_option]", "Correct answer"),
                              ("[name=marks]", "Marks"),
                              ("form >> nth=0 >> :is(button, input[type=submit])", "Save"),
                              ("table .edit-btn >> nth=0", "Edit"), ("table .delete-btn >> nth=0", "Delete")],
            clip=union_clip(p, [".header", "form", "table tr >> nth=2"]))

    p.goto(BASE + "/admin/manage_user", wait_until="networkidle")
    capture(p, "a-user", [("input[name=username]", "Username"), ("input[name=password]", "Password"),
                          ("input[name=confirm_password]", "Confirm password"), ("input[name=name]", "Full name"),
                          ("select[name=branch_id]", "Branch"), ("input[name=email]", "Email"),
                          ("form button[type=submit]", "Add User"),
                          ("table a:has-text('Edit') >> nth=0", "Edit"),
                          ("table a:has-text('Delete') >> nth=0", "Delete")],
            clip=union_clip(p, ["h1", "form", "table tr >> nth=2"]))

    browser.close()

(OUT / "figures.json").write_text(json.dumps(figures, indent=1))
print("wrote", OUT / "figures.json")
