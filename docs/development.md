# Development

With [uv](https://docs.astral.sh/uv/), from the repository root:

```sh
uv sync --locked
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run ty check
```

CI runs them on Linux and Windows with Python 3.12 to 3.15, and with the
free-threaded builds 3.14t and 3.15t. When the tests fail on a free-threaded build, CI
only warns. macOS is not tested in CI yet.

## The guard of the tests

The tests need no device and no adb. [`tests/conftest.py`](../tests/conftest.py)
refuses what no test here needs:

| When | What is refused |
| --- | --- |
| during the whole test run | the network, starting a program, importing `multiprocessing`, `sqlite3.connect()` |
| while the function of a test runs | changes of files and folders outside the `tmp_path` of that test: writing, creating, moving, deleting, changing rights or times |

- Without `tmp_path`, taken by the test or by a fixture of it, the test may change no
  file at all.
- Write with a full path, such as `tmp_path / "file"`. Opening a relative name for
  writing is refused, also inside `tmp_path`.
- The second row does not hold while tests are collected and in fixtures, nor for
  writing through a file that a fixture had opened and left open.
- This is a summary. What is unclear is refused too, such as `shutil.rmtree()` of a
  folder with content on Linux. The rules are the functions `_starts_or_connects()` and `_changes()` in that
  file.

## Changing the helper

- A test builds the jar and checks its bytes with a DEX reader that is written apart
  from the builder.
- The hash stands in `adbguest.clipjar` and once more in `tests/test_clipjar.py`.
- A change to the helper changes the hash. Try the new jar on emulators before you
  update the two.

## Where the code comes from

It was first written in the [uiprobe](https://github.com/NekoBend/uiprobe)
repository. A commit that comes from there names the one it was taken from.
