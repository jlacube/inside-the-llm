# Inside the LLM

Field guides and slide decks on LLM internals — inference, serving, interpretability, evaluation —
written as YAML and rendered to **HTML, PDF, PNG and SVG** by one build. Every format is regenerated
from the same content on every run, so they can never drift apart.

| Collection | Kind | What it covers |
|---|---|---|
| `inference` | 19 boards | The life of a token, layers, speculative decoding, serving, maths, roofline, long context, RAG, multimodal… |
| `interpretability` | 16 boards | How meaning is stored inside an LLM: directions, features, circuits, geometry, weights |
| `deck-*` | 7 slide decks | Deep dives: sizing, decoding, transformer block, context layer, serving engines, evaluation, interpretability |

## Build

```bash
make setup      # once: Python deps + pinned Chromium
make all        # validate + HTML + PDF + PNG + SVG for everything -> out/
make one C=interpretability   # a single collection
make html       # HTML only, fast preview
make check      # validate content without rendering
```

`out/` is generated and git-ignored. CI builds it on every push: HTML goes to GitHub Pages,
PDF / PNG / SVG are attached to a release (see `.github/workflows/build.yml`).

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

Boards are 1600 px wide and as tall as their content. Slides are 1920×1080; a slide whose content
overflows fails the build.

## Content format

```
content/<collection>/
  collection.yaml     id, title, kind (board | slide), kicker, footer, pages (ordered list of ids)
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

### Sources

```yaml
- id: korznikov2026
  short: Korznikov et al. 2026          # what cards show
  title: Sanity checks for sparse autoencoders
  url: https://arxiv.org/abs/…          # optional
  status: secondary                     # verified | secondary | memory | unverified | derived
```

Cards cite with `ref: korznikov2026` or `ref: [a, b]`. The build fails on an unknown id and on a
source nobody cites (set `listed_only: true` to keep one deliberately). Anything not `verified` is
flagged on the sources page, so "check before quoting" is data, not a footnote.

## Design

Spec Architect Series tokens (`assets/tokens.json`, `assets/base.css`): dark ground, emerald accent,
Space Grotesk / Inter / JetBrains Mono. Fonts are vendored in `assets/fonts/` so every build looks the
same on any machine and PDFs embed them.

## Licenses

Code and templates: MIT (`LICENSE`). Content and generated outputs: CC BY 4.0 (`LICENSE-CONTENT.md`).
Fonts: SIL Open Font License 1.1 (`assets/fonts/LICENSE-*.txt`).
