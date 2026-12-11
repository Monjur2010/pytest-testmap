# pytest-testmap

pytest-testmap turns the output of `pytest --co -q` into one HTML page that draws every suite, file and test as a flowchart. A reader can see what a test suite covers without opening the code.

## What it does

- Reads the list of test ids that pytest prints when it only collects tests.
- Groups the tests by suite (the first directory in each path), then by file, in collection order.
- Writes one HTML file with the data and the viewer inside it. The page works offline and loads nothing from the network.
- The page can be panned and zoomed. Files and suites can be collapsed, and a search box finds a test by name, file or parameter.
- A parametrised test shows its parameter set under the test name.

## Install

The package uses only the Python standard library and needs Python 3.9 or newer.

```
pip install .
```

You can also run it straight from a checkout, with no install, by starting Python in the repository folder.

## Worked example

Collect the tests, then build the page:

```
pytest --co -q > collected.txt
python3 -m pytest_testmap collected.txt -o testmap.html --title "Acme test map"
```

Suppose `collected.txt` holds this made-up collection:

```
acme/tests/test_orders.py::test_create_order
acme/tests/test_orders.py::test_cancel_order
acme/tests/test_orders.py::test_price_with_tax[1-2]
widgets/tests/test_parser.py::TestParser::test_empty_input

4 tests collected in 0.01s
```

The command prints one line:

```
4 tests in 2 files and 2 suites written to testmap.html
```

The page shows two suites, named `acme` and `widgets`. The `acme` suite has one file, "orders", with three steps in order. The third step is labelled "price with tax" and shows the parameter set `1-2` under it. The `widgets` suite has one file, "parser", with one step labelled "empty input". Open `testmap.html` in any browser.

Options:

- `-o FILE` or `--out FILE` sets the output file. The default is `testmap.html`.
- `--title TEXT` sets the page title. The default is "Test map".

The command exits with 0 on success. It exits with 1 and a message on stderr when the file has no test ids, when the count in the last pytest line does not match the ids listed, or when an id appears twice.

## Design notes

- Suites are derived, not configured. The directories that every collected file shares are dropped, and the next directory name becomes the suite name. If only one directory is left, it becomes the one suite. A file with no directory goes in a suite called "tests" or the last shared directory.
- The count check is deliberate. If the number of test ids in the file does not match the count on pytest's last line, for example because the file was cut short, the build stops instead of drawing a map that looks complete and is not. Tests that pytest deselected are not listed and not counted.
- Test names are data, never markup. The data is embedded as JSON and every `<` is written as `<`, so a test name that contains `</script>` cannot end the script early. Page text is built with escaping.
- System fonts only, no web fonts, no libraries and no external requests. The test suite fails if the page contains a link, an import or a network URL.
- Labels are the function name without the `test_` prefix, with underscores shown as spaces. They wrap to two lines of at most 34 characters.
- The page does not show test source code. It is built from node ids alone, so it needs no access to the code base.

## Licence

MIT. See LICENSE.
