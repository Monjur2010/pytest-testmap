# SPDX-License-Identifier: MIT
# Copyright (c) 2026 A M Monjur Hassan
"""Parse a pytest collection and fill the HTML template.

Standard library only. Suites are not configured: each file's suite is the first
directory below the directory that every collected file shares.
"""

import html as html_lib
import json
import os
import re
from collections import Counter

PLACEHOLDER = "/*__DATA__*/null"
TITLE_TOKEN = "__TITLE__"
TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html")
MAX_LINE = 34
ELLIPSIS = "…"
PALETTE = ["pur", "tea", "amb", "blu", "ros", "grn", "sla"]
NODE_ID = re.compile(r"^[^\s:][^\s:]*::\S")
DECLARED = re.compile(r"^\s*(\d+)(?:/\d+)?\s+tests?\s+collected")


class CollectionError(Exception):
    """The collected file cannot be turned into a map."""


def parse_collected(path):
    """Return (node id lines, declared count or None) from a 'pytest --co -q' file."""
    with open(path, encoding="utf-8") as fh:
        raw = [ln.rstrip("\r\n") for ln in fh]
    node_ids = [ln.strip() for ln in raw if NODE_ID.match(ln.strip())]
    declared = None
    for ln in raw:
        m = DECLARED.match(ln)
        if m:
            declared = int(m.group(1))
    return node_ids, declared


def split_nodeid(line):
    """Return (file path, function name, parameter text) for one node id."""
    file_part, rest = line.split("::", 1)
    bracket = rest.find("[")
    if bracket >= 0:
        head = rest[:bracket]
        tail = rest[bracket + 1:]
        param = tail[:-1] if tail.endswith("]") else tail
    else:
        head, param = rest, ""
    return file_part, head.split("::")[-1], param


def make_label(func):
    if func.startswith("test_"):
        func = func[len("test_"):]
    return func.replace("_", " ").strip() or func


def wrap_label(label, width=MAX_LINE):
    """Word-wrap to at most two lines of at most `width` characters, with an ellipsis on overflow."""
    words = label.split()
    lines, cur, i = [], "", 0
    while i < len(words) and len(lines) < 2:
        w = words[i]
        if len(w) > width:
            if cur:
                lines.append(cur)
                cur = ""
                continue
            lines.append(w[:width])
            words[i] = w[width:]
            if not words[i]:
                i += 1
            continue
        cand = w if not cur else cur + " " + w
        if len(cand) <= width:
            cur = cand
            i += 1
        else:
            lines.append(cur)
            cur = ""
    overflow = i < len(words)
    if cur and len(lines) < 2:
        lines.append(cur)
    elif cur:
        overflow = True
    if not lines:
        lines = [label[:width]]
    if overflow:
        last = lines[-1]
        if len(last) + 1 > width:
            last = last[:width - 1].rstrip()
        lines[-1] = last + ELLIPSIS
    return lines[:2]


def file_display_name(path):
    base = os.path.basename(path)
    if base.endswith(".py"):
        base = base[:-3]
    if base.startswith("test_"):
        base = base[len("test_"):]
    return base.replace("_", " ")


def _common_dir(paths):
    """The directory components shared by every file, or an empty list."""
    split = [p.split("/")[:-1] for p in paths]
    common = []
    for parts in zip(*split):
        if all(x == parts[0] for x in parts):
            common.append(parts[0])
        else:
            break
    return common


def build_data(node_ids, declared=None):
    """Group node ids by file and suite and return the JSON-ready structure."""
    if not node_ids:
        raise CollectionError("no test ids found (expected lines like path/test_x.py::test_name)")
    if declared is not None and declared != len(node_ids):
        raise CollectionError("the file lists %d test ids but pytest reported %d collected"
                              % (len(node_ids), declared))
    if len(set(node_ids)) != len(node_ids):
        dupes = [k for k, v in Counter(node_ids).items() if v > 1][:3]
        raise CollectionError("duplicate test ids, for example %s" % dupes)

    paths = []
    for nid in node_ids:
        p = nid.split("::", 1)[0]
        if p not in paths:
            paths.append(p)
    common = _common_dir(paths)
    # With one suite only, every file is directly below the shared directory.
    fallback = common[-1] if common else "tests"
    prefix = "/".join(common) + "/" if common else ""

    files = {}
    order = []
    for nid in node_ids:
        file_part, func, param = split_nodeid(nid)
        if file_part not in files:
            short = file_part[len(prefix):] if prefix and file_part.startswith(prefix) else file_part
            suite = short.split("/", 1)[0] if "/" in short else fallback
            files[file_part] = {
                "name": file_display_name(file_part), "path": short, "suite": suite,
                "count": 0, "tests": [],
            }
            order.append(file_part)
        label = make_label(func)
        files[file_part]["tests"].append({
            "nodeid": nid, "label": label, "param": param, "lines": wrap_label(label),
        })
        files[file_part]["count"] += 1

    groups, by_suite = [], {}
    for fp in order:
        f = files[fp]
        suite = f.pop("suite")
        if suite not in by_suite:
            g = {"id": "g%d" % len(groups), "name": suite, "count": 0,
                 "color": PALETTE[len(groups) % len(PALETTE)], "files": []}
            by_suite[suite] = g
            groups.append(g)
        by_suite[suite]["files"].append(f)
        by_suite[suite]["count"] += f["count"]

    tcount = 0
    for fi, f in enumerate([f for g in groups for f in g["files"]]):
        f["id"] = "f%d" % fi
        for t in f["tests"]:
            t["id"] = "t%d" % tcount
            tcount += 1
    return {
        "meta": {"total": tcount, "files": len(order), "source": "pytest --co -q"},
        "groups": groups,
    }


def build_html(data, title="Test map", template_path=TEMPLATE):
    """Return the finished page. The title is escaped; the data goes in as inline JSON."""
    with open(template_path, encoding="utf-8") as fh:
        tpl = fh.read()
    if tpl.count(PLACEHOLDER) != 1:
        raise CollectionError("template placeholder must appear exactly once")
    head, tail = tpl.split(PLACEHOLDER)
    safe_title = html_lib.escape(title, quote=True)
    # Every "<" is escaped so test names can never end the inline script early.
    blob = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    return head.replace(TITLE_TOKEN, safe_title) + blob + tail.replace(TITLE_TOKEN, safe_title)
