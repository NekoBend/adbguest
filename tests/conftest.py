"""A guard for the tests: no network, no program, no write outside `tmp_path`.

adbguest only builds bytes, so no test needs more than that. The guard is one
audit hook. On every thread it refuses

* the network, starting a process and importing `multiprocessing`, from the
  start of the run to its end: while tests are collected and in fixtures of
  every scope too. Only the name of this machine may be asked for: pytest
  writes it into its reports;
* while the function of a test runs, each change of a file outside the
  `tmp_path` of the test. A test that does not take `tmp_path` may change
  nothing at all. Before and after it, pytest writes files of its own, so a
  module that is loaded and a fixture are not judged.

What is unclear is refused: a file named by a descriptor, a name relative to
one (so `shutil.rmtree` too, on Linux), and opening a relative name for
writing, because the event does not say relative to what.

A refused action raises `RefusedError`. It is also written down, and a test that
swallowed the error fails at its end, however it ends. One that was
swallowed outside a test, as in a fixture, fails the next test or, after the
last one, the run. Only plain test functions and methods are collected: pytest
calls those of a `unittest.TestCase` in a way that this guard does not see.

Reading files is not judged, nor is writing to a file that is open already. The
hook sees what Python announces as audit events; it is an aid against mistakes
and no sandbox.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

import pytest

if TYPE_CHECKING:
    from collections.abc import Generator

# An event that starts with one of these is refused at any time, whatever its
# arguments.
REFUSED = (
    "socket.",
    "subprocess.",
    "_posixsubprocess.",
    "os.system",
    "os.exec",
    "os.fork",  # os.forkpty too
    "os.posix_spawn",
    "os.spawn",
    "os.startfile",
    "pty.spawn",
    "_winapi.CreateProcess",
    "sqlite3.connect",  # creates its file without an "open" event
)
HARMLESS = frozenset({"socket.gethostname"})
# File event -> the positions of the paths it changes, and of the folder
# descriptors that a relative path would be taken against.
CHANGES: dict[str, tuple[tuple[int, ...], tuple[int, ...]]] = {
    "_winapi.CopyFile2": ((1,), ()),
    "os.chmod": ((0,), (2,)),
    "os.chown": ((0,), (3,)),
    "os.link": ((0, 1), (2, 3)),
    "os.mkdir": ((0,), (2,)),
    "os.remove": ((0,), (1,)),
    "os.removexattr": ((0,), ()),
    "os.rename": ((0, 1), (2, 3)),
    "os.rmdir": ((0,), (1,)),
    "os.setxattr": ((0,), ()),
    "os.symlink": ((1,), (2,)),
    "os.truncate": ((0,), ()),
    "os.utime": ((0,), (3,)),
}
# These act on the file behind a link; the others act on the link itself.
FOLLOWS_LINKS = frozenset(
    {
        "_winapi.CopyFile2",
        "os.chmod",
        "os.chown",
        "os.removexattr",
        "os.setxattr",
        "os.truncate",
        "os.utime",
    }
)
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
WRITE_FLAGS |= getattr(os, "O_TEMPORARY", 0)  # Windows: deletes it on closing


class RefusedError(RuntimeError):
    """The test tried something that no test here needs."""


class _Guard:
    """What the audit hook knows about the running test."""

    on = False  # pytest runs
    armed = False  # a test function runs, so changes of files are judged
    folder: Path | None = None
    refusals: ClassVar[list[str]] = []


def _opens_for_writing(mode: object, flags: object) -> bool:
    if isinstance(mode, str) and set(mode) & set("wax+"):
        return True
    return isinstance(flags, int) and bool(flags & WRITE_FLAGS)


def _is_inside(path: object, folder: Path | None, *, follow: bool) -> bool:
    """Whether `path` lies below `folder`; anything unclear does not."""
    if folder is None or not isinstance(path, str | bytes | os.PathLike):
        return False  # a descriptor, for example
    # `realpath` gets the name as it is written: `link/..` is the folder above
    # the one that the link leads to, not the one that holds the link.
    name = os.fsdecode(path)
    parent, last = os.path.split(name)
    if follow or last in {"", ".", ".."}:
        real = os.path.realpath(name)
    else:
        real = os.path.join(os.path.realpath(parent), last)  # noqa: PTH118
    return Path(real).is_relative_to(folder)


def _starts_or_connects(event: str, args: tuple[object, ...]) -> str | None:
    """Say why `event` is refused at any time, or return None."""
    if event.startswith(REFUSED) and event not in HARMLESS:
        return event
    # Its helper processes start by calls that not every Python announces.
    if event == "import" and str(args[0]).partition(".")[0] == "multiprocessing":
        return "import multiprocessing"
    return None


def _changes(event: str, args: tuple[object, ...], folder: Path | None) -> str | None:
    """Say why `event` is refused while a test runs, or return None."""
    if event == "open":
        path, mode, flags = args
        if not _opens_for_writing(mode, flags):
            return None
        if (
            isinstance(path, str | bytes | os.PathLike)
            and os.path.isabs(os.fsdecode(path))  # noqa: PTH117
            and _is_inside(path, folder, follow=True)
        ):
            return None
        return f"open {path!r} for writing"
    follow = event in FOLLOWS_LINKS
    if event in CHANGES:
        paths, descriptors = CHANGES[event]
        for position in paths:
            if not _is_inside(args[position], folder, follow=follow):
                return f"{event} {args[position]!r}"
        if any(args[position] != -1 for position in descriptors):
            return f"{event} relative to a descriptor"
    return None


def _audit(event: str, args: tuple[object, ...]) -> None:
    if not _Guard.on:
        return
    why = _starts_or_connects(event, args)
    if why is None and _Guard.armed:
        why = _changes(event, args, _Guard.folder)
    if why is not None:
        _Guard.refusals.append(why)
        msg = f"a test may not do this: {why}"
        raise RefusedError(msg)


sys.addaudithook(_audit)  # it cannot be removed, so it is added once, here


def _fail_on_refusals(when: str) -> None:
    if _Guard.refusals:
        refused = list(_Guard.refusals)
        _Guard.refusals.clear()
        pytest.fail(f"{when} did what no test may do: {refused}", pytrace=False)


def pytest_configure() -> None:
    """Switch the guard on: tests are collected after this."""
    _Guard.on = True


def pytest_unconfigure() -> None:
    """Leave alone whatever started pytest in this process, and its next run."""
    _Guard.on = False
    _Guard.refusals.clear()


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Refuse a kind of test whose function `pytest_pyfunc_call` does not call."""
    if other := [item.nodeid for item in items if type(item) is not pytest.Function]:
        msg = f"write these as plain test functions, the guard needs it: {other}"
        raise pytest.UsageError(msg)


