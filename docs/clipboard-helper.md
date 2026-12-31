# The clipboard helper

A small program for an Android device. It puts a text on the clipboard and clears
it again. adbguest builds its bytes; your program sends and runs them.

## The Python API

```python
from adbguest.clipjar import DEVICE_JAR, pinned_jar, require_pinned

jar = pinned_jar()  # the bytes that belong at DEVICE_JAR
require_pinned(jar)  # the same check again, for example right before sending
```

| Name | What it is |
| --- | --- |
| `DEVICE_JAR` | the path on the device: `/data/local/tmp/uiprobe-clip.jar` |
| `pinned_jar()` | builds the jar and returns it, or raises `ValueError` when its hash is not the pinned one |
| `require_pinned(data)` | returns `data` when its type is exactly `bytes` and its hash is the pinned one, or raises `ValueError` |
| `JAR_SHA256` | the pinned SHA-256, as lower-case hex digits |

`build_jar()` alone does not check the pinned hash. Send nothing that comes from it
unchecked.

What adbguest itself does on your computer:

- It builds the jar in memory: one DEX file, 2,990 bytes with the jar around it.
  No binary is checked in.
- It opens no network connection, starts no program, and opens no file of its own.
  Python still opens files to load modules and codecs.
- It has no command.
- It is no general compiler: the DEX writer knows only the instructions that this
  helper needs.

## Read the helper

[`clipjar.py`](../src/adbguest/clipjar.py) holds all of it:

- its docstring: the whole helper as the Java that it stands for;
- below it: the bytecode, written out;
- `JAR_SHA256`: the pinned hash.

## On the device

This part is fixed by the bytes of the jar. It changes only together with
`JAR_SHA256`.

The jar must be at `DEVICE_JAR`. The shell user runs it with:

```sh
CLASSPATH=/data/local/tmp/uiprobe-clip.jar app_process / uiprobe.ClipHelper
```

