"""Load, validate and render every collection under content/.

A collection is a folder with collection.yaml, pages/<id>.yaml, sources.yaml and optionally
glossary.yaml and diagrams/*.svg. Page numbers, footers, board references and the index,
glossary and sources pages are all computed here, so they can never drift from the content.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader
from markdown_it import MarkdownIt
from markupsafe import Markup, escape

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
OUT = ROOT / "out"

BLOCK_FIELDS = {
    "text": {"md", "small", "span"},
    "tag": {"tag"}, "cap": {"text"},
    "card": {"title", "tag", "body", "ref", "formula", "accent", "cap", "small", "blocks", "after", "style", "span"},
    "stat": {"big", "body", "ref", "accent"},
    "flow": {"nodes"}, "grid": {"cols", "template", "gap", "items"}, "stack": {"gap", "items"},
    "strip": {"md"}, "table": {"columns", "rows", "caption"}, "lanes": {"lanes"},
    "cells": {"caption", "rows"}, "tokens": {"rows"}, "bars": {"rows"},
    "diagram": {"src", "caption", "align"}, "index": {"cols", "all"},
    "glossary": set(), "sources": set(), "html": {"html"},
}
TAGS = {"established", "emerging", "contested", "limits", "early", "available"}
PAGE_FIELDS = {"id", "nav", "heading", "sub", "kicker", "layout", "blocks", "notes", "section_class", "foot"}
SOURCE_STATUS = {"verified", "secondary", "memory", "unverified", "derived", "cited"}


class BuildError(Exception):
    pass


def _load(path: Path):
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


class Collection:
    def __init__(self, folder: Path):
        self.folder = folder
        self.meta = _load(folder / "collection.yaml")
        self.id = self.meta["id"]
        if self.id != folder.name:
            raise BuildError(f"{folder}: collection id '{self.id}' must match its folder name")
        self.kind = self.meta["kind"]
        self.pages = []
        for n, pid in enumerate(self.meta["pages"], 1):
            p = _load(folder / "pages" / f"{pid}.yaml")
            p["n"] = n
            p["file"] = f"{n:02d}-{pid}"
            self.pages.append(p)
        self.by_id = {p["id"]: p for p in self.pages}
        src = folder / "sources.yaml"
        self.sources = _load(src) if src.exists() else []
        self.sources_by_id = {s["id"]: s for s in self.sources}
        gl = folder / "glossary.yaml"
        self.glossary_raw = _load(gl) if gl.exists() else []
        self.diagrams = folder / "diagrams"

    # ---- validation -------------------------------------------------------------
    def validate(self) -> list[str]:
        errs: list[str] = []
        if self.kind not in ("board", "slide"):
            errs.append(f"{self.id}: kind must be 'board' or 'slide'")
        if self.meta.get("style") and not (self.folder / self.meta["style"]).is_file():
            errs.append(f"{self.id}: style file '{self.meta['style']}' not found")
        listed = set(self.meta["pages"])
        on_disk = {p.stem for p in (self.folder / "pages").glob("*.yaml")}
        for extra in sorted(on_disk - listed):
            errs.append(f"{self.id}: pages/{extra}.yaml exists but is not listed in collection.yaml")
        used_refs: set[str] = set()
        for p in self.pages:
            where = f"{self.id}/{p.get('id')}"
            if p.get("id") not in listed:
                errs.append(f"{where}: id does not match its file name")
            for k in set(p) - PAGE_FIELDS - {"n", "file"}:
                errs.append(f"{where}: unknown page field '{k}'")
            for k in ("nav", "heading"):
                if not p.get(k):
                    errs.append(f"{where}: missing '{k}'")
            for b in p.get("blocks") or []:
                self._check_block(b, where, errs, used_refs)
            for m in re.finditer(r"\[\[[pP]:([\w-]+)(?:\.\.([\w-]+))?\]\]", yaml.safe_dump(p)):
                for g in m.groups():
                    if g and g not in self.by_id:
                        errs.append(f"{where}: link to unknown page '{g}'")
        ids = [s.get("id") for s in self.sources]
        for d in {i for i in ids if ids.count(i) > 1}:
            errs.append(f"{self.id}/sources: duplicate id '{d}'")
        for s in self.sources:
            if s.get("status", "verified") not in SOURCE_STATUS:
                errs.append(f"{self.id}/sources/{s.get('id')}: status must be one of {sorted(SOURCE_STATUS)}")
            if s["id"] not in used_refs and not s.get("listed_only"):
                errs.append(f"{self.id}/sources/{s['id']}: never cited (cite it, or mark listed_only: true)")
        for g in self.glossary_raw:
            for pid in g.get("pages", []):
                if pid not in self.by_id:
                    errs.append(f"{self.id}/glossary/{g.get('term')}: unknown page '{pid}'")
        return errs

    def _check_block(self, b, where, errs, used_refs):
        t = b.get("type") if isinstance(b, dict) else None
        if t not in BLOCK_FIELDS:
            errs.append(f"{where}: unknown block type {t!r}")
            return
        for k in set(b) - BLOCK_FIELDS[t] - {"type"}:
            errs.append(f"{where}: block '{t}' has unknown field '{k}'")
        if b.get("tag") and b["tag"] not in TAGS:
            errs.append(f"{where}: unknown tag '{b['tag']}' (use one of {sorted(TAGS)})")
        for r in _as_list(b.get("ref")):
            if r not in self.sources_by_id:
                errs.append(f"{where}: unknown source '{r}'")
            used_refs.add(r)
        for row in b.get("rows") or []:
            if isinstance(row, list):
                for c in row:
                    if isinstance(c, dict) and c.get("tag") and c["tag"] not in TAGS:
                        errs.append(f"{where}: unknown tag '{c['tag']}' in table")
        if t == "diagram" and not (self.diagrams / b.get("src", "")).is_file():
            errs.append(f"{where}: diagram file '{b.get('src')}' not found in diagrams/")
        if b.get("type") == "table" and b.get("columns"):
            for i, r in enumerate(b.get("rows") or []):
                if len(r) != len(b["columns"]):
                    errs.append(f"{where}: table row {i + 1} has {len(r)} cells for {len(b['columns'])} columns "
                                f"(an unquoted comma in YAML?)")
        for c in (b.get("items") or []) + (b.get("blocks") or []):
            self._check_block(c, where, errs, used_refs)

    # ---- computed data ------------------------------------------------------------
    def glossary(self):
        out = []
        for g in sorted(self.glossary_raw, key=lambda g: g["term"].lower()):
            out.append({"term": g["term"], "def": g["def"], "boards": [self.by_id[p]["n"] for p in g.get("pages", [])]})
        return out


def _as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def collections() -> list[Collection]:
    return [Collection(f) for f in sorted(CONTENT.iterdir()) if (f / "collection.yaml").is_file()]


# ---- rendering ---------------------------------------------------------------------
_md = MarkdownIt("commonmark", {"html": True, "typographer": False}).enable("table")


def _prep(text: str, coll: Collection) -> str:
    text = str(text)
    word = "board" if coll.kind == "board" else "slide"
    text = re.sub(r"\[\[([pP]):([\w-]+)\.\.([\w-]+)\]\]",
                  lambda m: f"{(word.capitalize() if m.group(1) == 'P' else word)}s "
                            f"{coll.by_id[m.group(2)]['n']}–{coll.by_id[m.group(3)]['n']}", text)
    text = re.sub(r"\[\[([pP]):([\w-]+)\]\]",
                  lambda m: f"{word.capitalize() if m.group(1) == 'P' else word} {coll.by_id[m.group(2)]['n']}", text)
    text = re.sub(r"==(.+?)==", r'<span class="l">\1</span>', text)
    return text


def _code_as_term(html: str) -> str:
    return html.replace("<code>", '<code class="k">')


def make_env(coll: Collection) -> Environment:
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["md"] = lambda s: Markup(_code_as_term(_md.render(_prep(s, coll))))
    env.filters["mdi"] = lambda s: Markup(_code_as_term(_md.renderInline(_prep(s, coll))))

    def cite(ref):
        return Markup(" · ".join(escape(coll.sources_by_id[r]["short"]) for r in _as_list(ref)))

    def svg(src):
        raw = (coll.diagrams / src).read_text(encoding="utf-8")
        raw = re.sub(r"<\?xml[^>]*>\s*", "", raw)
        return Markup(raw)

    env.filters["cite"] = cite
    env.filters["svg"] = svg
    return env


def render_all(only: str | None = None, out: Path = OUT) -> list[Collection]:
    colls = collections()
    if only:
        colls = [c for c in colls if c.id == only]
        if not colls:
            raise BuildError(f"no collection '{only}'")
    errs = [e for c in colls for e in c.validate()]
    if errs:
        raise BuildError("validation failed:\n  " + "\n  ".join(errs))
    html_root = out / "html"
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    shutil.copytree(ROOT / "assets", out / "assets", dirs_exist_ok=True)
    for c in colls:
        env = make_env(c)
        style = c.meta.get("style")  # a collection with its own stylesheet uses the deck template
        tpl = env.get_template("deck.html.j2" if style else "page.html.j2")
        d = html_root / c.id
        d.mkdir(parents=True)
        if style:
            shutil.copy(c.folder / style, d / style)
        ctx = {"collection": c.meta | {"kind": c.kind}, "collection_pages": c.pages,
               "glossary": c.glossary(), "sources_list": c.sources, "root": "../../"}
        for p in c.pages:
            (d / f"{p['file']}.html").write_text(tpl.render(page=p, **ctx), encoding="utf-8")
    idx = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True).get_template("index.html.j2")
    (out / "index.html").write_text(idx.render(collections=[{"id": c.id, "title": c.meta["title"], "description": c.meta.get("description"), "kind": c.kind, "pages": c.pages}
                                                   for c in sorted(colls, key=lambda c: (c.meta.get("order", 99), c.id))]), encoding="utf-8")
    return colls


def content_hash() -> str:
    h = hashlib.sha256()
    for f in sorted(p for d in (CONTENT, ROOT / "templates", ROOT / "assets") for p in d.rglob("*") if p.is_file()):
        h.update(str(f.relative_to(ROOT)).encode())
        h.update(f.read_bytes())
    return h.hexdigest()


if __name__ == "__main__":
    try:
        cs = render_all(sys.argv[1] if len(sys.argv) > 1 else None)
        print(json.dumps({c.id: len(c.pages) for c in cs}))
    except BuildError as e:
        sys.exit(str(e))
