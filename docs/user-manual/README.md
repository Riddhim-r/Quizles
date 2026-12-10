# Quizles user manuals

There are two PDF manuals, one per user role:

| Manual | File in the app | URL | Who can open it |
|---|---|---|---|
| Student (includes logged-out visitors) | `manuals/user-manual-student.pdf` | `/manual` | Everyone (linked in the landing-page footer and the student header) |
| Quiz Master | `manuals/user-manual-quiz-master.pdf` | `/admin/manual` | Quiz Masters only (linked in the Admin home header) |

The decision log is in [`WORKLOG.md`](WORKLOG.md).

## Rebuilding after the app changes

```bash
cd docs/user-manual
pip install -r requirements-docs.txt
python -m playwright install chromium

# 1. Re-take screenshots. Run the app on a THROWAWAY copy of instance/db.sqlite3,
#    because the script registers a demo student and takes quizzes.
python capture.py http://127.0.0.1:5000

# 2. Build the PDFs into dist/ and copy them to manuals/, where the app serves them
python build.py --publish

# 3. Check the links in the running app (new tab, download, who can open what)
python verify_links.py http://127.0.0.1:5000
```

`build.py` fails if any page overflows, any internal link points nowhere, or any contents entry has no target. It also lists pages that are still mostly empty after its auto-fit pass. Fix the template, then rebuild.

## Layout

```
capture.py            screenshots + marker positions  -> src/screens/
build.py              Jinja -> HTML -> auto-fit -> Chromium PDF -> pypdf post-processing
verify_links.py       checks the manual links inside the running app
src/manual.css        the Quizles look (colours, fonts, shapes taken from templates/)
src/macros.html.j2    page frame, annotated screenshots, callouts, checklist boxes
src/student.html.j2   Student manual content
src/quiz-master.html.j2  Quiz Master manual content
assets/fonts/         Irish Grover, Poppins, Inter (SIL Open Font License)
```

To change wording, edit the `.html.j2` files. Every page is a fixed A4 sheet, so if you add text and the build reports an overflow, move content to a new `{% call u.page(...) %}` block.
