# adbguest

[![ci](https://github.com/NekoBend/adbguest/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/NekoBend/adbguest/actions/workflows/ci.yml) [![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE) [![python](https://img.shields.io/badge/python-3.12%2B-blue)](#requirements)

Small helper programs for Android devices, built in pure Python.

Today there is one: it puts a text on the device clipboard and clears it again.
Get the bytes to send to the device:

```python
from adbguest.clipjar import DEVICE_JAR, pinned_jar

jar = pinned_jar()
print(DEVICE_JAR, len(jar))  # /data/local/tmp/uiprobe-clip.jar 2990
```

- **Small:** a jar of 2,990 bytes, built in memory.
- **Built by Python alone:** the standard library makes the jar, without a JDK or
  an Android SDK and without a further download.
- **Pinned:** `pinned_jar()` returns only the jar that was tried, checked by its
  SHA-256.

adbguest does not talk to adb or to a device. Your program places the
helper, runs it and cleans up, as
[uiprobe](https://github.com/NekoBend/uiprobe) and the tools built with it do for
`uidrive type --via clipboard`.

**Status: alpha.** This is a development snapshot, version 0.1.0a1.dev0; no alpha is
tagged yet. The Python API may change in any later version.

## Installation

From GitHub (git is needed):

```sh
pip install git+https://github.com/NekoBend/adbguest.git
```

Do you use uiprobe too? One from before its commit `95ba989` does not fit beside
adbguest, and its version number does not tell: see
[Beside uiprobe](docs/clipboard-helper.md#beside-uiprobe-in-one-environment).

## What it can do

| You want to | Use | More |
| --- | --- | --- |
| get the helper to send | `pinned_jar()` | [Python API](docs/clipboard-helper.md#the-python-api) |
| check bytes that you already have, right before sending | `require_pinned(jar)` | [Python API](docs/clipboard-helper.md#the-python-api) |
| know where the jar goes on the device | `DEVICE_JAR` | [Python API](docs/clipboard-helper.md#the-python-api) |
| start the helper, send the text and clear it | a shell command and its input | [On the device](docs/clipboard-helper.md#on-the-device) |
| read what the helper does | its Java text | [Read the helper](docs/clipboard-helper.md#read-the-helper) |

It cannot read the clipboard, and it does not compile programs of your own.

## Good to know

- **Pass no secret through the helper.** Other programs can read the clipboard,
  and clearing does not reach every copy
  ([why](docs/clipboard-helper.md#the-text-on-the-clipboard)).
- **The text can be there without an `ok`.** Once you tried to send the whole line,
  assume that the text is on the clipboard until you read `cleared`
  ([why](docs/clipboard-helper.md#the-text-on-the-clipboard)).
- **Keep the input and the connection open until the text may go.** When the
  connection closed after `ok` on the emulators, the text stayed on the clipboard
  ([what was seen](docs/clipboard-helper.md#the-text-on-the-clipboard)).
- **Setting and clearing both replace what is on the clipboard,** also what
  somebody copied in between.
- **Do not place it with `adb push`.** Others could change the file before it starts
  ([the safe way](docs/clipboard-helper.md#place-it-safely)).
- **Files can stay on the device.** Check after every run
  ([which files](docs/clipboard-helper.md#files-that-can-stay)).
- **Send nothing that comes from `build_jar()` alone:** it does not check the
  hash.
- **Real devices are untested.** The helper as it is pinned now was tried on
  emulators with API 24, 36 and 37, and on no other API level.

## Requirements

- Python 3.12 or newer. CI tests Linux and Windows with 3.12 to 3.15 and the
  free-threaded 3.14t and 3.15t, not macOS.
- No Python dependencies.

## Documentation

| Page | About |
| --- | --- |
| [clipboard-helper.md](docs/clipboard-helper.md) | the Python API, the helper on the device, what the caller has to take care of |
| [development.md](docs/development.md) | the checks, the guard of the tests, changing the helper |
| [SECURITY.md](SECURITY.md) | reporting a vulnerability, and what counts as one |

## Questions and contributions

- Bugs and questions: [GitHub issues](https://github.com/NekoBend/adbguest/issues)
- A suspected vulnerability: privately, see [SECURITY.md](SECURITY.md)
- Pull requests are not accepted while adbguest is alpha.

## Development

With [uv](https://docs.astral.sh/uv/), from the repository root. No device and no
adb are needed ([more](docs/development.md)).

```sh
uv sync --locked
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run ty check
```

## License

MIT. See [LICENSE](LICENSE).
