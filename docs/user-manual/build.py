"""Build the Quizles user manuals (HTML -> PDF).

    pip install -r requirements-docs.txt && python -m playwright install chromium
    python build.py              # builds every manual into dist/
    python build.py --publish    # also copies them to where the app serves them

Steps per manual:
  1. render src/<manual>.html.j2 with Jinja (screens/figures.json gives marker positions)
  2. open it in headless Chromium, fill in page numbers (footer, contents, task index),
     check that no page overflows, and record where the checklist boxes are
  3. print to A4 PDF with a bookmark outline and tagged structure
  4. post-process with pypdf: metadata, open with bookmarks panel visible,
     and real (fillable) checkboxes on top of the drawn ones
"""
import json
import shutil
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, BooleanObject, DictionaryObject, FloatObject, NameObject,
                           NumberObject, StreamObject, TextStringObject)

HERE = Path(__file__).parent
SRC, DIST = HERE / "src", HERE / "dist"
REPO = HERE.parent.parent

PREPARED_BY = "Riddhim Rathor"
VERSION = "1.0"
DATE = "December 2026"
APP_VERSION = "Quizles V1"

MANUALS = [
    dict(slug="student", template="student.html.j2",
         title="Quizles User Manual: Student",
         subject="How to register, take quizzes and track your scores in Quizles",
         publish=REPO / "manuals" / "user-manual-student.pdf"),                   # public, via /manual
    dict(slug="quiz-master", template="quiz-master.html.j2",
         title="Quizles User Manual: Quiz Master",
         subject="How to manage branches, subjects, chapters, quizzes, questions and users in Quizles",
         publish=REPO / "manuals" / "user-manual-quiz-master.pdf"),             # served by /admin/manual only
]

AUTOFIT_JS = r"""
() => {
  // Fill each page's empty space instead of leaving a big gap at the bottom.
  const pages = [...document.querySelectorAll('.page:not(.cover)')];
  const mm = pages[0].getBoundingClientRect().width / 210;
  const report = [];
  pages.forEach(p => {
    const idx = [...document.querySelectorAll('.page')].indexOf(p) + 1;
    const kids = () => [...p.querySelectorAll(':scope > *:not(.nav):not(.foot)')];
    const limit = () => p.querySelector('.foot').getBoundingClientRect().top - 3 * mm;
    const bottom = () => Math.max(...kids().map(k => k.getBoundingClientRect().bottom));
    const fits = () => bottom() <= limit() && p.scrollWidth <= p.clientWidth + 1;
    if (!fits()) return;
    // 1. grow screenshots that are narrower than their container
    p.querySelectorAll('figure').forEach(f => {
      let w = parseFloat(f.style.width) || 100;
      while (w < 100) { f.style.width = (w + 1) + '%'; if (!fits()) { f.style.width = w + '%'; break; } w += 1; }
    });
    // 2. widen the screenshot's column in two-column layouts
    p.querySelectorAll('.cols').forEach(c => {
      const cs = [...c.children]; if (cs.length !== 2) return;
      const fi = cs.findIndex(x => x.querySelector(':scope > figure')); if (fi < 0) return;
      for (let k = 1.4; k <= 2.6; k += 0.1) {
        const prev = c.style.gridTemplateColumns;
        c.style.gridTemplateColumns = fi === 0 ? `${k}fr 1fr` : `1fr ${k}fr`;
        if (!fits()) { c.style.gridTemplateColumns = prev; break; }
      }
    });
    // 3. slightly larger text (capped, so pages stay consistent)
    let fs = 9.6;
    while (fs < 10.6) { p.style.fontSize = (fs + 0.2) + 'pt'; if (!fits()) { p.style.fontSize = fs + 'pt'; break; } fs += 0.2; }
    // 4. share what is left between the blocks (max 9 mm per gap)
    const ks = kids(); const free = limit() - bottom();
    if (free > 0 && ks.length > 1) {
      const g = Math.min(free / (ks.length - 1), 9 * mm);
      ks.slice(1).forEach(k => { k.style.marginTop = (parseFloat(getComputedStyle(k).marginTop) + g) + 'px'; });
    }
    // 5. inside two-column blocks, share each column's own leftover between its items
    p.querySelectorAll(':scope > .cols').forEach(c => {
      const colLimit = c.getBoundingClientRect().bottom;
      [...c.children].forEach(col => {
        const items = [...col.children]; if (items.length < 2) return;
        const gap = Math.min((colLimit - items[items.length - 1].getBoundingClientRect().bottom) / (items.length - 1), 8 * mm);
        if (gap > 0) items.slice(1).forEach(k => { k.style.marginTop = (parseFloat(getComputedStyle(k).marginTop) + gap) + 'px'; });
      });
    });
    const left = (limit() - bottom()) / mm;
    if (left > 25) report.push(`page ${idx}: still ${Math.round(left)} mm empty`);
  });
  return report;
}
"""

