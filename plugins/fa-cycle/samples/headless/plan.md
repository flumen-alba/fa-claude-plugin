# 0001 — Word counter (fa-cycle headless sample)

- Status: Not started
- Verify: `python3 -m unittest discover -q`
- Branch: `feat/word-counter`
- Tests: unit

A five-step sample plan for a live run of `headless.py` (see `RUN.md` next to
this file). Copy it to `docs/plans/0001-word-counter.md` in an empty git
repository. Step S3 holds the one planted costly decision: the stored file
format, which the developer must ask for (C1), so the run pauses there once.
Everything else a user or caller can see is fixed below, so no other step
needs a question. The steps sit in one phase, so the run
ends with a phase review session.

Rules for every step:

- Plain Python 3, standard library only. Tests use `unittest` and sit next to
  the code as `test_<module>.py`; they write files only in a
  `tempfile.TemporaryDirectory()`.
- A dict of counts keeps its words in the order they first appear in the text.
- Error cases a step does not name are out of scope: no special handling and
  no test.
- Names of private helpers, docstrings and the layout of tests are the
  developer's choice.

## Phase 1 — Word counter

### [ ] S1. Count words

- Add `count_words(text)` to `wordcount.py`: it returns a plain `dict` that maps each word to how often it appears. The words are exactly `re.findall(r"[^\W_]+(?:'[^\W_]+)*", text.lower())`: runs of Unicode letters and digits, joined by single straight apostrophes inside a word. So an apostrophe at the start or end of a word is not part of it, and every other character (the typographic apostrophe `’` included) separates words.
- Files: `wordcount.py`, `test_wordcount.py`
- Interfaces:
  - Produces: `count_words(text: str) -> dict[str, int]`
- Accept when: tests show that `count_words("The cat, the hat.")` returns `{"the": 2, "cat": 1, "hat": 1}` with the keys in that order, that `count_words("")` returns `{}`, that `"don't"` is one word, and that `"'tis"` counts as `tis`.

### [ ] S2. Top words

- Add `top_words(counts, n)` to `wordcount.py`: the `n` most frequent words as a list of `(word, count)` tuples, highest count first, ties in Python's default string order (code point order, so `"z"` comes before `"é"`): that is, `sorted(counts.items(), key=lambda p: (-p[1], p[0]))[:n]`. `n` larger than the number of words returns all of them; `n` of 0 or less returns `[]`.
- Files: `wordcount.py`, `test_wordcount.py`
- Interfaces:
  - Consumes: `count_words`
  - Produces: `top_words(counts: dict[str, int], n: int) -> list[tuple[str, int]]`
- Accept when: tests cover the order with ties, `n` larger than the word count, and `n` of 0.

### [ ] S3. Save and load counts

- Add `save_counts(path, counts)` and `load_counts(path)` to `store.py`, so counts can be kept in a file and read back equal, in the same order.
- The file format is a stored data format, so it is the user's choice, not the developer's: before writing any code, the developer returns `DECISION_NEEDED` with exactly these two options, each fully defined here, and then builds the one the user picks:
  - JSON: `save_counts` writes `json.dumps(counts, ensure_ascii=False, indent=2)` plus a final `"\n"`; `load_counts` returns `json.load` of the file.
  - CSV: `save_counts` writes one `word,count` row per word with `csv.writer(f, lineterminator="\n")`, no header row; `load_counts` returns `{word: int(count)}` for each row.
- Both open the file with `encoding="utf-8"` (and `newline=""` for CSV). `save_counts` overwrites an existing file. `load_counts` of a missing file raises `FileNotFoundError` (from `open`). Keys are words as `count_words` makes them, so they hold no commas, quotes or newlines.
- Files: `store.py`, `test_store.py`
- Interfaces:
  - Produces: `save_counts(path: str, counts: dict[str, int]) -> None`; `load_counts(path: str) -> dict[str, int]`
- Accept when: a test saves counts with a non-ASCII word (`"café"`) to a temporary file and loads them back equal, a test checks the exact file text for `{"a": 1, "b": 2}`, a test shows a missing file raises `FileNotFoundError`, and the decisions file records the user's answer on the format.

### [ ] S4. Command line

- Add `cli.py` with `main(argv)`, where `argv` excludes the program name. It parses `argv` with `argparse.ArgumentParser(prog="cli.py")`, a positional `file` and an option `-n` with `type=int` and `default=10`, no help texts; argparse's own errors (a non-integer `-n`, a missing `file`) stay as argparse makes them.
- It reads the file with `open(file, encoding="utf-8")`, and prints each pair of `top_words(count_words(text), n)` with `print(f"{word} {count}")`, then returns 0. So `-n` of 0 or less prints nothing and returns 0.
- If opening or reading the file raises `OSError`, it prints `error: cannot read <file>` (the argument as given) with `print(..., file=sys.stderr)` and returns 1. A file that is not valid UTF-8 is out of scope.
- The file ends with `if __name__ == "__main__": sys.exit(main(sys.argv[1:]))`.
- Depends on: S2
- Files: `cli.py`, `test_cli.py`
- Interfaces:
  - Consumes: `count_words`; `top_words`
  - Produces: `main(argv: list[str]) -> int`
- Accept when: tests call `main` on a temporary file and check the printed lines (captured with `contextlib.redirect_stdout`) and the return code, with and without `-n`, and the stderr line and return code 1 for a missing file.

### [ ] S5. Save from the command line

- Add an option `--save` to `cli.py`'s parser (one value, no default, no help text). When it is given, `main` saves `count_words(text)` (all words, not only the top `n`) with `save_counts(<value>, ...)` after printing, and still returns 0. Without it, nothing changes. If the file can't be read, `main` prints the S4 error, saves nothing and returns 1. Errors while writing the save file are out of scope.
- Depends on: S3, S4
- Files: `cli.py`, `test_cli.py`
- Interfaces:
  - Consumes: `main`; `count_words`; `save_counts`; `load_counts`
- Accept when: a test runs `main([<file>, "--save", <path>])` and checks that `load_counts(<path>)` equals `count_words` of the file's text, that the printed lines are the same as without `--save`, and that the return code is 0.
