"""Generate API documentation directly from the source checkout."""
import sys
import tomllib
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "python"))
metadata = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
project = metadata["name"]
release = metadata["version"]
extensions = ["sphinx.ext.autodoc"]
autodoc_member_order = "bysource"
autodoc_typehints = "description"
exclude_patterns = ["_build"]
