# User Manual: Work Log (Quizles)

| | |
|---|---|
| Agent | `make-user-manuals` skill / `user-manual-writer` subagent ([Riddhim-r/Make-User-Manuals](https://github.com/Riddhim-r/Make-User-Manuals)); it isn't stored in this codebase |
| Repository | `Riddhim-r/Quizles`, base commit `5715155` ("final") |
| Branch | `docs/user-manual` |
| Prepared by | Riddhim Rathor |
| Status | **Complete.** Checkpoint 2 feedback (Iteration 1) applied, links added to the app and verified (21/21), committed on `docs/user-manual` and opened as a PR. |

---

## 1. Summary

There are two interactive A4 PDF manuals, styled after the Quizles UI:

| Manual | Pages | Covers | File | URL | Who can open it |
|---|---|---|---|---|---|
| Student | 14 | Logged-out visitors and students | `manuals/user-manual-student.pdf` | `/manual` | Everyone |
| Quiz Master | 16 | The admin ("Quiz Master") role | `manuals/user-manual-quiz-master.pdf` | `/admin/manual` | Logged-in Quiz Masters only |

Where the links are:
- the landing page's new footer ("User Manual" + ⤓)
- the student header on Homepage and Profile (round "?" + ⤓)
- the Admin home header (round "?" + ⤓, Quiz Master manual)

Every link opens in a new tab, and every ⤓ downloads the file as "Quizles User Manual - <Role>.pdf".

Interactive features:
- a bookmark panel that opens by default
- a clickable contents page and an "I want to…" task index, with page numbers filled in automatically
- a navigation bar on every page (Quizles → cover, Contents, I want to…, Glossary)
- numbered markers on every screenshot that link to their explanation, with links back
- "See also" cross-links
- fillable checklist boxes

Section 9 lists **27 bugs and quirks** found while documenting. None of them were fixed (as instructed).

---

## 2. User answers (as given)

**Checkpoint 1 (10 Dec 2026):**
1. "Prepared by": **me** (Riddhim Rathor).
2. Blocked outside sites: **(a)**. Riddhim allowed the CDN/font domains in Settings → Capabilities.
3. Link placement as proposed: **ok**.
4. "**dont fix anything** - list the bugs as a section in your documentation (document really well as I said before)."
5. Push access: "now you can push i think". Verified with `git push --dry-run`, which succeeded.

**Checkpoint 2, "Iteration 1" (10 Dec 2026):**
1. "I dont want these things in here in the chat, I want this in my repo". Deliverables go into the repo (commit, push, PR) instead of being sent as chat attachments.
2. "the app version - dont want commit number on the manual". Now just "Quizles V1".
3. "all the content just finishes up wayy above in the page, which makes a very big empty space". Fixed: see D23 and D24.
4. "in the supporting images, the label numbers are too big - remove the circle and keep only the number". Fixed: see D25.
5. "else rest is good". Taken as approval to go ahead with Phase 3.

**Iteration 2 (10 Dec 2026):**
1. "The codebase has a lot of things that are unnecesary - remve those and only keep the necessary items". See D28.
2. "you will always be given a codebase … so do not add the code for this agent in the codebase". See D28.
3. The agent now lives as a skill and Claude Code subagent in `Riddhim-r/Make-User-Manuals`.

**Iteration 3 (10 Dec 2026):**
1. "keep the manuals and the worklog in one folder only". See D29.

**Earlier rules set for the agent (9–10 Dec 2026):**
- A logged-out visitor is not a role; fold it into the customer manual.
- Merge near-identical roles, with callouts for the differences.
- Run local code with seed data; create fake accounts when there's no staging site.
- Leave the "prepared by" credit to be asked each time.
- Commit the work log with everything else.

---

## 3. Inspected

### 3.1 Code and configuration

| What | What I learned |
|---|---|
| `README.md` | Flask quiz app with two roles: Admin ("Quiz Master") and User. It says to run `python main.py`, but **there is no `main.py`**; the entry point is `app.py`. |
| `requirements.txt` | Flask 3.1, Flask-Login, Flask-SQLAlchemy, Flask-WTF, python-dotenv. **No linter, type-checker or tests** in the repo. |
| `config.py` | Reads `.env`, falling back to `sqlite:///database.db`. `DEBUG = True`. |
| `.env` | Committed on purpose as a teaching example (the README explains this). Values were not copied into this log. |
| `app.py:5,36` | Imports `commands.register_commands`, but **`commands.py` doesn't exist**, so the app crashes on start. |
| `models.py:8-24` | `create_admin()` seeds `admin` / `admin123` at startup. The `add`/`commit` lines sit outside the `if`, so they run even when the admin already exists (harmless re-add). |
| `models.py` | User (`is_admin` boolean), Branch, Subject, Chapter, Quiz (`nos`, `time` in seconds), Question (4 options, `ans` 1–4, `marks`), Score. All foreign keys are `nullable=False`, and no relationship sets `cascade` (this causes bugs B12–B15). |
| `routes.py:13-21` | The `admin_only` decorator is **the only role mechanism**. |
| `routes.py` | Every route was read and mapped; see section 4 for the screens. |
| `forms.py` | WTForms with validators (Email, Length(min=8), EqualTo). **Most routes read `request.form` directly and skip these validators.** |
| `templates/layout.html` | Bootstrap 5.3.3 from a CDN, plus a flash-message block. **No nav, footer or logo.** |
| `templates/**` | Counted fonts, colours, radii and voice (section 5). Every form control and button was read to get selectors and labels. |
| `instance/db.sqlite3` | Seed data: 5 branches, 15 subjects, 50 chapters, 125 quizzes, 625 questions, 1 user (admin), 0 scores. **No real people's data.** |

### 3.2 The running app

The app was run from a throwaway copy (`/home/claude/quizles-run`), with an uncommitted stub `commands.py` (`def register_commands(app): pass`) and a fresh copy of the database for every run. Each flow below was driven in headless Chromium (Playwright), and the database was queried afterwards to see what actually changed.

| Flow | Observed result |
|---|---|
| Register a student | Works; message "User registered successfully!" → login page. The **date of birth field is required but not stored** (there's no column for it). |
| Register with an email that's already used | **HTTP 500** (unique constraint) |
| Wrong password | "Invalid username or password!" |
| Student login | → `/homepage` with "Login successful!". The list only shows the student's branch's quizzes. |
| Start, answer and submit a quiz | Works. The score equals the sum of the marks of correct answers; blanks score 0; no negative marking. The timer counts down in mm:ss and auto-submits at 0. |
| Profile | Shows charts and an attempts table. The "Correct vs Wrong" numbers are wrong (B9). |
| Student opens `/admin/manage_user` or `/admin/dashboard` | Redirected, with "Access restricted. Admins only!" |
| Student opens `/admin/manage_chapter` or `/admin/search` | **200: page shown** (B3, B4) |
| Admin login | → `/admin/admin_home` |
| Dashboard | Renders, but the users chart data is `[{"branch": false, "count": 12}, {"branch": true, "count": 3}]` with only 3 users (B6) |
| Branch: add, edit, delete (empty branch) | All work |
| Branch: delete one that has subjects | **HTTP 500**, nothing deleted (B12) |
| Subject: add | Works |
| Subject: edit | **The form opens empty**. Submitting updates the subject, but the branch resets to whatever the dropdown shows (B7) |
| Subject: delete | **Confirms, then does nothing** (B8) |
| Chapter: add | Works |
| Chapter: edit | **No effect** (POST returns 200, nothing changes) (B10) |
| Chapter: delete an empty chapter | Works ("Chapter deleted successfully!") |
| Chapter: delete one with quizzes | **HTTP 500** (B13) |
| Quiz: add, inline edit | Both work (the time changed from 120 to 180) |
| Quiz: delete an empty quiz | Works |
| Quiz: delete one with questions | **HTTP 500** (B14) |
| Quiz: delete one that has attempts but no questions | **HTTP 500** (B14) |
| Question: add | Works. "Correct Answer" accepts **7** (B16) |
| Question: edit | **Form opens empty** (B11) |
| Question: delete | Immediate, **no confirmation** (B17) |
| User: add with mismatched confirm password | **Created anyway** (B18). It's always a student (`is_admin` = 0). |
| User: edit, then save | **No change** (B19) |
| User: delete one with no attempts | Works ("User temp_demo deleted successfully!") |
| User: delete one with attempts | **HTTP 500** (B15) |
| User: delete id 1 | "Admin user cannot be deleted!" |
| Log out from the admin header icon | → `/`, with no message |

### 3.3 Network from this workspace

`cdn.jsdelivr.net` and `fonts.googleapis.com` were blocked at first; Riddhim allowed them (answer 2). `img.magnific.com` (the landing-page illustration, via a Freepik redirect) **is still blocked**, so the illustration is missing from the welcome-page screenshot. `i.pinimg.com` (default profile picture) was blocked on some runs, so the round profile pictures in the screenshots are blank.

---

## 4. Roles and screens

| Role | How the code tells them apart | Screens |
|---|---|---|
| Visitor (folded into Student) | Not logged in | `/`, `/register`, `/login` |
| Student | `current_user.is_admin == False` | `/homepage`, `/start_quiz/<id>`, `/quiz/<id>`, `/end_quiz/<id>/<score>`, `/profile` |
| Quiz Master | `current_user.is_admin == True` | `/admin/admin_home`, `/admin/dashboard`, `/admin/search`, `/admin/manage_{branch,subject,chapter,quiz,question,user}` |

No near-identical roles exist, so nothing was merged.

---

## 5. Decisions

| # | Decision | Why | Alternatives considered |
|---|---|---|---|
| D1 | **Two manuals: Student and Quiz Master** | `is_admin` is the only role switch (`routes.py:13`); the two roles share only the login page. | One combined manual: rejected (the agent's rule is one manual per role). |
| D2 | Visitors are covered in the Student manual (welcome page, register, login) | Riddhim's rule (section 2) | |
| D3 | The admin manual is titled **"Quiz Master"** | That's the README's own word; it reads friendlier than "Admin". | "Admin" |
| D4 | Palette: background `#EEFDFF`, primary `#2E6D76`, header `#6EA4AD`, deep `#1B444A`/`#143C50`, h2 `#2C6975`, accent `#FFCC00`, danger `#FF4444`, chip `#E0E0E0`, card `#B0C4C7` | These are the most-used colours in the templates (`#2E6D76` ×43, `#EEFDFF` ×24, `#6EA4AD` ×12, `#FFCC00` ×8, …) | |
| D5 | Type: **Irish Grover** for headings and the wordmark; **Poppins** for body text; **Inter** (bold italic, uppercase) for chips and labels | Irish Grover is the only font the app actually loads. Poppins and Inter are referenced in the templates and read well over many pages. Comic Sans and Pacifico (also referenced) would hurt readability. | Comic Sans for admin headings |
| D6 | Shapes copied from the app: a header bar with a 2.5px black border, "Manage …"-style chips (4px teal border, italic uppercase), h1 with shadow and underline (homepage h1), h2 white pill with shadow (homepage h2), 16px radii, soft shadows, kaomoji on the covers | The manual should feel like part of Quizles. | |
| D7 | A4 portrait with the app's light theme | Riddhim is in India (A4), and the app is light. | Letter; a dark variant |
| D8 | **Every page is a fixed A4 sheet built by hand** (not flowing text) | This puts a working nav bar with the current chapter on every page. Chromium's print header and footer can't hold working links. `build.py` fails the build if anything overflows. | Flowing HTML with `position: fixed` headers: links in those repeat unreliably, and the chapter name can't change per page. |
| D9 | Bookmarks come from Chromium's `outline=True`; the titles are then rewritten from the real heading text | The h1 text-shadow made Chromium double every chapter title ("ContentsContents"). | Removing the shadow (loses the app's look) |
| D10 | Real AcroForm checkboxes are added by `build.py` (pypdf) on top of boxes drawn in CSS | Chromium flattens HTML checkboxes. The drawn box still shows in viewers that ignore form fields. | No checkboxes |
| D11 | **No deep links to the live app** | There's no public URL (Quizles runs on localhost). The agent's rule is to omit them and log why. | Linking `http://127.0.0.1:5000` (useless to readers) |
| D12 | Screenshots come from the real running app, captured at 2× and saved as JPEG (quality 86, max 1800px wide). Marker positions are measured from the live DOM. | Accurate and sharp, at a reasonable file size (~2–2.7 MB per PDF) | Hand-placed markers (they drift when the UI changes) |
| D13 | The quiz page was captured at an 860px-wide viewport | The fixed timer sits top-left and the questions are centred; at 1280px they ended up far apart or overlapping. | Two separate images |
| D14 | Admin form pages use full-width screenshots with two-column legends. Markers that would overlap are nudged apart automatically (a 30 CSS px rule in the screenshot script). | The app's admin forms are tiny next to wide tables; at half width the markers piled on top of each other. | Cropping the forms only (loses the table's Edit/Delete buttons) |
| D15 | **The manuals describe the app as it behaves.** Behaviour that would confuse a reader is explained in "Good to know" or warning boxes, with workarounds (e.g. "delete and re-add a question to fix it"). Root causes are listed here, not in the manuals. | Riddhim said "dont fix anything", and a manual that hides broken buttons would send readers in circles. Readers don't need stack traces. | Leaving the quirks out (misleading); listing raw bugs in the manuals (too technical for students) |
| D16 | The Student manual doesn't promise Quiz Masters can change a password or branch; it says "contact your Quiz Master" | User edit is broken (B19), so promising it would be false. | |
| D17 | **The default admin password isn't printed** in the Quiz Master manual. It tells readers to ask whoever installed Quizles. | A manual gets shared around; printing `admin123` would publicise a working credential. | Printing it, since it's in the code anyway |
| D18 | **Both PDFs live in `manuals/`** (outside `static/`). They're served by two small routes: `routes.student_manual` at `/manual` (public) and `admin.quiz_master_manual` at `/admin/manual` (`@login_required` + `@admin_only`). Both send `Content-Disposition: inline; filename="Quizles User Manual - <Role>.pdf"`. | Non-public manuals must not be reachable by URL (agent rule). `inline` opens the PDF in the new tab. The student manual was first planned for `static/manuals/`, but testing showed Chromium ignores the `download` attribute's filename for a static file with no `Content-Disposition`, so it saved as `user-manual-student.pdf`. A route gives both manuals the same behaviour and a readable filename. | Public PDF in `static/` (inconsistent download name) |
| D19 | **Link placement:** a new slim footer on the landing page (public manual); a round "?" icon in the student header on homepage and profile; a round "?" icon in the admin-home header (Quiz Master manual). Link text "User Manual" with a download icon. | No footer existed anywhere. The round icons copy the app's own header icons. Approved at Checkpoint 1. | A footer on every page via `layout.html` (would put the public manual on admin pages too) |
| D20 | Fonts were downloaded once (woff2, latin subset) into the manual's work folder and embedded in the PDFs | Reproducible builds without network access; licensed under SIL OFL. | Loading Google Fonts at build time |
| D21 | Build tools (Playwright, pypdf, Jinja2, Pillow) are **not** added to the app's `requirements.txt` | They're only needed to make the manuals, not to run Quizles (AGENTS.md rule: no unapproved dependencies). | |
| D22 | Version line: "Quizles V1", manual 1.0, December 2026 | Riddhim asked for no commit number on the manual (Iteration 1). The exact base commit is recorded at the top of this log instead. | "Quizles V1 (commit 5715155)": the first draft |
| D23 | **Auto-fit pass in `build.py`** before printing. On every page it (1) grows screenshots up to their container width, (2) widens the screenshot column in two-column layouts, (3) raises body text from 9.6pt up to 10.6pt, (4) shares the leftover height between blocks (max 9mm per gap) and inside columns (max 8mm). Pages with more than 25mm still free are reported. | Iteration 1, point 3. Doing it in code means future edits get filled automatically rather than tuned by hand. The caps stop pages looking stretched. | Hand-tuning each page (breaks on the next edit); flowing layout (loses the per-page nav bar, D8) |
| D24 | Where a page was still sparse, **useful content was added** rather than stretching blank space. Student: "Your Quizles journey" strip, "Quiz rules in a nutshell" tiles, login tips, quiz-name anatomy, seconds→minutes tiles, a worked scoring example, 2 FAQs, a Quick reference table, 4 glossary terms. Quiz Master: "What each Manage page can do" matrix, time-limit cheat sheet, "Before you publish a quiz" checklist (5 more fillable boxes), "Accounts at a glance" table, a test-student tip, 3 FAQs, a Quick reference table. | Every addition is drawn from verified behaviour (section 3.2) or seed data (e.g. all seeded quizzes are 300s, 5 questions, 1 mark each). | Bigger fonts or padding only |
| D25 | Screenshot markers are **bold numbers only** (Inter 8.5pt, deep teal, white halo for contrast on any background). Legend numbers match (teal, no circle). | Iteration 1, point 4. The halo keeps small numbers readable over teal headers and photos without a shape. | Smaller circles |
| D26 | Header link = a round "?" (same 40px grey circle as the app's other header icons) plus a smaller ⤓ circle, grouped in one `.manual-links` span. Landing page = a new footer in the app's colours with "User Manual" + ⤓. The `.manual-links` CSS is self-contained in each template. | The app's icons are Unicode glyphs in grey circles (𐀪, 𓉸), so "?" and ⤓ fit. Grouping keeps the existing `justify-content: space-between` spacing intact. The profile page doesn't define `.user-icon`, which first left its icons tiny (caught in the screenshot check). | A text link in the header (doesn't match); a footer on every page via `layout.html` (would show the public manual on admin pages) |
| D28 | **Only what the app needs stays in this codebase**: the two PDFs in `manuals/`, the two routes, the link markup, and this log. The build tooling, templates, screenshots, fonts and test scripts were removed from the repo (Iteration 2). They now live in the skill (generic parts) and in a work folder outside the codebase (Quizles-specific parts). | Riddhim's Iteration 2 instruction. A manual's source isn't part of the product, and keeping it out means no unrelated files in client codebases. To update the manuals after the app changes, run the skill on the codebase again. | Keeping `docs/user-manual/` with the build source (rejected by Riddhim) |
| D29 | **The PDFs and this log share one folder: `manuals/`** (moved from `docs/user-manual/WORKLOG.md`; `docs/` is gone). | Riddhim's Iteration 3 instruction: one place for everything manual-related. The folder isn't publicly served: the two routes send only the named PDFs, so `/manuals/WORKLOG.md` returns 404 and the bug list (including security issues) stays private. | Keeping the log in `docs/` (two folders) |
| D27 | Screenshots were re-taken after the links went in, so the manuals show the "?" icon, with a **"User manual" marker** on the homepage, profile and Admin home figures | The manual should match the app as shipped. The landing illustration loads now too (`img.magnific.com` became reachable), which resolved U3. | |

---

## 6. Unsure / assumptions

| # | Item | Current assumption | How to confirm |
|---|---|---|---|
| U1 | `commands.py` is missing | It was a local-only file. A stub was used to run the app and **not committed**. | Riddhim to check his machine for the original |
| U2 | Deleting a branch that has students but no subjects | Fails with HTTP 500, same as with subjects (same `nullable=False` + no-cascade pattern). **Inferred, not run.** | Try it on a throwaway database |
| U3 | ~~Landing-page illustration missing from the screenshot~~ | **Resolved**: the domain became reachable and the screenshot was re-taken | |
| U4 | Checkboxes are checked structurally (fields, rectangles, appearance streams), but not clicked in a real viewer | They work in Chrome/Edge (PDFium) and Acrobat; Firefox (pdf.js) also supports them | Click them in Edge |
| U5 | Arrow characters (→ ↑) fall back to Liberation Sans, because the latin font subsets don't include U+2192 | Visually fine | Look at the arrows in the PDF |

---

## 7. Test accounts (local only)

| Username | Password | Role | Created by |
|---|---|---|---|
| `asha_demo` | `Demo@1234` | Student (Computer Science) | the screenshot script, via `/register` |
| `link_test` | `Demo@1234` | Student (Computer Science) | the link-check script, via `/register` |
| `admin` | the seeded default from `models.py` | Quiz Master | the app's own seeding |

These accounts and the demo content created while testing (Civil Engineering branch, "Surveying" subject, "Levelling" chapter, etc.) existed only in the throwaway database copy. **The committed `instance/db.sqlite3` was not modified.**

---

## 8. Verification (final)

### 8.1 The PDFs

| Check | Student | Quiz Master |
|---|---|---|
| Pages | 14 | 16 |
| Page overflow (build check) | none | none |
| Pages with more than 25mm empty (auto-fit report) | none | none |
| Internal links / broken | 199 / 0 | 272 / 0 |
| Bookmark entries | 23 | 25 |
| Opens with bookmark panel | yes (`/UseOutlines`) | yes |
| Fillable checkboxes | 5 | 12 |
| Fonts embedded | all (Irish Grover, Poppins, Inter, plus fallbacks for emoji and kaomoji) | all |
| Metadata (Title, Author = Riddhim Rathor, Subject, Keywords) | yes | yes |
| Every page looked at as an image | yes | yes |

### 8.2 The links in the app (link-check script run against the live app): 21/21 passed

- `/manual` serves the Student PDF to anyone, inline, with a readable filename
- `/admin/manual`: logged-out visitors are redirected to login, students are redirected with "Access restricted", Quiz Masters get the PDF inline
- The Quiz Master PDF isn't reachable at `/manuals/...` or `/static/manuals/...` (404)
- The landing footer link reads "User Manual", has `rel="noopener noreferrer"`, and opens the PDF in a **new tab**
- The homepage and profile headers each have the icon, which opens the PDF in a new tab, and neither page ever shows the Quiz Master link
- The Admin home icon opens `/admin/manual` in a new tab
- All three ⤓ icons download a real PDF (checked by its `%PDF-` header) named "Quizles User Manual - Student.pdf" or "… - Quiz Master.pdf"

### 8.3 Repository tooling

The repo has no linter, type-checker or test suite (AGENTS.md section 4 allows saying so). `python -m py_compile routes.py` passes. The app was started and every page with a new link was loaded and checked as above.

---

## 9. Bugs and quirks found (not fixed, as instructed)

Severity: **High** = data loss, security or crash on a common action · **Medium** = feature doesn't work · **Low** = cosmetic, or a rare edge case.

| # | Severity | Where | What happens | Evidence | Likely cause | How the manual handles it |
|---|---|---|---|---|---|---|
| B1 | High | `app.py:5` | The app won't start: `ModuleNotFoundError: commands` | Import with no matching file | `commands.py` was never committed | n/a (setup issue) |
| B2 | Low | `README.md` | The install steps say `python main.py`, which doesn't exist | Repo listing | The entry point is `app.py` | n/a |
| B3 | High (security) | `routes.py` `manage_chapter`, `delete_chapter` | **Any logged-in student can open Manage Chapters**, and the add/delete endpoints have the same missing check | A student's GET returned 200 (the POST paths were read in code, not run) | `@admin_only` missing | Not in the manuals (would advertise it) |
| B4 | Medium (privacy) | `routes.py` `admin_search` | Any logged-in student can search **all users' names and emails** | A student's GET returned 200 | `@admin_only` missing | Not in the manuals |
| B5 | High (security) | `models.py` `create_admin` | Default credentials `admin` / `admin123` are hard-coded and shown in a public repo | Code | | The manual doesn't print them (D17) |
| B6 | Medium | Dashboard: "Users Count per Branch" | Bars labelled `true`/`false`, counts wrong (12 and 3 with 3 users) | Chart data in the page source | `group_by(User.branch)` groups by a relationship, not `branch_id`/`Branch.name` | "Good to know" box |
| B7 | Medium | Manage Subjects → Edit | The form opens empty; saving moves the subject to whichever branch the dropdown shows | Flow run (name updated, branch reset to 1) | The route never fills the form from `subject_id` | Steps + "Good to know" |
| B8 | Medium | Manage Subjects → Delete | Confirms, then nothing happens | Flow run (subject still there) | The route doesn't handle `delete_subject_id` | "Good to know" + FAQ |
| B9 | Medium | Profile: "Correct vs Wrong" | "correct" = total marks and "wrong" = attempts − marks, which can go **negative** | `routes.py` profile query; screenshot | Mixes attempt counts with marks | Student FAQ: "trust the Quizzes Attempted list" |
| B10 | Medium | Manage Chapters → Edit | No effect | Flow run (POST 200, no change) | The row form has no `chapter_id` or CSRF token, so `validate_on_submit` fails silently | "Good to know" |
| B11 | Medium | Manage Questions → Edit | The form opens empty; saving adds a **new** question | Flow run | The route ignores `edit_id`; the template expects an `edit_question` variable that's never passed | "Good to know" + workaround |
| B12 | High | Delete a branch with subjects (or students, see U2) | HTTP 500, nothing deleted | Flow run | `nullable=False` foreign keys without cascade or guard | Warning box |
| B13 | High | Delete a chapter with quizzes | HTTP 500 | Flow run + server log (`NOT NULL constraint failed: quiz.chapter_id`) | Same | Warning box |
| B14 | High | Delete a quiz with questions **or** attempts | HTTP 500; an attempted quiz can never be deleted | Flow run + log (`question.quiz_id`) | Same | Warning box + "rename it (retired)" workaround |
| B15 | High | Delete a student who has attempts | HTTP 500; they can never be deleted | Flow run | `score.user_id` NOT NULL | Warning box |
| B16 | Medium | Manage Questions: "Correct Answer" | Accepts any integer (7 was saved), making the question impossible to answer correctly | Flow run | No range check (the form validator isn't used) | Warning box |
| B17 | Low | Manage Questions → Delete | No confirmation, unlike every other Delete | Flow run (no dialog) | Missing `onclick="return confirm(...)"` | Called out in the legend and box |
| B18 | Medium | Manage Users → Add | "Confirm Password" isn't checked | Flow run (created with a mismatch) | The route skips the `UserForm` validators | Legend note |
| B19 | Medium | Manage Users → Edit | Saving does nothing | Flow run | The form has no hidden `user_id`, so POST goes down the "add" path and creates nothing without a password | "Good to know" (D16) |
| B20 | Medium | Register with an existing email | HTTP 500 | Flow run | Unique constraint not checked before insert | Student FAQ |
| B21 | Low | Register: Date of Birth | Required but thrown away | No column in `User` | | Legend says it isn't stored |
| B22 | Low | Quiz timer | Restarts if the page is reloaded; the server doesn't enforce the time limit | `quiz.html:157` sets `timeLeft` on load; the POST handler has no time check | Client-side only | Not in the manuals (would invite misuse) |
| B23 | Low | "No. of Questions" on a quiz | Ignored; students get every question | `routes.py` quiz view | | "Good to know" |
| B24 | Low | End page score | Shows "marks / number of questions"; misleading if a question is worth more than 1 mark | `end_quiz` route | | Scoring table |
| B25 | Low | Dashboard | Page titled "Admin Profile"; name is blank; email is hard-coded `admin@quizles.com` | `admin_dashboard.html` | | Caption notes the title |
| B26 | Low | Fonts | Inter, Poppins, Pacifico, Inria Sans, Timmana, Inknut Antiqua and Sansita are used but never loaded, so browsers show fallbacks | Template `<link>`s | | n/a |
| B27 | Low | External assets | The landing illustration is hot-linked from Freepik (now redirects) and the profile picture from Pinterest; both can break | Templates | | n/a |

---

## 10. Files changed

| File | Purpose |
|---|---|
| `manuals/user-manual-student.pdf` | The Student manual (public, `/manual`) |
| `manuals/user-manual-quiz-master.pdf` | The Quiz Master manual (`/admin/manual`, admins only) |
| `routes.py` | +2 routes (`student_manual`, `quiz_master_manual`); imports `os`, `send_from_directory`, `current_app` |
| `templates/index.html` | New footer with "User Manual" + ⤓ |
| `templates/user/homepage.html`, `templates/user/profile.html` | "?" + ⤓ icons in the header, plus their CSS |
| `templates/admin/admin_home.html` | "?" + ⤓ icons (Quiz Master manual) in the header, plus their CSS |
| `manuals/WORKLOG.md` | This file (kept next to the PDFs; see D29) |

**Not in the codebase (by design, D28):** the build and screenshot tooling, templates, screenshots, fonts and test scripts; the stub `commands.py` (U1); and the throwaway database copy. The committed `instance/db.sqlite3` is unchanged.

**To update the manuals later:** run the `make-user-manuals` skill (or the `user-manual-writer` subagent) on this codebase again. It reads this log first, so earlier decisions and answers carry over.

## 11. Open items

- Review and merge the PR
- U1: find or recreate `commands.py`, otherwise the app doesn't start for anyone who clones it
- Section 9: the bugs, especially B3–B5 (security) and B12–B15 (deletes that crash), left unfixed as instructed. If they're fixed later, rebuild the manuals: several "Good to know" boxes will then be out of date (each one maps to a bug number in the table).
