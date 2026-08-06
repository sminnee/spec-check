"""spec-trace: traceability lint between behavioural specs and tests."""

from __future__ import annotations

from .checker import Results, analyse
from .config import Config, load_config
from .report import format_json, format_text

__version__ = "0.1.1"

# The supported import surface, and the export list the dead-code gate honours.
# Membership rule: a name here is one an outside caller may import, so removing
# or renaming it is a breaking change. Everything else -- including
# find_repo_root, fail_line, ConfigError and the result dataclasses -- is
# internal and may change without notice, whether or not it looks public.
__all__ = [
    "Config",
    "Results",
    "analyse",
    "format_json",
    "format_text",
    "load_config",
]