PAGE_JS = r"""
() => {
  const pages = [...document.querySelectorAll('.page')];
  pages.forEach((p, i) => { const s = p.querySelector('.foot .pg'); if (s) s.textContent = i + 1; });
  const pageOf = el => pages.findIndex(p => p.contains(el)) + 1;
  const missing = [];
  document.querySelectorAll('[data-toc]').forEach(s => {
    const t = document.getElementById(s.dataset.toc);
    if (t) s.textContent = pageOf(t); else missing.push(s.dataset.toc);
  });
  document.querySelectorAll('a[href^="#"]').forEach(a => {
    if (!document.getElementById(a.getAttribute('href').slice(1))) missing.push('link:' + a.getAttribute('href'));
  });
  const overflow = [];
  pages.forEach((p, i) => {
    const pr = p.getBoundingClientRect();
    const foot = p.querySelector('.foot');
    const limit = foot ? foot.getBoundingClientRect().top - 1 : pr.bottom;
    p.querySelectorAll(':scope > *:not(.nav):not(.foot)').forEach(c => {
      const b = c.getBoundingClientRect();
      if (b.bottom > limit + 0.5 || b.right > pr.right + 0.5) overflow.push(`page ${i + 1}: ${c.tagName}.${c.className} ends ${Math.round(b.bottom - limit)}px past the limit`);
    });
  });
  const pxPerMm = pages[0].getBoundingClientRect().width / 210;
  const checks = [...document.querySelectorAll('.pdf-check')].map(c => {
    const b = c.getBoundingClientRect(), p = pages[pageOf(c) - 1].getBoundingClientRect();
    return { name: c.dataset.name, page: pageOf(c) - 1,
             x: (b.left - p.left) / pxPerMm, y: (b.top - p.top) / pxPerMm,
             w: b.width / pxPerMm, h: b.height / pxPerMm };
  });
  const headings = [...document.querySelectorAll('h1, h2, h3, h4, h5, h6')].map(h => h.textContent.replace(/\s+/g, ' ').trim());
  return { pages: pages.length, missing, overflow, checks, headings };
}
"""

MM = 72 / 25.4


def checkbox_appearance(w, h, on):
    s = StreamObject()
    if on:  # teal tick
        data = (f"q 0.180 0.427 0.463 RG 1.6 w 1 J 1 j {w*0.2:.2f} {h*0.52:.2f} m {w*0.42:.2f} {h*0.26:.2f} l "
                f"{w*0.82:.2f} {h*0.78:.2f} l S Q")
    else:
        data = ""
    s._data = data.encode()
    s.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
              NameObject("/BBox"): ArrayObject([FloatObject(0), FloatObject(0), FloatObject(w), FloatObject(h)])})
    return s


def fix_outline_titles(writer, headings):
    """Chromium builds bookmark titles from the painted text runs, so headings with a
    text-shadow come out doubled ("ContentsContents"). Replace every title, in document
    order, with the heading's real text."""
    root = writer._root_object.get("/Outlines")
    if root is None:
        return
    items = []

    def walk(node):
        while node is not None:
            node = node.get_object()
            items.append(node)
            if "/First" in node:
                walk(node["/First"])
            node = node.get("/Next")

    walk(root.get_object().get("/First"))
    if len(items) != len(headings):
        print(f"  outline has {len(items)} entries but the page has {len(headings)} headings; titles left as-is")
        return
    for node, text in zip(items, headings):
        node[NameObject("/Title")] = TextStringObject(text)


