"""Render HTML (site.py), then export every page to PDF and PNG and copy diagrams as SVG.

One run regenerates everything under out/ from scratch, so HTML, PDF, PNG and SVG always come
from the same content. Slides that overflow their 1920x1080 frame fail the build.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfWriter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sitegen import OUT, BuildError, content_hash, render_all  # noqa: E402

SLIDE_W, SLIDE_H = 1920, 1080
# How far the lowest piece of slide content reaches past the top of the footer (0 if clear).
FOOT_CLASH = """(() => {
  const foot = document.querySelector('main .foot, main .footer, main > footer');
  if (!foot) return 0;
  const top = foot.getBoundingClientRect().top;
  let low = 0;
  for (const el of document.querySelectorAll('main *')) {
    if (foot.contains(el) || el.closest('.foot, .footer, footer')) continue;
    if (!el.children.length || ['P', 'H1', 'H2', 'H3', 'TABLE', 'LI', 'svg'].includes(el.tagName)) {
      const r = el.getBoundingClientRect();
      if (r.height > 0) low = Math.max(low, r.bottom);
    }
  }
  return Math.max(0, Math.round(low - top));
})()"""
BOARD_W = 1600


def launch(pw):
    exe = os.environ.get("CHROME_PATH")
    return pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch()


def export(only: str | None, formats: set[str]) -> dict:
    colls = render_all(only)
    manifest = {"content_sha256": content_hash(), "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "collections": {}}
    problems: list[str] = []
    with sync_playwright() as pw:
        browser = launch(pw)
        for c in colls:
            entry = manifest["collections"][c.id] = {"title": c.meta["title"], "kind": c.kind, "pages": []}
            pdf_dir, png_dir, svg_dir = (OUT / f / c.id for f in ("pdf", "png", "svg"))
            for d in (pdf_dir, png_dir):
                d.mkdir(parents=True, exist_ok=True)
            w = SLIDE_W if c.kind == "slide" else BOARD_W
            page = browser.new_page(viewport={"width": w, "height": SLIDE_H}, device_scale_factor=1)
            pdfs = []
            for p in c.pages:
                url = (OUT / "html" / c.id / f"{p['file']}.html").resolve().as_uri()
                page.goto(url)
                page.evaluate("document.documentElement.classList.add('export'); document.querySelector('main').style.zoom = ''")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(50)
                if c.kind == "slide":
                    over = page.evaluate("(() => { const m = document.querySelector('main'); return m.scrollHeight - m.clientHeight; })()")
                    if over > 1:
                        problems.append(f"{c.id}/{p['id']}: content overflows the slide by {over}px")
                    clash = page.evaluate(FOOT_CLASH)
                    if clash > 1:
                        problems.append(f"{c.id}/{p['id']}: content runs {clash}px into the footer")
                    h = SLIDE_H
                else:
                    h = page.evaluate("Math.ceil(document.querySelector('main').getBoundingClientRect().height)")
                page.set_viewport_size({"width": w, "height": h})
                if "png" in formats:
                    page.screenshot(path=str(png_dir / f"{p['file']}.png"), full_page=False)
                if "pdf" in formats:
                    f = pdf_dir / f"{p['file']}.pdf"
                    page.pdf(path=str(f), width=f"{w}px", height=f"{h}px", print_background=True,
                             margin={"top": "0", "right": "0", "bottom": "0", "left": "0"}, page_ranges="1")
                    pdfs.append(f)
                entry["pages"].append({"n": p["n"], "id": p["id"], "file": p["file"], "height": h})
                page.set_viewport_size({"width": w, "height": SLIDE_H})
            page.close()
            if pdfs:
                merged = PdfWriter()
                for f in pdfs:
                    merged.append(str(f))
                merged.write(str(pdf_dir / f"{c.id}.pdf"))
                merged.close()
            if "svg" in formats and c.diagrams.is_dir():
                svg_dir.mkdir(parents=True, exist_ok=True)
                for s in sorted(c.diagrams.glob("*.svg")):
                    shutil.copy(s, svg_dir / s.name)
        browser.close()
    manifest["problems"] = problems
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", help="build a single collection by id")
    ap.add_argument("--formats", default="pdf,png,svg", help="comma list among pdf,png,svg (HTML is always built)")
    a = ap.parse_args()
    try:
        m = export(a.only, set(a.formats.split(",")))
    except BuildError as e:
        sys.exit(str(e))
    n = sum(len(c["pages"]) for c in m["collections"].values())
    print(f"built {n} pages in {len(m['collections'])} collections")
    if m["problems"]:
        sys.exit("layout problems:\n  " + "\n  ".join(m["problems"]))


if __name__ == "__main__":
    main()
