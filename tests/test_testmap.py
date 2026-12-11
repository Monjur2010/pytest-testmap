# SPDX-License-Identifier: MIT
# Copyright (c) 2026 A M Monjur Hassan
import json
import os
import re
import subprocess
import sys

import pytest

from pytest_testmap import build_data, build_html
from pytest_testmap.build import CollectionError, parse_collected, split_nodeid, wrap_label
from pytest_testmap.cli import main

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COLLECTION = """\
acme/tests/test_orders.py::test_create_order
acme/tests/test_orders.py::test_cancel_order
acme/tests/test_orders.py::test_price_with_tax[1-2]
acme/tests/test_orders.py::test_price_with_tax[5-10]
acme/tests/test_invoices.py::test_total_is_sum_of_lines
widgets/tests/test_parser.py::TestParser::test_empty_input
widgets/tests/test_parser.py::TestParser::test_trailing_comma
gadgets/test_render.py::test_render_blank_page
gadgets/test_render.py::test_title_with_</script><b>_markup

9 tests collected in 0.02s
"""

IDS = [ln for ln in COLLECTION.splitlines() if "::" in ln]


@pytest.fixture
def collected(tmp_path):
    p = tmp_path / "collected.txt"
    # the last id in the collection is a hostile name, kept on purpose
    p.write_text(COLLECTION, encoding="utf-8")
    return p


def embedded_data(page):
    start = page.index("const DATA = ") + len("const DATA = ")
    obj, _ = json.JSONDecoder().raw_decode(page, start)
    return obj


def all_tests(data):
    return [t for g in data["groups"] for f in g["files"] for t in f["tests"]]


def test_parse_reads_ids_and_declared_count(collected):
    ids, declared = parse_collected(str(collected))
    assert ids == IDS
    assert declared == 9


def test_split_nodeid_handles_class_and_parameter():
    assert split_nodeid("a/test_x.py::TestK::test_m[1-2]") == ("a/test_x.py", "test_m", "1-2")
    assert split_nodeid("a/test_x.py::test_plain") == ("a/test_x.py", "test_plain", "")


def test_suites_come_from_the_paths():
    data = build_data(IDS)
    assert [g["name"] for g in data["groups"]] == ["acme", "widgets", "gadgets"]
    assert [g["count"] for g in data["groups"]] == [5, 2, 2]
    assert len({g["id"] for g in data["groups"]}) == 3
    assert data["meta"]["total"] == 9
    assert data["meta"]["files"] == 4


def test_shared_leading_directory_is_dropped():
    data = build_data(["proj/pkg_a/test_one.py::test_a", "proj/pkg_b/test_two.py::test_b"])
    assert [g["name"] for g in data["groups"]] == ["pkg_a", "pkg_b"]
    assert data["groups"][0]["files"][0]["path"] == "pkg_a/test_one.py"


def test_single_directory_still_gives_one_named_group():
    data = build_data(["tests/test_one.py::test_a", "tests/test_two.py::test_b"])
    assert [g["name"] for g in data["groups"]] == ["tests"]
    assert data["groups"][0]["count"] == 2


def test_parametrised_test_keeps_its_parameter():
    data = build_data(IDS)
    params = [t["param"] for t in all_tests(data) if t["param"]]
    assert params == ["1-2", "5-10"]


def test_cli_writes_html_with_every_test_id(collected, tmp_path):
    out = tmp_path / "testmap.html"
    assert main([str(collected), "-o", str(out), "--title", "Acme tests"]) == 0
    page = out.read_text(encoding="utf-8")
    assert "<title>Acme tests</title>" in page
    ids = [t["nodeid"] for t in all_tests(embedded_data(page))]
    assert ids == IDS


def test_module_entry_point_runs(collected, tmp_path):
    out = tmp_path / "m.html"
    env = dict(os.environ, PYTHONPATH=ROOT)
    res = subprocess.run([sys.executable, "-m", "pytest_testmap", str(collected), "-o", str(out)],
                         capture_output=True, text=True, env=env, cwd=str(tmp_path))
    assert res.returncode == 0, res.stderr
    assert out.exists()


def test_page_loads_nothing_from_the_network(collected, tmp_path):
    out = tmp_path / "testmap.html"
    main([str(collected), "-o", str(out)])
    page = out.read_text(encoding="utf-8")
    for needle in ("http://", "https://", "//cdn", "@import", "url(", "<link", "<iframe", "src=", "fetch(",
                   "XMLHttpRequest", "importScripts"):
        assert needle not in page, needle
    # one inline script, nothing else
    assert page.count("<script") == 1


def test_hostile_test_name_cannot_end_the_script(collected, tmp_path):
    out = tmp_path / "testmap.html"
    main([str(collected), "-o", str(out)])
    page = out.read_text(encoding="utf-8")
    assert page.count("</script>") == 1
    assert "<b>_markup" not in page


def test_title_is_escaped(tmp_path):
    page = build_html(build_data(IDS[:1]), title='<b>"x"</b> & more')
    assert "<title>&lt;b&gt;&quot;x&quot;&lt;/b&gt; &amp; more</title>" in page
    assert "<b>" not in page.split("<script>")[0]


def test_count_mismatch_is_an_error(tmp_path, capsys):
    p = tmp_path / "c.txt"
    p.write_text("a/test_x.py::test_a\n5 tests collected in 0.01s\n", encoding="utf-8")
    assert main([str(p), "-o", str(tmp_path / "o.html")]) == 1
    assert "reported" in capsys.readouterr().err


def test_empty_collection_is_an_error(tmp_path, capsys):
    p = tmp_path / "c.txt"
    p.write_text("no tests ran in 0.01s\n", encoding="utf-8")
    assert main([str(p), "-o", str(tmp_path / "o.html")]) == 1
    assert not (tmp_path / "o.html").exists()


def test_duplicate_ids_are_refused():
    with pytest.raises(CollectionError):
        build_data(["a/test_x.py::test_a", "a/test_x.py::test_a"])


def test_missing_input_file_is_reported(tmp_path, capsys):
    assert main([str(tmp_path / "nope.txt")]) == 1
    assert "error" in capsys.readouterr().err


def test_wrap_label_limits():
    assert wrap_label("short label") == ["short label"]
    lines = wrap_label("word " * 30)
    assert len(lines) == 2 and lines[1].endswith("…")
    assert all(len(x) <= 34 for x in lines)
    long = wrap_label("x" * 100)
    assert len(long) == 2 and all(len(x) <= 34 for x in long)


def test_template_has_no_leftovers(tmp_path):
    page = build_html(build_data(IDS[:1]))
    assert "__TITLE__" not in page
    assert "/*__DATA__*/" not in page
    assert re.search(r"<!DOCTYPE html>", page)
