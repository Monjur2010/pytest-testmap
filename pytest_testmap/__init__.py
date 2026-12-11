# SPDX-License-Identifier: MIT
# Copyright (c) 2026 A M Monjur Hassan
"""Turn the output of ``pytest --co -q`` into one self-contained HTML flowchart."""

from .build import build_data, build_html, parse_collected

__all__ = ["build_data", "build_html", "parse_collected"]
__version__ = "0.1.0"
