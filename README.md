# Inside the LLM

Field guides and slide decks on LLM internals — inference, serving, interpretability, evaluation —
written as YAML and rendered to **HTML, PDF, PNG and SVG** by one build. Every format is regenerated
from the same content on every run, so they can never drift apart.

| Collection | Kind | What it covers |
|---|---|---|
| `inference` | 19 boards | The life of a token, layers, speculative decoding, serving, maths, roofline, long context, RAG, multimodal… |
| `interpretability` | 16 boards | How meaning is stored inside an LLM: directions, features, circuits, geometry, weights |
| `sizing`, `decoding`, `transformer`, `context-layer`, `serving`, `eval` | 6 field guides (97 boards) | Deep dives that expand single boards of `inference` |
| `deck-sizing`, `deck-decoding`, `deck-transformer`, `deck-context-layer`, `deck-serving`, `deck-eval` | 6 slide decks (103 slides) | The same deep dives as slides, for presenting |

## Build

```bash
make setup      # once: Python deps + pinned Chromium
make all        # validate + HTML + PDF + PNG + SVG for everything -> out/
make one C=interpretability   # a single collection
make html       # HTML only, fast preview
make check      # validate content without rendering
```

`out/` is generated and git-ignored. CI builds it on every push and publishes the HTML to GitHub
Pages (`.github/workflows/build.yml`).

## Releases

Releases are built only when you ask, by `.github/workflows/release.yml`, in either of two ways:

- **From GitHub:** Actions → *release* → *Run workflow*, enter a version such as `v1.2.0`
  (optional notes, optional draft). It tags the latest commit of the chosen branch.
- **From a terminal:** `make release V=v1.2.0` tags the current commit and pushes the tag.

The release gets one combined PDF per collection, zips of the HTML site, all PDFs, PNGs and SVGs,
the build manifest, and notes listing the commits since the previous release.

Output layout:

```
out/index.html                       entry page listing every collection
out/html/<collection>/NN-<page>.html one page per board or slide
out/pdf/<collection>/NN-<page>.pdf   one PDF per page …
out/pdf/<collection>/<collection>.pdf … and one combined PDF per collection
out/png/<collection>/NN-<page>.png   one image per page
out/svg/<collection>/<diagram>.svg   the standalone diagrams
out/manifest.json                    content hash, build time, page list, layout problems
```

On the web, every page has a navigation bar: previous / next, a page picker, and a link back to the
collection on the index. Keys: ← → (or Page Up / Down) to move, Esc for the index. Pages scale down
to fit the window (slides fit the whole slide on screen). None of this appears in PDFs or PNGs.

Boards are 1600 px wide and as tall as their content. Slides are 1920×1080; a slide whose content
overflows its frame or runs into its footer fails the build (`problems` in `manifest.json`).

## Content format

```
content/<collection>/
  collection.yaml     id, title, order + description (for the index), kind (board | slide), kicker, footer, pages
  pages/<id>.yaml     one board or slide
  sources.yaml        every source, cited from pages by id
  glossary.yaml       optional: terms with the pages that explain them
  diagrams/*.svg      hand-made diagrams, inlined in pages and exported as SVG
```

### A page

```yaml
id: critique                     # must match the file name
nav: The critique                # short name: footer, index, glossary
heading: Features are a lens, not ground truth.
sub: One or two sentences under the heading.
layout: cover                    # optional, slides: cover page
kicker: "Deep dive · …"          # optional: overrides "NN · <collection kicker>"
blocks: [ ... ]                  # see below
notes: |                         # speaker notes: kept as data, not rendered (yet)
  …
```

Page numbers, "N / total" footers, the index, glossary page numbers and the sources page are
computed. Never type a page number: link with `[[p:<id>]]`, which renders as "board 7" or "slide 7".

### Text: Markdown, plus two conventions

| Write | Renders as |
|---|---|
| `**bold**` | emphasis in ink colour |
| `` `term` `` | a monospace term (names of methods, metrics, tools) |
| `==text==` | the emerald accent — one idea per page, sparingly |
| `[[p:geometry]]` | "board 10" — computed from the page order |
| `[[P:geometry]]` | "Board 10", for the start of a sentence |
| `[[p:stream..superposition]]` | "boards 2–4" |
| `- item` | bullet list |