Write the file and start it in one command: see
[Place it safely](#place-it-safely).

The names `uiprobe-clip.jar` and `uiprobe.ClipHelper` come from the project that
the helper was written for.

| Step | The helper | Prints | Exit status |
| --- | --- | --- | --- |
| 1 | tries to delete its own jar, without checking whether that worked | | |
| 2 | reads its standard input up to the first line feed: the text, in UTF-8 | | |
| 3 | puts the text on the clipboard; what was there is lost | `ok` | |
| 4 | waits | | |
| 5 | sets the clipboard to an empty text | `cleared` | 0 |

- **The text holds no line feed,** because the first one ends it.
- **Input that ends before a line feed:** the helper prints nothing, leaves the
  clipboard as it is and exits with status 1.
- **The waiting ends** when one more byte is there to read, after about 15 seconds,
  or when anything in the waiting itself fails. The helper then tries to clear.
- **When anything else is thrown,** a Java exception or a Java error, the helper
  prints `error: ` with a class name and exits with status 1. The name is that of the
  cause, when what was thrown has one. After `ok`, the text can then still be on the
  clipboard.
- **A jar that could not be deleted is not reported:** step 1 ignores the answer.
- **Each reply is a line of its own.** Android can print other lines before them,
  such as linker warnings.

### How it reaches the clipboard

The helper runs as the shell user and calls the clipboard service through
reflection. It takes the first method named `setPrimaryClip` and fills its
arguments by their types:

| Type | Value |
| --- | --- |
| `ClipData` | the clip |
| the first `String` | `com.android.shell` |
| every other `String` | null |
| every `int`, the Android user included | 0 |

It reports `java.lang.NoSuchMethodException` when there is no such method, when the
method has more than five arguments, or when one has another type. It cannot notice
an Android build that gives the same types another meaning.

## What the caller has to take care of

### Place it safely

Whoever can write to the jar before it starts decides what runs as the shell user.

- **Do not use `adb push`.** On emulators with API 24, 36 and 37, a file pushed with
  mode 600 had mode 666: by these rights, another app that knows the name could
  change it.
- **Write the jar with a shell command instead, and start it in the same one.**
- **Send the 2,990 bytes of the jar first.** Send the text only after you read the line
  `uiprobe-placed`. It says that the jar is written; the helper's `ok` comes later.

The command, shortened. `J` stands for the path of the jar, and `close_and_clean_oat`
for the steps below; until you write them, the command stops there:

```sh
umask 077
( set -C
  close_and_clean_oat || exit 1
  rm -f J && dd bs=1 count=2990 2>/dev/null >J ) &&
echo uiprobe-placed &&
CLASSPATH=J exec app_process / uiprobe.ClipHelper
```

Why it is written like this:

| Part | Why |
| --- | --- |
| `umask 077` | only the owner can open the jar and other files and folders that this command makes anew |
| `set -C` with `>` | the jar is a new file: an existing file or link is never written into. `dd of=` would not be held to that. |
| `bs=1 count=2990` | `dd` takes the jar and nothing of the text after it |
| `&&` | nothing starts when a step before it failed |

To close and clean `/data/local/tmp/oat`, in this order. "Stop" means that nothing is
placed and nothing starts. Check each step by itself: a later one that works hides the
failure of an earlier one.

1. When it is a link, stop, also when the link leads nowhere. When it does not exist,
   there is nothing to do.
2. Take the right to write from group and others on it (`chmod go-w`), **before** you
   list it. Stop when that fails.
3. Stop when an entry in it is a link. Do the same as in step 2 for each folder in it.
4. Stop when a folder cannot be read, searched or listed.
5. Remove the three [compiled copies](#files-that-can-stay) by name in each folder, with
   `rm -f`: one that is not there counts as removed. Stop when removing fails or when
   one is still there.

[stateset](https://github.com/NekoBend/stateset/blob/369c753e392eee29c09f77d1088983c8c5b97b0b/src/stateset/clipboard.py)
has the whole command, tried on the emulators: `HELPER_COMMAND`. Better take that one
than write your own. (It skips links when it closes folders, then refuses them when it
cleans up. When it finds one, nothing is placed or started either.)

This was found by looking at the rights of the file and, for API 36 and 37, at
Android's access rules. For API 24 only the rights of the file were looked at. It was
not tried with an app.

stateset before [commit 369c753](https://github.com/NekoBend/stateset/commit/369c753e392eee29c09f77d1088983c8c5b97b0b)
pushed the jar; its [changelog](https://github.com/NekoBend/stateset/blob/main/CHANGELOG.md#security)
names the affected versions of the other tools and what to do.

### The text on the clipboard

- **Pass no secret through the helper,** such as a password or a token. Until it is
  cleared, the text is an ordinary clipboard entry that other programs can read.
- **Clearing does not reach every copy.** A keyboard with a clipboard history, for
  example, can keep one.
- **Assume that the text is there as soon as you tried to send the whole line,**
  until you read `cleared`. The helper sets the clipboard before it prints `ok`.
  When a connection breaks in between, the text can be there although no `ok` came.
- **Keep the input open until the text may go.** The end of the input can make the
  helper clear at once.
- **Keep the connection open too.** On the emulators, closing the adb connection
  ended the helper at once. When that happened after `ok`, the text stayed on the
  clipboard, and the 15 seconds did not help.
- **Clear soon.** Clearing replaces whatever is on the clipboard at that moment, also
  something that was copied after the helper's text.
- **Do not run two helpers at the same time.**

### Files that can stay

All of them are below `/data/local/tmp`.

| File or folder | When it stays |
| --- | --- |
| `uiprobe-clip.jar` | when the helper did not start, or could not delete it, which it does not report. Check after every run. |
| `oat/<abi>/uiprobe-clip.odex`, `oat/<abi>/uiprobe-clip.vdex`, possibly `oat/<abi>/uiprobe-clip.art` | some Android versions leave these compiled copies; the helper does not remove them |
| `oat/<abi>`, empty | when only the files in it are removed |
| `dalvik-cache` | seen on the API 24 emulator after a run in which `uiautomator` was used too |

`uiautomator` makes the `dalvik-cache` folder. Whether the helper adds files to it is
not known.

## Where it was tried

The helper as it is pinned now was tried on emulators with API 24, 36 and 37. It was
not tried on a real device or on another API level.

## Beside uiprobe in one environment

uiprobe shipped its own copy of the adbguest package until
[commit 95ba989](https://github.com/NekoBend/uiprobe/commit/95ba989c311a791ef924920be5fa1256afd616f8)
removed it.

- Do not install a uiprobe from before that commit beside adbguest: both would claim
  the same files.
- The version number of uiprobe does not tell them apart: the commit did not change
  it.