@pytest.hookimpl(wrapper=True)
def pytest_sessionfinish() -> Generator[None, object, object]:
    """Fail the run for what was refused after the last test."""
    result = yield
    if _Guard.refusals:
        msg = (
            f"something after the last test did what no test may do: {_Guard.refusals}"
        )
        pytest.exit(msg, returncode=pytest.ExitCode.TESTS_FAILED)
    return result


@pytest.hookimpl(wrapper=True)
def pytest_pyfunc_call(pyfuncitem: pytest.Function) -> Generator[None, object, object]:
    """Judge changes of files while the function of a test runs."""
    _fail_on_refusals("something before this test")
    folder = pyfuncitem.funcargs.get("tmp_path")
    _Guard.folder = folder.resolve() if isinstance(folder, Path) else None
    # A module imported during a test would write its bytecode.
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    _Guard.armed = True
    try:
        result = yield
    except RefusedError:
        _Guard.refusals.clear()  # the error says it already
        raise
    except (KeyboardInterrupt, pytest.exit.Exception):
        raise  # the run stops here, and `pytest_sessionfinish` reports the rest
    except BaseException as error:
        # A skip, for example, must not hide what was refused before it.
        if _Guard.refusals:
            refused = list(_Guard.refusals)
            _Guard.refusals.clear()
            msg = f"the test did what no test may do, before its own end: {refused}"
            raise pytest.fail.Exception(msg) from error
        raise
    finally:
        _Guard.armed = False
        sys.dont_write_bytecode = before
    _fail_on_refusals("the test")
    return result


@pytest.fixture
def refusals() -> list[str]:
    """What the guard refused so far, for the tests of the guard itself: they
    empty the list after looking at it."""
    return _Guard.refusals
