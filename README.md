# adbguest

[![ci](https://github.com/NekoBend/adbguest/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/NekoBend/adbguest/actions/workflows/ci.yml) [![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE) [![python](https://img.shields.io/badge/python-3.12%2B-blue)](#requirements)

adbguest builds the small helper programs that tools place on an Android device over adb. Today there is one: the clipboard helper, which puts a text on the device clipboard and clears it again.

adbguest only makes the bytes of a helper. It does not talk to adb or to a device: the tool that uses the helper pushes it, runs it and cleans up. [uiprobe](https://github.com/NekoBend/uiprobe) and the tools built with it use the clipboard helper for `uidrive type --via clipboard`.

## Status

adbguest is alpha software: the Python API may change in any later version. This is a development snapshot, version 0.1.0a1.dev0; no alpha is tagged yet.

The helper was tried on emulators with API 24, 36 and 37. It was not tried on a real device or on another API level.

## What it does and does not do

- It builds the helper in memory, from Python source: a jar of 2,990 bytes that holds one DEX file. There is no checked-in binary, no download, no JDK and no Android SDK.
- It gives out only the helper that was tried. `pinned_jar()` builds the jar and returns it only when its SHA-256 is `JAR_SHA256`; otherwise it raises `ValueError`.
- It opens no network connection, starts no program, and opens no file.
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

uiprobe currently ships its own copy of the adbguest package. Until uiprobe depends on this distribution instead, do not install both into one environment: they would claim the same files.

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
| `require_pinned(data)` | returns `data` when it is a `bytes` object with the pinned hash, or raises `ValueError` |
| `JAR_SHA256` | the pinned SHA-256, as lower-case hex digits |

## The clipboard helper on the device

What follows is fixed by the bytes of the jar, so it changes only together with `JAR_SHA256`.

The jar must be at `DEVICE_JAR`. The shell user runs it with:

```sh
CLASSPATH=/data/local/tmp/uiprobe-clip.jar app_process / uiprobe.ClipHelper
```

The names `uiprobe-clip.jar` and `uiprobe.ClipHelper` come from the project that the helper was written for.

1. The helper deletes its own jar.
2. It reads its standard input up to the first line feed: the text, in UTF-8. The text itself can therefore hold no line feed. When the input ends before a line feed, the helper exits with status 1, prints nothing and leaves the clipboard as it is.
3. It puts the text on the clipboard and prints `ok`. What was there before is lost.
4. It keeps running. When one more byte arrives, or by itself after about 15 seconds, it sets the clipboard to an empty text, prints `cleared` and exits with status 0.

When something fails, it prints `error: ` with the name of a Java class and exits with status 1. After `ok`, the text can then still be on the clipboard. Each reply is a line of its own. Android can print other lines before them, such as linker warnings.

The helper reaches the clipboard service through reflection, as the shell user (`com.android.shell`). On an Android version whose `setPrimaryClip` takes arguments that the helper does not know, it reports an error and does not guess.

### What the caller has to take care of

- **Clear the text while the connection is open.** On the emulators, closing the adb connection ended the helper at once. When that happened after `ok`, the text stayed on the clipboard, and the 15 seconds did not help.
- **Look for compiled copies.** Some Android versions leave compiled copies of a jar in `/data/local/tmp/oat/<abi>/`, here `uiprobe-clip.odex`, `uiprobe-clip.vdex` and possibly `uiprobe-clip.art`. The helper does not remove them.
- **Remove the jar when the helper did not start.** The helper deletes it only once it runs.
- **Other programs can see the text.** Until it is cleared, the text is an ordinary clipboard entry.

## Development

```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run pytest
```

The tests need no device and no adb. A guard fails any test that uses the network, starts a program or writes a file outside its own temporary folder.

A test builds the jar and checks its bytes with a DEX reader that is written apart from the builder. The hash stands in `adbguest.clipjar` and once more in `tests/test_clipjar.py`. A change to the helper changes the hash, and the new jar has to be tried on emulators before the two are updated.

The code was first written in the [uiprobe](https://github.com/NekoBend/uiprobe) repository. A commit that comes from there names the one it was taken from.

## Contributing

Issues are welcome. Report a suspected vulnerability privately instead, as [SECURITY.md](SECURITY.md) describes. While adbguest is alpha, pull requests are not accepted yet.

## License

MIT. See [LICENSE](LICENSE).
