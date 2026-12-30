# adbguest

[![ci](https://github.com/NekoBend/adbguest/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/NekoBend/adbguest/actions/workflows/ci.yml) [![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE) [![python](https://img.shields.io/badge/python-3.12%2B-blue)](#requirements)

adbguest builds the small helper programs that tools place on an Android device over adb. Today there is one: the clipboard helper, which puts a text on the device clipboard and clears it again.

adbguest only makes the bytes of a helper. It does not talk to adb or to a device: the tool that uses the helper pushes it, runs it and cleans up. [uiprobe](https://github.com/NekoBend/uiprobe) and the tools built with it use the clipboard helper for `uidrive type --via clipboard`.

## Status

adbguest is alpha software: the Python API may change in any later version. This is a development snapshot, version 0.1.0a1.dev0; no alpha is tagged yet.

The helper as it is pinned now was tried on emulators with API 24, 36 and 37. It was not tried on a real device or on another API level.

## What it does and does not do

- It builds the helper in memory, from Python source: a jar of 2,990 bytes that holds one DEX file. There is no checked-in binary, no download, no JDK and no Android SDK.
- `pinned_jar()` and `require_pinned()` give out only the helper that was tried: a jar whose SHA-256 is not `JAR_SHA256` is a `ValueError`. `pinned_jar()` builds the jar and checks it; `require_pinned()` checks bytes that you already have. `build_jar()` alone does not check the pinned hash, so send nothing that comes from it unchecked.
- It opens no network connection, starts no program, and opens no file of its own. (Python itself still opens files to load modules and codecs.)
- It has no command, and it uses only the Python standard library.
- It cannot read the device clipboard, and it is no general compiler: the DEX writer knows only the instructions that this helper needs.

## Requirements

- Python 3.12 or newer.
- No Python dependencies.

CI tests adbguest on Linux and Windows with Python 3.12, 3.13 and 3.14. macOS is not tested in CI yet.

## Installation

From the GitHub repository:

```sh
pip install git+https://github.com/NekoBend/adbguest.git
```

uiprobe shipped its own copy of the adbguest package until [commit 95ba989](https://github.com/NekoBend/uiprobe/commit/95ba989c311a791ef924920be5fa1256afd616f8), which removed it. Do not install a uiprobe from before that commit into the same environment as adbguest: both would claim the same files. The version number of uiprobe does not tell them apart, because the commit did not change it.

## The Python API

```python
from adbguest.clipjar import DEVICE_JAR, pinned_jar, require_pinned

jar = pinned_jar()  # the bytes to push to DEVICE_JAR
require_pinned(jar)  # the same check again, for example right before sending
```

| Name | What it is |
|---|---|
| `DEVICE_JAR` | the path on the device: `/data/local/tmp/uiprobe-clip.jar` |
| `pinned_jar()` | builds the jar and returns it, or raises `ValueError` when its hash is not the pinned one |
| `require_pinned(data)` | returns `data` when its type is exactly `bytes` and its hash is the pinned one, or raises `ValueError` |
| `JAR_SHA256` | the pinned SHA-256, as lower-case hex digits |

## The clipboard helper on the device

What follows is fixed by the bytes of the jar, so it changes only together with `JAR_SHA256`. To read what the helper does, start with the docstring of [`clipjar.py`](src/adbguest/clipjar.py): it holds the whole helper as the Java that it stands for. The bytecode is written out below it, and the pinned hash is the constant `JAR_SHA256` in the same file.

The jar must be at `DEVICE_JAR`. The shell user runs it with:

```sh
CLASSPATH=/data/local/tmp/uiprobe-clip.jar app_process / uiprobe.ClipHelper
```

The names `uiprobe-clip.jar` and `uiprobe.ClipHelper` come from the project that the helper was written for.

1. The helper tries to delete its own jar. It does not check whether that worked.
2. It reads its standard input up to the first line feed: the text, in UTF-8. The text itself can therefore hold no line feed. When the input ends before a line feed, the helper exits with status 1, prints nothing and leaves the clipboard as it is.
3. It puts the text on the clipboard and prints `ok`. What was there before is lost.
4. It waits. It stops waiting when one more byte arrives, after about 15 seconds, or when it cannot look at its input any more. Then it sets the clipboard to an empty text, prints `cleared` and exits with status 0.

When a step other than the waiting fails, it prints `error: ` with the name of a Java class and exits with status 1. After `ok`, the text can then still be on the clipboard. Each reply is a line of its own. Android can print other lines before them, such as linker warnings.

The helper reaches the clipboard service through reflection, as the shell user. It takes the first method named `setPrimaryClip` and fills its arguments by their types: the clip for a `ClipData`, `com.android.shell` for the first `String`, null for every other `String`, and 0 for every `int`, the Android user included. With an argument of another type, with more than five arguments, or without such a method, it reports `java.lang.NoSuchMethodException`. It cannot notice an Android build that gives the same types another meaning.

### What the caller has to take care of

- **Pass no secret through the helper.** A password or a token does not belong on the clipboard: other programs can read it there, and clearing does not reach every copy.
- **Assume that the text is on the clipboard as soon as you tried to send the whole line,** until you read `cleared`. The helper sets the clipboard before it prints `ok`, so when a connection breaks in between, the text can be there although no `ok` came.
- **Keep the input and the connection open until the text may go.** The end of the input can make the helper clear at once. Closing the adb connection ended the helper at once on the emulators; when that happened after `ok`, the text stayed on the clipboard, and the 15 seconds did not help.
- **Clear soon.** Clearing replaces whatever is on the clipboard at that moment, also something that was copied after the helper's text. Do not run two helpers at the same time.
- **Look for compiled copies.** Some Android versions leave compiled copies of a jar in `/data/local/tmp/oat/<abi>/`, here `uiprobe-clip.odex`, `uiprobe-clip.vdex` and possibly `uiprobe-clip.art`. The helper does not remove them. When only the files are removed, empty `oat/<abi>` folders stay.
- **Check that the jar is gone, after every run.** It stays when the helper did not start, and it can stay when its own attempt to delete it failed, which it does not report.
- **A `dalvik-cache` folder may be there.** On the API 24 emulator, `/data/local/tmp/dalvik-cache` stayed after a run in which `uiautomator` was used too. `uiautomator` makes that folder; whether the helper adds files to it is not known.
- **Other programs can see the text.** Until it is cleared, the text is an ordinary clipboard entry. A keyboard with a clipboard history, for example, can keep a copy that clearing does not reach.

## Development

```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run pytest
```

The tests need no device and no adb. A guard refuses the network and starting a program during the whole test run, and, while the function of a test runs, opening a file for writing, moving or deleting one outside that test's own temporary folder. What happens to files while tests are collected and in fixtures is not judged, nor is writing to a file that a fixture had opened.

A test builds the jar and checks its bytes with a DEX reader that is written apart from the builder. The hash stands in `adbguest.clipjar` and once more in `tests/test_clipjar.py`. A change to the helper changes the hash, and the new jar has to be tried on emulators before the two are updated.

The code was first written in the [uiprobe](https://github.com/NekoBend/uiprobe) repository. A commit that comes from there names the one it was taken from.

## Contributing

Issues are welcome. Report a suspected vulnerability privately instead, as [SECURITY.md](SECURITY.md) describes. While adbguest is alpha, pull requests are not accepted yet.

## License

MIT. See [LICENSE](LICENSE).
