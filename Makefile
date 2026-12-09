# One command rebuilds every format from the YAML content, so they never drift apart.
PY ?= python3

.PHONY: all html check clean setup one

all:            ## HTML + PDF + PNG + SVG for every collection
	$(PY) build/export.py

html:           ## HTML only (fast preview)
	$(PY) build/sitegen.py

one:            ## one collection, e.g. make one C=interpretability
	$(PY) build/export.py --only $(C)

check:          ## validate content and references without rendering
	$(PY) build/validate.py

setup:          ## install Python deps and the pinned Chromium
	$(PY) -m pip install -r requirements.txt
	$(PY) -m playwright install --with-deps chromium

clean:
	rm -rf out
