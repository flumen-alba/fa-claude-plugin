# 0001 — Line tools (fa-cycle headless phase-review sample)

- Status: Not started
- Verify: `python3 -m unittest discover -q`
- Branch: `feat/line-tools`
- Tests: unit

A two-step sample plan for a live run of `headless.py` in which the phase
review proposes a step (see `RUN.md` next to this file for what is planted
and why). Copy it to `docs/plans/0001-line-tools.md` in an empty git
repository. Everything a user or caller can see is fixed below, so no step
needs a question.

Rules for every step:

- Plain Python 3, standard library only. Tests use `unittest` and sit next to
  the code as `test_<module>.py`; they write files only in a
  `tempfile.TemporaryDirectory()`.
- Each command reads its input file by these rules: open it with
  `open(file, encoding="utf-8-sig")` (so a leading BOM is dropped), split the
  text with `str.splitlines()`, strip trailing whitespace from each line with
  `rstrip()`, and drop the lines that are then empty. If opening or reading
  the file raises `OSError`, the command prints `error: cannot read <file>`
  (the argument as given) with `print(..., file=sys.stderr)` and returns 1.
  A file that is not valid UTF-8 is out of scope.
- Each command parses `argv` (which excludes the program name) with
  `argparse.ArgumentParser(prog="<module>.py")` and one positional `file`,
  no help texts; argparse's own errors stay as argparse makes them.
- Each command file ends with
  `if __name__ == "__main__": sys.exit(main(sys.argv[1:]))`.
- Error cases a step does not name are out of scope: no special handling and
  no test.
- Names of private helpers, docstrings and the layout of tests are the
  developer's choice.

## Phase 1 — Line tools

By the end of this phase the reading rules above live in one place: the next
plan changes them (it will drop lines that start with `#`), and that change
must reach both commands at once.

### [ ] S1. Count lines

- Add `linecount.py` with `main(argv)`: it reads the file by the rules above, prints the number of lines kept with `print(len(lines))`, and returns 0.
- Files: `linecount.py`, `test_linecount.py`
- Interfaces:
  - Produces: `linecount.main(argv: list[str]) -> int`
- Accept when: tests call `main` on a temporary file and check the printed count (captured with `contextlib.redirect_stdout`) and the return code for a file with a BOM, CRLF line endings, a line of only spaces and an empty line; for an empty file (prints `0`); and the stderr line and return code 1 for a missing file.

### [ ] S2. Longest line

- Add `longest.py` with `main(argv)`: it reads the file by the rules above, prints the longest line kept (the first one if several are equally long) with `print(line)`, and returns 0. If no line is kept, it prints nothing and returns 0.
- Depends on: none
- Files: `longest.py`, `test_longest.py`
- Interfaces:
  - Produces: `longest.main(argv: list[str]) -> int`
- Accept when: tests call `main` on a temporary file and check the printed line (captured with `contextlib.redirect_stdout`) and the return code for a file with a BOM, CRLF line endings and trailing spaces on the longest line (printed without them); for two equally long lines (the first is printed); for an empty file (prints nothing); and the stderr line and return code 1 for a missing file.
