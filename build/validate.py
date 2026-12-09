"""Validate every collection (schema, page list, links, sources, glossary) without rendering."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sitegen import collections  # noqa: E402

errs = [e for c in collections() for e in c.validate()]
if errs:
    sys.exit("validation failed:\n  " + "\n  ".join(errs))
print("content is valid")