def postprocess(pdf_in, pdf_out, m, checks, headings):
    reader = PdfReader(pdf_in)
    writer = PdfWriter(clone_from=reader)
    fix_outline_titles(writer, headings)
    writer.add_metadata({"/Title": m["title"], "/Author": PREPARED_BY, "/Subject": m["subject"],
                         "/Keywords": "Quizles, user manual, " + m["slug"], "/Creator": "user-manual-writer agent"})
    writer.page_mode = "/UseOutlines"
    writer._root_object[NameObject("/ViewerPreferences")] = DictionaryObject(
        {NameObject("/DisplayDocTitle"): BooleanObject(True)})
    fields = ArrayObject()
    for c in checks:
        page = writer.pages[c["page"]]
        ph = float(page.mediabox.height)
        x0, y1 = c["x"] * MM, ph - c["y"] * MM
        w, h = c["w"] * MM, c["h"] * MM
        on, off = writer._add_object(checkbox_appearance(w, h, True)), writer._add_object(checkbox_appearance(w, h, False))
        annot = DictionaryObject({
            NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/Widget"),
            NameObject("/FT"): NameObject("/Btn"), NameObject("/T"): TextStringObject(c["name"]),
            NameObject("/TU"): TextStringObject("Tick when done"),
            NameObject("/Rect"): ArrayObject([FloatObject(x0), FloatObject(y1 - h), FloatObject(x0 + w), FloatObject(y1)]),
            NameObject("/V"): NameObject("/Off"), NameObject("/AS"): NameObject("/Off"), NameObject("/F"): NumberObject(4),
            NameObject("/MK"): DictionaryObject(),
            NameObject("/AP"): DictionaryObject({NameObject("/N"): DictionaryObject({
                NameObject("/Yes"): on, NameObject("/Off"): off})}),
            NameObject("/P"): page.indirect_reference,
        })
        ref = writer._add_object(annot)
        if "/Annots" not in page:
            page[NameObject("/Annots")] = ArrayObject()
        page["/Annots"].append(ref)
        fields.append(ref)
    if fields:
        writer._root_object[NameObject("/AcroForm")] = DictionaryObject(
            {NameObject("/Fields"): fields, NameObject("/NeedAppearances"): BooleanObject(False)})
    with open(pdf_out, "wb") as fh:
        writer.write(fh)


def main():
    publish = "--publish" in sys.argv
    DIST.mkdir(exist_ok=True)
    figs = json.loads((SRC / "screens" / "figures.json").read_text())
    env = Environment(loader=FileSystemLoader(SRC), autoescape=False, trim_blocks=True, lstrip_blocks=True)
    ok = True
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        only = [a for a in sys.argv[1:] if not a.startswith('--')]
        for m in MANUALS:
            if only and m['slug'] not in only:
                continue
            html = env.get_template(m["template"]).render(
                figs=figs, manual_title=m["title"], prepared_by=PREPARED_BY, version=VERSION,
                date=DATE, app_version=APP_VERSION)
            html_path = SRC / f"_{m['slug']}.html"      # rendered HTML sits next to its assets
            html_path.write_text(html, encoding="utf-8")
            page = browser.new_page()
            page.goto(html_path.as_uri(), wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            for note in page.evaluate(AUTOFIT_JS):
                print(f"  [{m['slug']}] sparse: {note}")
            info = page.evaluate(PAGE_JS)
            for problem in info["missing"] + info["overflow"]:
                print(f"  [{m['slug']}] PROBLEM: {problem}"); ok = False
            raw = DIST / f"_{m['slug']}.raw.pdf"
            page.pdf(path=str(raw), format="A4", print_background=True, prefer_css_page_size=True,
                     outline=True, tagged=True)
            page.close()
            out = DIST / f"user-manual-{m['slug']}.pdf"
            postprocess(raw, out, m, info["checks"], info["headings"])
            raw.unlink()
            print(f"built {out.name}: {info['pages']} pages, {len(info['checks'])} checkboxes, "
                  f"{out.stat().st_size // 1024} KB")
            if publish:
                m["publish"].parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(out, m["publish"])
                print(f"  published to {m['publish'].relative_to(REPO)}")
        browser.close()
    if not ok:
        sys.exit("build finished with problems (see above)")


if __name__ == "__main__":
    main()