### Blocks

| type | fields | notes |
|---|---|---|
| `card` | `title`, `tag`, `body`, `formula`, `blocks`, `after`, `ref`, `accent`, `cap`, `small` | the workhorse; `blocks` nests other blocks (a table, a flow, a diagram) between `body` and `after` |
| `stat` | `big`, `body`, `ref`, `accent` | a headline number |
| `grid` | `cols` or `template` (CSS), `gap`, `items` | `items` is a list of blocks |
| `stack` | `gap`, `items` | vertical column inside a grid |
| `flow` | `nodes: [{t, x, accent, grow}]` | a left-to-right pipeline with chevrons |
| `lanes` | `lanes: [{label, steps, accent}]` | several labelled pipelines, one per row |
| `table` | `columns` (string or `{label, n: true}` for numeric), `rows`, `caption` | a cell can be `{tag: emerging}` |
| `strip` | `md` | dashed takeaway band |
| `text`, `cap` | `md` / `text` | free paragraph / small uppercase label |
| `cells` | `caption`, `rows: [{label, cells, note}]` | token grids: `1` accent, `q` current, `s` soft, `h` dim, `0` empty |
| `tokens` | `rows: [{label, toks: [{t, kind, chev}]}]` | token pills: `draft`, `ok`, `no`, `bonus` |
| `bars` | `rows: [{label, pct, val, accent}]` | simple horizontal bars |
| `diagram` | `src`, `caption`, `align` | inlines `diagrams/<src>`; also exported as SVG |
| `index` | `cols`, `all` | list of the following pages (or all) |
| `glossary`, `sources` | — | generated from `glossary.yaml` / `sources.yaml` |

Evidence tags (`tag:`): `established`, `emerging`, `contested`, `limits`, `early`, `available`.

### Decks with their own stylesheet

The six decks keep the look they were designed with. Their `collection.yaml` names a stylesheet
(`style: deck.css`, kept next to it), which switches the collection to `templates/deck.html.j2`:

```yaml
kind: slide
style: deck.css          # the deck's own CSS
head: wrap               # kicker + title wrapped in <div class="head"> (wrap) or not (flat)
title_class: title       # class on the <h2> title, if the stylesheet uses one
footer: LLM inference internals · Sizing
```

A deck page has `kicker` and `heading` (rendered as the slide header), optional `foot` (footer text
when it differs from the collection's), `section_class`, `layout: raw` (no generated header: the
cover slides), `notes` (speaker notes, kept but not rendered), and `blocks` — mostly `html` blocks,
one per element of the original slide, using the classes of that deck's stylesheet. Page numbers are
computed. Edit the words in place; reorder slides in `collection.yaml`.

### `html` blocks

`{type: html, html: "…"}` inserts markup as is. The field guides use it only for bespoke visuals
(token rows, cell grids, bars, the expert grid) and the decks for their slide bodies. Prefer a
typed block for anything new.

### Sources

```yaml
- id: korznikov2026
  short: Korznikov et al. 2026          # what cards show
  title: Sanity checks for sparse autoencoders
  url: https://arxiv.org/abs/…          # optional
  status: secondary                     # verified | secondary | memory | unverified | derived | cited
```

`cited` marks references migrated from the original boards as written on the card and not yet
re-checked. Cards cite with `ref: korznikov2026` or `ref: [a, b]`. The build fails on an unknown id and on a
source nobody cites (set `listed_only: true` to keep one deliberately). Anything not `verified` is
flagged on the sources page, so "check before quoting" is data, not a footnote.

## Design

Spec Architect Series tokens (`assets/tokens.json`, `assets/base.css`): dark ground, emerald accent,
Space Grotesk / Inter / JetBrains Mono. Fonts are vendored in `assets/fonts/` so every build looks the
same on any machine and PDFs embed them.

## Licenses

Code and templates: MIT (`LICENSE`). Content and generated outputs: CC BY 4.0 (`LICENSE-CONTENT.md`).
Fonts: SIL Open Font License 1.1 (`assets/fonts/LICENSE-*.txt`).
