# SPDX-License-Identifier: MIT
# Copyright (c) 2026 A M Monjur Hassan
"""Command line entry point: ``python3 -m pytest_testmap collected.txt -o testmap.html``."""

import argparse
import sys

from .build import CollectionError, build_data, build_html, parse_collected


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="pytest_testmap",
        description="Build one HTML flowchart from the output of 'pytest --co -q'.",
    )
    ap.add_argument("collected", help="text file holding the output of 'pytest --co -q'")
    ap.add_argument("-o", "--out", default="testmap.html", help="HTML file to write (default testmap.html)")
    ap.add_argument("--title", default="Test map", help="page title (default 'Test map')")
    args = ap.parse_args(argv)
    try:
        node_ids, declared = parse_collected(args.collected)
        data = build_data(node_ids, declared)
        html = build_html(data, args.title)
    except (CollectionError, OSError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(html)
    meta = data["meta"]
    print("%d tests in %d files and %d suites written to %s"
          % (meta["total"], meta["files"], len(data["groups"]), args.out))
    return 0
